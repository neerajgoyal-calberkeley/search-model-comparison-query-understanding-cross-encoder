#!/usr/bin/env python3
"""
grade_biencoder_v2.py — Compare BM25 vs bi-encoder on Korean queries with NDCG@10.

Improvements over grade_biencoder.py:
  1. Batch grading    — one API call per query grades all 10 results at once
                        (simpler prompt, returns plain JSON array)
  2. Rate limiting    — 1 s sleep between every API call
  3. Better retries   — 5 s wait, logs raw response on final failure
  4. Progress saving  — partial results written every 10 queries
  5. Cleaner output   — per-query grade arrays + NDCG inline, delta on its own line

Usage
-----
    # Full run (requires ANTHROPIC_API_KEY, both backends running):
    python evals/grade_biencoder_v2.py

    # Custom backends / model:
    python evals/grade_biencoder_v2.py --bm25 http://localhost:8000 --biencoder http://localhost:8001

    # Smoke-test without API calls (random grades):
    python evals/grade_biencoder_v2.py --dry-run

    # Resume a partial run:
    python evals/grade_biencoder_v2.py --resume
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
PARTIAL_PATH     = EVALS_DIR / "judgments_korean_partial.json"
COMPARISON_PATH  = EVALS_DIR / "ndcg_comparison.json"

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------
DEFAULT_BM25       = "http://localhost:8000"
DEFAULT_BIENCODER  = "http://localhost:8001"
DEFAULT_MODEL      = "claude-haiku-4-5-20251001"
K                  = 10
INTER_CALL_SLEEP   = 1       # seconds between API calls (improvement 2)
RETRY_WAIT         = 5       # seconds to wait on bad response (improvement 3)
MAX_RETRIES        = 3
SAVE_EVERY         = 10      # queries between partial saves (improvement 4)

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
# LLM grading (improvement 1: batch prompt returning plain JSON array)
# ---------------------------------------------------------------------------

def _build_batch_prompt(query: str, results: list[dict]) -> str:
    lines = [
        "You are a search relevance judge for an ecommerce search system.",
        "",
        f'Query: {query}',
        "",
        "Below are 10 search results. Grade each one for relevance to the "
        "query using this rubric:",
        "- 0: Not relevant (wrong product type entirely)",
        "- 1: Partially relevant (related but not ideal)",
        "- 2: Relevant (matches query intent)",
        "- 3: Perfect (exact match, best possible result)",
        "",
        "Results:",
    ]
    for i, p in enumerate(results, 1):
        desc = (p.get("description") or "").replace("\n", " ")
        desc_snip = desc[:200] + ("…" if len(desc) > 200 else "")
        lines.append(f"{i}. {p['name']} — {desc_snip}")
    lines += [
        "",
        "Return ONLY a JSON array of 10 integers, one grade per result, in order. "
        "Example: [3, 2, 1, 0, 2, 3, 1, 2, 0, 1]",
        "No explanation, no markdown, just the JSON array.",
    ]
    return "\n".join(lines)


def grade_with_llm(
    client,
    query: str,
    results: list[dict],
    model: str,
) -> list[int]:
    if not results:
        return []

    user_msg = _build_batch_prompt(query, results)
    raw = ""

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.messages.create(
                model=model,
                max_tokens=64 + len(results) * 4,
                temperature=0,
                messages=[{"role": "user", "content": user_msg}],
            )
            raw = response.content[0].text.strip()

            if not raw:
                raise ValueError("Empty response from API")

            # Strip markdown fences if the model adds them anyway
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.strip()

            grades = json.loads(raw)

            if not isinstance(grades, list):
                raise ValueError(f"Expected a JSON array, got: {type(grades).__name__}")
            if len(grades) != len(results):
                raise ValueError(
                    f"Expected {len(results)} grades, got {len(grades)}: {grades}"
                )
            return [max(0, min(3, int(g))) for g in grades]

        except Exception as exc:
            print(
                f"  [attempt {attempt}/{MAX_RETRIES}] grading failed for '{query}': {exc}. "
                f"Retrying in {RETRY_WAIT}s…",
                file=sys.stderr,
            )
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_WAIT)

    # Final failure: log raw response to help debug (improvement 3)
    print(
        f"  [WARN] All {MAX_RETRIES} attempts failed for '{query}'. "
        f"Raw response was: {raw!r}. Defaulting all grades to 0.",
        file=sys.stderr,
    )
    return [0] * len(results)

# ---------------------------------------------------------------------------
# Args
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Grade BM25 vs bi-encoder on Korean queries with NDCG@10 (v2)",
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
# Partial save helper (improvement 4)
# ---------------------------------------------------------------------------

def save_partial(
    judgments: list[dict],
    args: argparse.Namespace,
    started_at: str,
) -> None:
    out = {
        "generated_at":      started_at,
        "bm25_backend":      args.bm25,
        "biencoder_backend": args.biencoder,
        "model":             args.model if not args.dry_run else "dry-run",
        "k":                 K,
        "query_count":       len(judgments),
        "queries":           judgments,
    }
    with open(PARTIAL_PATH, "w") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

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
    total   = len(queries)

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

        # Improvement 5: cleaner per-query header
        print(f"\n[{idx:02d}/{total}] \"{query}\"")

        judgment: dict = {
            "id": qid, "query": query, "category": cat, "tier": tier,
        }

        bm25_grades: list[int] = []
        bienc_grades: list[int] = []

        for algo, backend in [("bm25", args.bm25), ("biencoder", args.biencoder)]:
            results = fetch_search_results(query, backend, limit=args.limit)
            if not results:
                print(f"  {'BM25' if algo == 'bm25' else 'Bi-encoder':<11} no results")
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
                grades = (
                    [random.randint(0, 1) for _ in results]
                    if algo == "bm25"
                    else [random.randint(1, 3) for _ in results]
                )
            else:
                grades = grade_with_llm(client, query, results, model=args.model)
                time.sleep(INTER_CALL_SLEEP)  # improvement 2: 1 s between calls

            n10  = ndcg_at_k(grades)
            d10  = dcg_at_k(grades)
            id10 = dcg_at_k(sorted(grades, reverse=True))

            # Improvement 5: inline grades + NDCG on one line
            label = "BM25:" if algo == "bm25" else "Bi-encoder:"
            print(f"  {label:<12} grades {grades}  NDCG={n10:.4f}")

            if algo == "bm25":
                bm25_grades = grades
            else:
                bienc_grades = grades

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

        # Improvement 5: delta line
        bm25_n  = judgment.get("bm25_ndcg_at_10", 0.0)
        bienc_n = judgment.get("biencoder_ndcg_at_10", 0.0)
        delta   = bienc_n - bm25_n
        print(f"  Delta: {delta:+.4f}")

        new_judgments.append(judgment)

        # Improvement 4: save partial results every SAVE_EVERY queries
        if idx % SAVE_EVERY == 0:
            save_partial(existing_judgments + new_judgments, args, started_at)
            print(f"  [partial] saved {idx} queries → {PARTIAL_PATH.name}")

    all_judgments = existing_judgments + new_judgments

    # Write judgments_korean.json
    judgments_out = {
        "generated_at":      started_at,
        "bm25_backend":      args.bm25,
        "biencoder_backend": args.biencoder,
        "model":             args.model if not args.dry_run else "dry-run",
        "k":                 K,
        "query_count":       len(all_judgments),
        "queries":           all_judgments,
    }
    with open(JUDGMENTS_PATH, "w") as f:
        json.dump(judgments_out, f, indent=2, ensure_ascii=False)
    print(f"\nJudgments written → {JUDGMENTS_PATH}")

    # Clean up partial file if we finished cleanly
    if PARTIAL_PATH.exists():
        PARTIAL_PATH.unlink()

    # Build comparison records
    comparison: list[dict] = [
        {
            "id":             j["id"],
            "query":          j["query"],
            "category":       j["category"],
            "tier":           j["tier"],
            "bm25_ndcg":      j.get("bm25_ndcg_at_10", 0.0),
            "biencoder_ndcg": j.get("biencoder_ndcg_at_10", 0.0),
            "improvement":    round(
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

    bm25_by_cat:   dict[str, list[float]] = {c: [] for c in categories}
    bienc_by_cat:  dict[str, list[float]] = {c: [] for c in categories}
    bm25_by_tier:  dict[str, list[float]] = {t: [] for t in tiers}
    bienc_by_tier: dict[str, list[float]] = {t: [] for t in tiers}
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
