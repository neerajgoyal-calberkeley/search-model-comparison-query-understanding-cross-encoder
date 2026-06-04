#!/usr/bin/env python3
"""
grade_biencoder.py — Compare BM25 vs bi-encoder on Korean queries with NDCG@10.

The core insight: BM25 relies on exact token overlap, so Korean queries against
an English-language product catalog score near zero. Bi-encoder uses multilingual
semantic embeddings, bridging the language gap. This script measures that gap.

Usage
-----
    # Full run (requires ANTHROPIC_API_KEY, both backends running):
    python evals/grade_biencoder.py

    # Custom backends / model:
    python evals/grade_biencoder.py --bm25 http://localhost:8000 --biencoder http://localhost:8001

    # Smoke-test without API calls (random grades):
    python evals/grade_biencoder.py --dry-run

    # Resume a partial run:
    python evals/grade_biencoder.py --resume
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
EVALS_DIR        = Path(__file__).parent
QUERIES_PATH     = EVALS_DIR / "queries_korean.json"
JUDGMENTS_PATH   = EVALS_DIR / "judgments_korean.json"
COMPARISON_PATH  = EVALS_DIR / "ndcg_comparison.json"

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------
DEFAULT_BM25       = "http://localhost:8000"
DEFAULT_BIENCODER  = "http://localhost:8001"
DEFAULT_MODEL      = "claude-haiku-4-5-20251001"
K                  = 10
INTER_CALL_SLEEP   = 0.4
MAX_RETRIES        = 3

# ---------------------------------------------------------------------------
# Rubric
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

The search queries are written in Korean. The product catalog is in English.
Evaluate whether the English product results match the *intent* of the Korean query.

For each query, you will be given a numbered list of product results.
Score each product's relevance to the query using this rubric:

{RUBRIC}

Rules:
- Translate the Korean query intent mentally, then judge the English products against it.
- Brand, price, and in-stock status do NOT affect the grade unless the \
query explicitly mentions them.
- For compound queries (e.g. "방수 러닝화" = "waterproof running shoes"), all key \
attributes must match for grade 3; missing one major attribute → grade 2.
- Return ONLY a valid JSON object — no prose, no markdown fences:
  {{"grades": [<int>, <int>, ...]}}
  One integer per result, in the same order presented. Each must be 0, 1, 2, or 3."""

# ---------------------------------------------------------------------------
# HTTP helpers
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
        print(f"  [WARN] search failed for '{query}' at {backend}: {exc}", file=sys.stderr)
        return []


def fetch_product(product_id: str, backend: str) -> dict | None:
    url = f"{backend}/product/{product_id}"
    try:
        return _get(url)
    except Exception:
        return None


def enrich_with_description(results: list[dict], backend: str) -> list[dict]:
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
    return sum(g / math.log2(i + 2) for i, g in enumerate(grades[:k]))


def ndcg_at_k(grades: list[float], k: int = K) -> float:
    idcg = dcg_at_k(sorted(grades, reverse=True), k)
    return 0.0 if idcg == 0.0 else dcg_at_k(grades, k) / idcg

# ---------------------------------------------------------------------------
# LLM grading
# ---------------------------------------------------------------------------

def _build_user_prompt(query: str, results: list[dict]) -> str:
    lines = [f'Korean query: "{query}"\n\nRate each English product\'s relevance to this Korean query (0–3):\n']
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
    client,
    query: str,
    results: list[dict],
    model: str,
) -> list[int]:
    if not results:
        return []

    user_msg = _build_user_prompt(query, results)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.messages.create(
                model=model,
                max_tokens=128 + len(results) * 4,
                temperature=0,
                system=[
                    {
                        "type": "text",
                        "text": SYSTEM_PROMPT,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=[{"role": "user", "content": user_msg}],
            )
            raw = response.content[0].text.strip()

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
# Args
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Grade BM25 vs bi-encoder on Korean queries with NDCG@10",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--bm25",       default=DEFAULT_BM25,
                   help=f"BM25 backend URL (default: {DEFAULT_BM25})")
    p.add_argument("--biencoder",  default=DEFAULT_BIENCODER,
                   help=f"Bi-encoder backend URL (default: {DEFAULT_BIENCODER})")
    p.add_argument("--model",      default=DEFAULT_MODEL,
                   help=f"Claude model ID (default: {DEFAULT_MODEL})")
    p.add_argument("--limit",      type=int, default=K,
                   help=f"Results to fetch and grade per query (default: {K})")
    p.add_argument("--dry-run",    action="store_true",
                   help="Skip Anthropic API calls; use random grades for smoke testing")
    p.add_argument("--resume",     action="store_true",
                   help="Skip queries already present in judgments_korean.json")
    p.add_argument("--no-enrich",  action="store_true",
                   help="Don't fetch /product/:id for description (faster, less accurate)")
    return p.parse_args()

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()

    with open(QUERIES_PATH) as f:
        all_queries: list[dict] = json.load(f)
    print(f"Loaded {len(all_queries)} Korean queries from {QUERIES_PATH.name}")

    # Resume: load already-graded query IDs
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

    # Anthropic client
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

    # Verify both backends are up
    for label, url in [("BM25", args.bm25), ("Bi-encoder", args.biencoder)]:
        try:
            health = _get(f"{url}/health")
            print(f"{label} backend: {url}  product_count={health.get('product_count')}")
        except Exception as exc:
            sys.exit(f"Cannot reach {label} backend at {url}: {exc}")

    # Grade loop
    new_judgments: list[dict] = []
    started_at = datetime.now(timezone.utc).isoformat()

    for idx, q_obj in enumerate(queries, 1):
        qid, query, cat, tier = (
            q_obj["id"], q_obj["query"], q_obj["category"], q_obj["tier"]
        )
        print(f"\n[{idx:02d}/{len(queries)}] {qid}  tier={tier}")
        print(f"  Query: \"{query}\"")

        judgment: dict = {
            "id": qid, "query": query, "category": cat, "tier": tier,
        }

        for algo, backend in [("bm25", args.bm25), ("biencoder", args.biencoder)]:
            results = fetch_search_results(query, backend, limit=args.limit)
            if not results:
                print(f"  [{algo}] No results — skipping.")
                judgment[f"{algo}_ndcg_at_10"] = 0.0
                judgment[f"{algo}_dcg_at_10"]  = 0.0
                judgment[f"{algo}_idcg_at_10"] = 0.0
                judgment[f"{algo}_grades"]     = []
                judgment[f"{algo}_results"]    = []
                continue

            if not args.no_enrich:
                results = enrich_with_description(results, backend)

            if args.dry_run:
                random.seed(hash(f"{qid}_{algo}"))
                # BM25 gets lower grades to simulate language mismatch
                if algo == "bm25":
                    grades = [random.randint(0, 1) for _ in results]
                else:
                    grades = [random.randint(1, 3) for _ in results]
                print(f"  [{algo}] [DRY-RUN] grades: {grades}")
            else:
                grades = grade_with_llm(client, query, results, model=args.model)
                print(f"  [{algo}] grades: {grades}")
                time.sleep(INTER_CALL_SLEEP)

            n10  = ndcg_at_k(grades)
            d10  = dcg_at_k(grades)
            id10 = dcg_at_k(sorted(grades, reverse=True))
            print(f"  [{algo}] NDCG@{K} = {n10:.4f}")

            judgment[f"{algo}_ndcg_at_10"] = round(n10, 6)
            judgment[f"{algo}_dcg_at_10"]  = round(d10, 6)
            judgment[f"{algo}_idcg_at_10"] = round(id10, 6)
            judgment[f"{algo}_grades"]     = grades
            judgment[f"{algo}_results"] = [
                {
                    "rank":        r["rank"],
                    "product_id":  r["id"],
                    "name":        r["name"],
                    "category":    r["category"],
                    "subcategory": r["subcategory"],
                    "brand":       r["brand"],
                    "price":       r["price"],
                    "score":       r["score"],
                    "grade":       g,
                }
                for r, g in zip(results, grades)
            ]

        new_judgments.append(judgment)

    all_judgments = existing_judgments + new_judgments

    # Write judgments_korean.json
    judgments_out = {
        "generated_at":  started_at,
        "bm25_backend":  args.bm25,
        "biencoder_backend": args.biencoder,
        "model":         args.model if not args.dry_run else "dry-run",
        "k":             K,
        "query_count":   len(all_judgments),
        "queries":       all_judgments,
    }
    with open(JUDGMENTS_PATH, "w") as f:
        json.dump(judgments_out, f, indent=2, ensure_ascii=False)
    print(f"\nJudgments written → {JUDGMENTS_PATH}")

    # Build comparison records
    comparison: list[dict] = [
        {
            "id":              j["id"],
            "query":           j["query"],
            "category":        j["category"],
            "tier":            j["tier"],
            "bm25_ndcg":       j.get("bm25_ndcg_at_10", 0.0),
            "biencoder_ndcg":  j.get("biencoder_ndcg_at_10", 0.0),
            "improvement":     round(
                j.get("biencoder_ndcg_at_10", 0.0) - j.get("bm25_ndcg_at_10", 0.0), 6
            ),
        }
        for j in all_judgments
    ]
    with open(COMPARISON_PATH, "w") as f:
        json.dump(comparison, f, indent=2, ensure_ascii=False)
    print(f"NDCG comparison written → {COMPARISON_PATH}")

    # Summary stats
    def mean(vals: list[float]) -> float:
        return sum(vals) / len(vals) if vals else 0.0

    categories = sorted({j["category"] for j in all_judgments})
    tiers      = sorted({j["tier"]     for j in all_judgments})

    bm25_by_cat:      dict[str, list[float]] = {c: [] for c in categories}
    bienc_by_cat:     dict[str, list[float]] = {c: [] for c in categories}
    bm25_by_tier:     dict[str, list[float]] = {t: [] for t in tiers}
    bienc_by_tier:    dict[str, list[float]] = {t: [] for t in tiers}
    bm25_all:  list[float] = []
    bienc_all: list[float] = []

    for j in all_judgments:
        b25 = j.get("bm25_ndcg_at_10", 0.0)
        bie = j.get("biencoder_ndcg_at_10", 0.0)
        bm25_by_cat[j["category"]].append(b25)
        bienc_by_cat[j["category"]].append(bie)
        bm25_by_tier[j["tier"]].append(b25)
        bienc_by_tier[j["tier"]].append(bie)
        bm25_all.append(b25)
        bienc_all.append(bie)

    bar = "─" * 70
    print(f"\n{bar}")
    print(f"  Korean Query Eval: BM25 vs Bi-Encoder  (NDCG@{K})")
    print(f"  Queries evaluated: {len(all_judgments)}")
    print(bar)
    print(f"  {'Metric':<30}  {'BM25':>8}  {'Bi-Enc':>8}  {'Delta':>8}")
    print(f"  {'─'*30}  {'─'*8}  {'─'*8}  {'─'*8}")
    print(f"  {'Overall':<30}  {mean(bm25_all):>8.4f}  {mean(bienc_all):>8.4f}  "
          f"{mean(bienc_all)-mean(bm25_all):>+8.4f}")
    print()
    print(f"  By category:")
    for cat in categories:
        b = mean(bm25_by_cat[cat])
        e = mean(bienc_by_cat[cat])
        print(f"    {cat:<28}  {b:>8.4f}  {e:>8.4f}  {e-b:>+8.4f}")
    print()
    print(f"  By tier:")
    for tier in tiers:
        b = mean(bm25_by_tier[tier])
        e = mean(bienc_by_tier[tier])
        print(f"    {tier:<28}  {b:>8.4f}  {e:>8.4f}  {e-b:>+8.4f}")
    print(bar)
    print()
    print("  KEY INSIGHT: BM25 scores near zero on Korean queries because it")
    print("  relies on exact token match against English product text.")
    print("  Bi-encoder bridges the language gap via multilingual embeddings.")
    print(bar)
    print()


if __name__ == "__main__":
    main()
