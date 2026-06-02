#!/usr/bin/env python3
"""
grade.py — LLM-judged BM25 search evaluation with NDCG@10.

Usage
-----
    # Full run (requires ANTHROPIC_API_KEY):
    python evals/grade.py

    # Custom backend / model:
    python evals/grade.py --backend http://localhost:8000 --model claude-haiku-4-5-20251001

    # Smoke-test without API calls (random grades):
    python evals/grade.py --dry-run

    # Resume a partial run (skip already-graded query IDs):
    python evals/grade.py --resume
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
EVALS_DIR      = Path(__file__).parent
QUERIES_PATH   = EVALS_DIR / "queries.json"
JUDGMENTS_PATH = EVALS_DIR / "judgments.json"
NDCG_PATH      = EVALS_DIR / "ndcg_results.json"

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------
DEFAULT_BACKEND = "http://localhost:8000"
DEFAULT_MODEL   = "claude-haiku-4-5-20251001"
K               = 10      # NDCG@K
INTER_CALL_SLEEP = 0.4    # seconds between Anthropic API calls
MAX_RETRIES      = 3

# ---------------------------------------------------------------------------
# Rubric (kept in-line so the script is self-contained)
# ---------------------------------------------------------------------------
RUBRIC = """\
Grade 0 — Irrelevant : Wrong product type entirely. Unrelated to the query. \
A searcher would immediately scroll past it.
Grade 1 — Partial    : Loosely related — correct broad category but wrong \
specific type, or matching one attribute while missing the key intent.
Grade 2 — Relevant   : Clearly satisfies the query intent. Right product type \
with the right attributes. The user would likely be satisfied.
Grade 3 — Perfect    : Exact or near-exact match. Precisely what the searcher \
intended. All key attributes present."""

SYSTEM_PROMPT = f"""\
You are a search-relevance judge for an ecommerce product search engine.

For each query, you will be given a numbered list of product results.
Score each product's relevance to the query using this rubric:

{RUBRIC}

Rules:
- Brand, price, and in-stock status do NOT affect the grade unless the \
query explicitly mentions them.
- For compound queries (e.g. "waterproof running shoes"), all key attributes \
must match for grade 3; missing one major attribute → grade 2.
- Return ONLY a valid JSON object — no prose, no markdown fences:
  {{"grades": [<int>, <int>, ...]}}
  One integer per result, in the same order presented. Each must be 0, 1, 2, or 3."""

# ---------------------------------------------------------------------------
# Backend helpers
# ---------------------------------------------------------------------------

def _get(url: str, timeout: int = 20) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read())


def fetch_search_results(query: str, backend: str, limit: int = K) -> list[dict]:
    encoded = urllib.parse.quote(query, safe="")
    url = f"{backend}/search?q={encoded}&limit={limit}"
    try:
        return _get(url)["results"]
    except Exception as exc:
        print(f"  [WARN] search failed for '{query}': {exc}", file=sys.stderr)
        return []


def fetch_product(product_id: str, backend: str) -> dict | None:
    url = f"{backend}/product/{product_id}"
    try:
        return _get(url)
    except Exception:
        return None


def enrich_with_description(results: list[dict], backend: str) -> list[dict]:
    """Fetch full product records to attach description for richer grading context."""
    enriched = []
    for r in results:
        full = fetch_product(r["id"], backend)
        if full:
            r = {**r, "description": full.get("description", "")}
        enriched.append(r)
    return enriched

# ---------------------------------------------------------------------------
# NDCG
# ---------------------------------------------------------------------------

def dcg_at_k(grades: list[float], k: int = K) -> float:
    """DCG@k = Σ_{i=1}^{k} grade_i / log2(i + 1)  (1-indexed, log base 2)."""
    return sum(g / math.log2(i + 2) for i, g in enumerate(grades[:k]))


def ndcg_at_k(grades: list[float], k: int = K) -> float:
    """NDCG@k = DCG@k / IDCG@k.  Returns 0.0 when IDCG = 0."""
    idcg = dcg_at_k(sorted(grades, reverse=True), k)
    return 0.0 if idcg == 0.0 else dcg_at_k(grades, k) / idcg

# ---------------------------------------------------------------------------
# LLM grading
# ---------------------------------------------------------------------------

def _build_user_prompt(query: str, results: list[dict]) -> str:
    lines = [f'Query: "{query}"\n\nRate each result\'s relevance (0–3):\n']
    for i, p in enumerate(results, 1):
        desc = (p.get("description") or "").replace("\n", " ")
        desc_snip = desc[:200] + ("…" if len(desc) > 200 else "")
        tag_str = ", ".join(p.get("tags") or [])
        lines.append(
            f"{i}. {p['name']}\n"
            f"   Brand: {p['brand']}  |  Category: {p['category']}  |  Subcategory: {p['subcategory']}\n"
            f"   Tags: {tag_str}\n"
            f"   Description: {desc_snip}"
        )
    lines.append(
        f'\nReturn exactly {len(results)} grades as JSON: {{"grades": [...]}}'
    )
    return "\n\n".join(lines)


def grade_with_llm(
    client,          # anthropic.Anthropic
    query: str,
    results: list[dict],
    model: str,
) -> list[int]:
    """Call Claude to grade all results for one query in a single API call."""
    if not results:
        return []

    user_msg = _build_user_prompt(query, results)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.messages.create(
                model=model,
                max_tokens=128 + len(results) * 4,   # small; just ints
                temperature=0,
                system=[
                    {
                        "type": "text",
                        "text": SYSTEM_PROMPT,
                        # Cache the system prompt across all calls (same rubric)
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=[{"role": "user", "content": user_msg}],
            )
            raw = response.content[0].text.strip()

            # Be robust: strip markdown fences if present
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]

            parsed = json.loads(raw)
            grades = parsed["grades"]

            if len(grades) != len(results):
                raise ValueError(
                    f"Expected {len(results)} grades, got {len(grades)}: {grades}"
                )
            # Clamp to [0, 3]
            return [max(0, min(3, int(g))) for g in grades]

        except Exception as exc:
            wait = 2 ** attempt
            print(
                f"  [attempt {attempt}/{MAX_RETRIES}] grading failed for '{query}': {exc}. "
                f"Retrying in {wait}s…",
                file=sys.stderr,
            )
            if attempt < MAX_RETRIES:
                time.sleep(wait)

    print(
        f"  [WARN] All {MAX_RETRIES} attempts failed for '{query}'. "
        "Defaulting all grades to 0.",
        file=sys.stderr,
    )
    return [0] * len(results)

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Grade BM25 search quality with LLM-judged NDCG@10",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--backend", default=DEFAULT_BACKEND,
                   help=f"Search backend base URL (default: {DEFAULT_BACKEND})")
    p.add_argument("--model",   default=DEFAULT_MODEL,
                   help=f"Claude model ID (default: {DEFAULT_MODEL})")
    p.add_argument("--limit",   type=int, default=K,
                   help=f"Results to fetch and grade per query (default: {K})")
    p.add_argument("--dry-run", action="store_true",
                   help="Skip Anthropic API calls; use random grades for smoke testing")
    p.add_argument("--resume",  action="store_true",
                   help="Skip queries already present in judgments.json")
    p.add_argument("--no-enrich", action="store_true",
                   help="Don't fetch /product/:id for description (faster, less accurate)")
    return p.parse_args()


def main() -> None:
    args = parse_args()

    # ── Load queries ──────────────────────────────────────────────────────
    with open(QUERIES_PATH) as f:
        all_queries: list[dict] = json.load(f)
    print(f"Loaded {len(all_queries)} queries from {QUERIES_PATH.name}")

    # ── Resume: load already-graded IDs ──────────────────────────────────
    graded_ids: set[str] = set()
    existing_judgments: list[dict] = []
    if args.resume and JUDGMENTS_PATH.exists():
        with open(JUDGMENTS_PATH) as f:
            prior = json.load(f)
        existing_judgments = prior.get("queries", [])
        graded_ids = {j["id"] for j in existing_judgments}
        print(f"Resuming: {len(graded_ids)} already graded, "
              f"{len(all_queries) - len(graded_ids)} remaining.")

    queries = [q for q in all_queries if q["id"] not in graded_ids]

    # ── Anthropic client ──────────────────────────────────────────────────
    client = None
    if not args.dry_run:
        try:
            import anthropic as _anthropic
        except ImportError:
            sys.exit("anthropic package not found. Run: pip install anthropic")
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            sys.exit("ANTHROPIC_API_KEY is not set.")
        client = _anthropic.Anthropic(api_key=api_key)

    # ── Verify backend is up ──────────────────────────────────────────────
    try:
        health = _get(f"{args.backend}/health")
        print(f"Backend: {args.backend}  product_count={health.get('product_count')}")
    except Exception as exc:
        sys.exit(f"Cannot reach backend at {args.backend}: {exc}\n"
                 "Start it with: uvicorn backend.server:app --port 8000")

    # ── Grade loop ────────────────────────────────────────────────────────
    new_judgments: list[dict] = []
    started_at = datetime.now(timezone.utc).isoformat()

    for idx, q_obj in enumerate(queries, 1):
        qid, query, cat, tier = (
            q_obj["id"], q_obj["query"], q_obj["category"], q_obj["tier"]
        )
        print(f"\n[{idx:02d}/{len(queries)}] {qid}  tier={tier}")
        print(f"  Query: \"{query}\"")

        # 1. Fetch search results
        results = fetch_search_results(query, args.backend, limit=args.limit)
        if not results:
            print("  No results — skipping.")
            continue

        # 2. Optionally enrich with description
        if not args.no_enrich:
            results = enrich_with_description(results, args.backend)

        # 3. Grade
        if args.dry_run:
            random.seed(hash(qid))   # reproducible for same run
            grades = [random.randint(0, 3) for _ in results]
            print(f"  [DRY-RUN] grades: {grades}")
        else:
            grades = grade_with_llm(client, query, results, model=args.model)
            print(f"  grades: {grades}")
            time.sleep(INTER_CALL_SLEEP)

        # 4. Compute NDCG
        n10  = ndcg_at_k(grades)
        d10  = dcg_at_k(grades)
        id10 = dcg_at_k(sorted(grades, reverse=True))
        print(f"  NDCG@{K} = {n10:.4f}  (DCG={d10:.3f}  IDCG={id10:.3f})")

        # 5. Store judgment record
        new_judgments.append({
            "id":         qid,
            "query":      query,
            "category":   cat,
            "tier":       tier,
            "ndcg_at_10": round(n10, 6),
            "dcg_at_10":  round(d10, 6),
            "idcg_at_10": round(id10, 6),
            "grades":     grades,
            "results": [
                {
                    "rank":        r["rank"],
                    "product_id":  r["id"],
                    "name":        r["name"],
                    "category":    r["category"],
                    "subcategory": r["subcategory"],
                    "brand":       r["brand"],
                    "price":       r["price"],
                    "bm25_score":  r["score"],
                    "grade":       g,
                }
                for r, g in zip(results, grades)
            ],
        })

    # ── Merge with any previously-graded queries ──────────────────────────
    all_judgments = existing_judgments + new_judgments

    # ── Compute summary stats ─────────────────────────────────────────────
    def mean(vals: list[float]) -> float:
        return sum(vals) / len(vals) if vals else 0.0

    all_ndcg = [j["ndcg_at_10"] for j in all_judgments]
    mean_ndcg = mean(all_ndcg)

    by_category: dict[str, list[float]] = {}
    by_tier:     dict[str, list[float]] = {}
    for j in all_judgments:
        by_category.setdefault(j["category"], []).append(j["ndcg_at_10"])
        by_tier.setdefault(j["tier"],         []).append(j["ndcg_at_10"])

    # ── Write judgments.json ──────────────────────────────────────────────
    judgments_out = {
        "generated_at":   started_at,
        "backend":        args.backend,
        "model":          args.model if not args.dry_run else "dry-run",
        "k":              K,
        "query_count":    len(all_judgments),
        "mean_ndcg_at_10": round(mean_ndcg, 6),
        "queries":        all_judgments,
    }
    with open(JUDGMENTS_PATH, "w") as f:
        json.dump(judgments_out, f, indent=2)
    print(f"\nJudgments written → {JUDGMENTS_PATH}")

    # ── Write ndcg_results.json ───────────────────────────────────────────
    ndcg_out = {
        "mean_ndcg_at_10": round(mean_ndcg, 6),
        "backend":         args.backend,
        "model":           args.model if not args.dry_run else "dry-run",
        "evaluated_at":    started_at,
        "k":               K,
        "query_count":     len(all_judgments),
        "by_category": {
            cat: round(mean(vals), 6) for cat, vals in sorted(by_category.items())
        },
        "by_tier": {
            tier: round(mean(vals), 6) for tier, vals in sorted(by_tier.items())
        },
        "per_query": [
            {
                "id":         j["id"],
                "query":      j["query"],
                "category":   j["category"],
                "tier":       j["tier"],
                "ndcg_at_10": j["ndcg_at_10"],
                "dcg_at_10":  j["dcg_at_10"],
                "idcg_at_10": j["idcg_at_10"],
                "grades":     j["grades"],
            }
            for j in all_judgments
        ],
    }
    with open(NDCG_PATH, "w") as f:
        json.dump(ndcg_out, f, indent=2)
    print(f"NDCG results written → {NDCG_PATH}")

    # ── Print summary ─────────────────────────────────────────────────────
    bar = "─" * 52
    print(f"\n{bar}")
    print(f"  Mean NDCG@{K}      :  {mean_ndcg:.4f}")
    print(f"  Queries evaluated :  {len(all_judgments)} / {len(all_queries)}")
    print()
    print("  By category:")
    for cat, vals in sorted(by_category.items()):
        print(f"    {cat:<14}  {mean(vals):.4f}  ({len(vals)} queries)")
    print()
    print("  By tier:")
    for tier, vals in sorted(by_tier.items()):
        print(f"    {tier:<8}  {mean(vals):.4f}  ({len(vals)} queries)")
    print(f"{bar}\n")


if __name__ == "__main__":
    main()
