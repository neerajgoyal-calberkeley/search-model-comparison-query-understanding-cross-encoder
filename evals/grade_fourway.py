#!/usr/bin/env python3
"""
grade_fourway.py — Four-way BM25 vs Dense vs Hybrid vs Reranked comparison
on the English v2 product corpus (Day 4).

Hits the reranker backend (backend/reranker_server.py, port 8004) once per
mode per query (4 modes × 60 queries = 240 searches), grades each result set
with a single batch Anthropic API call (one call grades all 10 results for
one mode/query), and computes NDCG@10 per mode/tier/category.

Usage
-----
    # Full run (requires ANTHROPIC_API_KEY, reranker backend running on :8004):
    python evals/grade_fourway.py

    # Custom backend / model:
    python evals/grade_fourway.py --backend http://localhost:8004 --model claude-haiku-4-5-20251001

    # Smoke-test without API calls (random grades):
    python evals/grade_fourway.py --dry-run

    # Resume a partial run:
    python evals/grade_fourway.py --resume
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
QUERIES_PATH   = EVALS_DIR / "queries_v2.json"
JUDGMENTS_PATH = EVALS_DIR / "judgments_v2.json"
PARTIAL_PATH   = EVALS_DIR / "judgments_v2_partial.json"
RESULTS_PATH   = EVALS_DIR / "fourway_results.json"

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------
DEFAULT_BACKEND  = "http://localhost:8004"
DEFAULT_MODEL    = "claude-haiku-4-5-20251001"
MODES            = ["bm25", "dense", "hybrid", "reranked"]
K                = 10
INTER_CALL_SLEEP = 1
RETRY_WAIT       = 5
MAX_RETRIES      = 3
SAVE_EVERY       = 10

# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

def _get(url: str, timeout: int = 30) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read())


def fetch_search_results(query: str, backend: str, mode: str, limit: int = K) -> list[dict]:
    encoded = urllib.parse.quote(query, safe="")
    url = f"{backend}/search?q={encoded}&mode={mode}&limit={limit}"
    try:
        return _get(url)["results"]
    except Exception as exc:
        print(f"  [WARN] search failed for '{query}' mode={mode}: {exc}", file=sys.stderr)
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
# LLM grading — batch prompt returning plain JSON array
# ---------------------------------------------------------------------------

def _build_batch_prompt(query: str, results: list[dict]) -> str:
    lines = [
        "You are a search relevance judge for an ecommerce search system.",
        "",
        f"Query: {query}",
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
        description="Four-way BM25/Dense/Hybrid/Reranked comparison on English v2 (NDCG@10)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--backend", default=DEFAULT_BACKEND,
                   help=f"Reranker backend URL (default: {DEFAULT_BACKEND})")
    p.add_argument("--model", default=DEFAULT_MODEL,
                   help=f"Claude model ID (default: {DEFAULT_MODEL})")
    p.add_argument("--limit", type=int, default=K,
                   help=f"Results to fetch and grade per query (default: {K})")
    p.add_argument("--dry-run", action="store_true",
                   help="Skip API calls; use random grades for smoke testing")
    p.add_argument("--resume", action="store_true",
                   help="Skip queries already present in judgments_v2.json")
    p.add_argument("--no-enrich", action="store_true",
                   help="Don't fetch /product/:id for descriptions")
    return p.parse_args()

# ---------------------------------------------------------------------------
# Partial save helper
# ---------------------------------------------------------------------------

def save_partial(
    judgments: list[dict],
    args: argparse.Namespace,
    started_at: str,
) -> None:
    out = {
        "generated_at": started_at,
        "backend":      args.backend,
        "model":        args.model if not args.dry_run else "dry-run",
        "k":            K,
        "query_count":  len(judgments),
        "queries":      judgments,
    }
    with open(PARTIAL_PATH, "w") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

# ---------------------------------------------------------------------------
# Summary helpers
# ---------------------------------------------------------------------------

def mean(vals: list[float]) -> float:
    return sum(vals) / len(vals) if vals else 0.0


def build_mode_summary(all_judgments: list[dict], mode: str) -> dict:
    categories = sorted({j["category"] for j in all_judgments})
    tiers      = ["head", "torso", "tail"]

    by_cat:  dict[str, list[float]] = {c: [] for c in categories}
    by_tier: dict[str, list[float]] = {t: [] for t in tiers}
    overall: list[float] = []

    for j in all_judgments:
        n = j.get(f"{mode}_ndcg_at_10", 0.0)
        by_cat[j["category"]].append(n)
        if j["tier"] in by_tier:
            by_tier[j["tier"]].append(n)
        overall.append(n)

    return {
        "mean_ndcg_at_10": round(mean(overall), 6),
        "by_tier":         {t: round(mean(v), 6) for t, v in by_tier.items()},
        "by_category":     {c: round(mean(v), 6) for c, v in by_cat.items()},
    }


def print_summary(all_judgments: list[dict], summaries: dict[str, dict]) -> None:
    bar = "─" * 78
    print(f"\n{bar}")
    print(f"  English v2 Four-Way Eval: BM25 vs Dense vs Hybrid vs Reranked  (NDCG@{K})")
    print(f"  Queries evaluated: {len(all_judgments)}")
    print(bar)
    print(f"  {'Algorithm':<12} {'Overall':>8}  {'Head':>8}  {'Torso':>8}  {'Tail':>8}")
    print(f"  {'─'*12} {'─'*8}  {'─'*8}  {'─'*8}  {'─'*8}")
    for mode, label in [("bm25", "BM25"), ("dense", "Dense"), ("hybrid", "Hybrid"), ("reranked", "Reranked")]:
        s = summaries[mode]
        print(
            f"  {label:<12} {s['mean_ndcg_at_10']:>8.4f}  "
            f"{s['by_tier']['head']:>8.4f}  "
            f"{s['by_tier']['torso']:>8.4f}  "
            f"{s['by_tier']['tail']:>8.4f}"
        )
    print(bar)

    # Top 5 where reranked beats hybrid
    deltas = sorted(
        all_judgments,
        key=lambda j: j.get("reranked_ndcg_at_10", 0.0) - j.get("hybrid_ndcg_at_10", 0.0),
        reverse=True,
    )
    print()
    print("  Top 5 queries where Reranked beats Hybrid:")
    for j in deltas[:5]:
        h = j.get("hybrid_ndcg_at_10", 0.0)
        r = j.get("reranked_ndcg_at_10", 0.0)
        d = r - h
        print(f"    {d:>+7.4f}  [{j['tier']:5}]  \"{j['query']}\"")

    print()
    print("  Top 5 queries where Reranked loses to Hybrid:")
    for j in deltas[-5:][::-1]:
        h = j.get("hybrid_ndcg_at_10", 0.0)
        r = j.get("reranked_ndcg_at_10", 0.0)
        d = r - h
        print(f"    {d:>+7.4f}  [{j['tier']:5}]  \"{j['query']}\"")

    print(f"\n{bar}\n")

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()

    with open(QUERIES_PATH) as f:
        all_queries: list[dict] = json.load(f)
    print(f"Loaded {len(all_queries)} English v2 queries from {QUERIES_PATH.name}")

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

    # Verify backend is up
    try:
        health = _get(f"{args.backend}/health")
        print(f"Reranker backend: {args.backend}  product_count={health.get('product_count')}  "
              f"reranker={health.get('reranker')}")
    except Exception as exc:
        sys.exit(f"Cannot reach reranker backend at {args.backend}: {exc}")

    # Grade loop
    new_judgments: list[dict] = []
    started_at = datetime.now(timezone.utc).isoformat()

    for idx, q_obj in enumerate(queries, 1):
        qid, query, cat, tier = (
            q_obj["id"], q_obj["query"], q_obj["category"], q_obj["tier"]
        )

        print(f"\n[{idx:02d}/{total}] \"{query}\"  tier={tier}  category={cat}")

        judgment: dict = {
            "id": qid, "query": query, "category": cat, "tier": tier,
        }

        for mode in MODES:
            results = fetch_search_results(query, args.backend, mode, limit=args.limit)
            if not results:
                print(f"  {mode:<10} no results")
                judgment[f"{mode}_ndcg_at_10"] = 0.0
                judgment[f"{mode}_dcg_at_10"]  = 0.0
                judgment[f"{mode}_idcg_at_10"] = 0.0
                judgment[f"{mode}_grades"]     = []
                judgment[f"{mode}_results"]    = []
                continue

            if not args.no_enrich:
                results = enrich_with_description(results, args.backend)

            if args.dry_run:
                random.seed(hash(f"{qid}_{mode}"))
                grades = [random.randint(0, 3) for _ in results]
            else:
                grades = grade_with_llm(client, query, results, model=args.model)
                time.sleep(INTER_CALL_SLEEP)

            n10  = ndcg_at_k(grades)
            d10  = dcg_at_k(grades)
            id10 = dcg_at_k(sorted(grades, reverse=True))

            print(f"  {mode:<10} grades {grades}  NDCG={n10:.4f}")

            judgment[f"{mode}_ndcg_at_10"] = round(n10, 6)
            judgment[f"{mode}_dcg_at_10"]  = round(d10, 6)
            judgment[f"{mode}_idcg_at_10"] = round(id10, 6)
            judgment[f"{mode}_grades"]     = grades
            judgment[f"{mode}_results"] = [
                {
                    "rank":           r.get("rank", i + 1),
                    "product_id":     r["id"],
                    "name":           r["name"],
                    "category":       r["category"],
                    "subcategory":    r["subcategory"],
                    "brand":          r["brand"],
                    "price":          r["price"],
                    "bm25_score":     r.get("bm25_score"),
                    "embedding_score": r.get("embedding_score"),
                    "rrf_score":      r.get("rrf_score"),
                    "reranker_score": r.get("reranker_score"),
                    "rank_change":    r.get("rank_change"),
                    "grade":          g,
                }
                for i, (r, g) in enumerate(zip(results, grades))
            ]

        h_n = judgment.get("hybrid_ndcg_at_10", 0.0)
        r_n = judgment.get("reranked_ndcg_at_10", 0.0)
        print(f"  Delta (reranked - hybrid): {r_n - h_n:+.4f}")

        new_judgments.append(judgment)

        if idx % SAVE_EVERY == 0:
            save_partial(existing_judgments + new_judgments, args, started_at)
            print(f"  [partial] saved {idx} queries → {PARTIAL_PATH.name}")

    all_judgments = existing_judgments + new_judgments

    # Write judgments_v2.json
    judgments_out = {
        "generated_at": started_at,
        "backend":      args.backend,
        "model":        args.model if not args.dry_run else "dry-run",
        "k":            K,
        "query_count":  len(all_judgments),
        "queries":      all_judgments,
    }
    with open(JUDGMENTS_PATH, "w") as f:
        json.dump(judgments_out, f, indent=2, ensure_ascii=False)
    print(f"\nJudgments written → {JUDGMENTS_PATH}")

    if PARTIAL_PATH.exists():
        PARTIAL_PATH.unlink()

    # Build per-mode summaries
    summaries = {mode: build_mode_summary(all_judgments, mode) for mode in MODES}

    # Per-query breakdown with best_mode
    per_query: list[dict] = []
    for j in all_judgments:
        scores = {
            "bm25":     j.get("bm25_ndcg_at_10", 0.0),
            "dense":    j.get("dense_ndcg_at_10", 0.0),
            "hybrid":   j.get("hybrid_ndcg_at_10", 0.0),
            "reranked": j.get("reranked_ndcg_at_10", 0.0),
        }
        best_mode = max(scores, key=lambda m: scores[m])
        per_query.append({
            "query":         j["query"],
            "tier":          j["tier"],
            "category":      j["category"],
            "bm25_ndcg":     scores["bm25"],
            "dense_ndcg":    scores["dense"],
            "hybrid_ndcg":   scores["hybrid"],
            "reranked_ndcg": scores["reranked"],
            "best_mode":     best_mode,
        })

    # Deltas
    reranked_vs_hybrid_overall = round(
        summaries["reranked"]["mean_ndcg_at_10"] - summaries["hybrid"]["mean_ndcg_at_10"], 6
    )
    reranked_vs_hybrid_tail = round(
        summaries["reranked"]["by_tier"]["tail"] - summaries["hybrid"]["by_tier"]["tail"], 6
    )

    results_out = {
        "evaluated_at": started_at,
        "backend":      args.backend,
        "dataset":      "en_v2",
        "model":        args.model if not args.dry_run else "dry-run",
        "k":            K,
        "query_count":  len(all_judgments),
        "bm25":     summaries["bm25"],
        "dense":    summaries["dense"],
        "hybrid":   summaries["hybrid"],
        "reranked": summaries["reranked"],
        "deltas": {
            "reranked_vs_hybrid": {
                "mean_ndcg_at_10": reranked_vs_hybrid_overall,
                "tail_ndcg_delta": reranked_vs_hybrid_tail,
            },
        },
        "per_query": per_query,
    }
    with open(RESULTS_PATH, "w") as f:
        json.dump(results_out, f, indent=2, ensure_ascii=False)
    print(f"Four-way results written → {RESULTS_PATH}")

    print_summary(all_judgments, summaries)


if __name__ == "__main__":
    main()
