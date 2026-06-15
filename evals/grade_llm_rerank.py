#!/usr/bin/env python3
"""
grade_llm_rerank.py — Cross-Encoder vs. LLM Reasoning Reranker comparison on
the tail-query slice of the English v2 product corpus (Day 6).

For each of the 30 "tail" queries in evals/queries_v2.json, hits:
  - backend/reranker_server.py     (:8004, ?mode=reranked&limit=10)  — cross-encoder
  - backend/llm_reranker_server.py (:8006, ?limit=8)                 — LLM CoT reranker
                                    (8006 caps `limit` at 8 — its full candidate pool)

Takes the UNION of product IDs across both top-N result sets, grades the
union with a SINGLE batch Anthropic API call per query (same 0-3 rubric and
prompt pattern as evals/grade_fourway.py), then computes NDCG@10 for each
backend by looking up grades from that shared union map.

Usage
-----
    # Full run (requires ANTHROPIC_API_KEY, both backends running):
    python evals/grade_llm_rerank.py

    # Custom backends / model:
    python evals/grade_llm_rerank.py --ce-backend http://localhost:8004 \\
        --llm-backend http://localhost:8006 --model claude-haiku-4-5-20251001

    # Smoke-test without API calls (random grades):
    python evals/grade_llm_rerank.py --dry-run

    # Resume a partial run:
    python evals/grade_llm_rerank.py --resume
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
JUDGMENTS_PATH = EVALS_DIR / "judgments_v2_llm_rerank.json"
PARTIAL_PATH   = EVALS_DIR / "judgments_v2_llm_rerank_partial.json"
RESULTS_PATH   = EVALS_DIR / "llm_rerank_results.json"

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------
DEFAULT_CE_BACKEND  = "http://localhost:8004"  # backend/reranker_server.py
DEFAULT_LLM_BACKEND = "http://localhost:8006"  # backend/llm_reranker_server.py
DEFAULT_MODEL       = "claude-haiku-4-5-20251001"

K               = 10  # NDCG@10 for both backends
CE_LIMIT        = 10  # cross-encoder: hybrid top-50 -> rerank -> top 10
LLM_LIMIT       = 10   # LLM reranker's /search caps `limit` at 8 (full candidate pool)
INTER_CALL_SLEEP = 1
RETRY_WAIT       = 5
MAX_RETRIES      = 3
SAVE_EVERY       = 10

# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

def _get(url: str, timeout: int = 60) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read())


def fetch_cross_encoder_results(query: str, backend: str, limit: int = CE_LIMIT) -> list[dict]:
    """backend/reranker_server.py — ?mode=reranked&limit=N"""
    encoded = urllib.parse.quote(query, safe="")
    url = f"{backend}/search?q={encoded}&mode=reranked&limit={limit}"
    try:
        return _get(url)["results"]
    except Exception as exc:
        print(f"  [WARN] cross-encoder search failed for '{query}': {exc}", file=sys.stderr)
        return []


def fetch_llm_rerank_results(query: str, backend: str, limit: int = LLM_LIMIT) -> list[dict]:
    """backend/llm_reranker_server.py — ?limit=N (max 8)"""
    encoded = urllib.parse.quote(query, safe="")
    url = f"{backend}/search?q={encoded}&limit={limit}"
    try:
        return _get(url)["results"]
    except Exception as exc:
        print(f"  [WARN] LLM rerank search failed for '{query}': {exc}", file=sys.stderr)
        return []


def fetch_product(product_id: str, backend: str) -> dict | None:
    url = f"{backend}/product/{product_id}"
    try:
        return _get(url)
    except Exception:
        return None

# ---------------------------------------------------------------------------
# NDCG
# ---------------------------------------------------------------------------

def dcg_at_k(grades: list[float], k: int = K) -> float:
    return sum(g / math.log2(i + 2) for i, g in enumerate(grades[:k]))


def ndcg_at_k(grades: list[float], k: int = K) -> float:
    idcg = dcg_at_k(sorted(grades, reverse=True), k)
    return 0.0 if idcg == 0.0 else dcg_at_k(grades, k) / idcg

# ---------------------------------------------------------------------------
# Union of candidates across both backends
# ---------------------------------------------------------------------------

def build_union(
    ce_results: list[dict],
    llm_results: list[dict],
    ce_backend: str,
) -> list[dict]:
    """
    Union of product IDs from both top-N result sets, in the order:
    cross-encoder results first, then any LLM-reranker-only results.
    Each entry carries id/name/description for the grading prompt.
    Cross-encoder results don't include `description`, so it's fetched
    from /product/:id (LLM reranker results already include it).
    """
    union: list[dict] = []
    seen: set[str] = set()

    for r in ce_results:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        description = r.get("description")
        if description is None:
            full = fetch_product(r["id"], ce_backend)
            description = (full or {}).get("description", "")
        union.append({"id": r["id"], "name": r["name"], "description": description})

    for r in llm_results:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        union.append({"id": r["id"], "name": r["name"], "description": r.get("description", "")})

    return union

# ---------------------------------------------------------------------------
# LLM grading — batch prompt returning plain JSON array (same rubric as
# grade_fourway.py, generalised to N items = size of the union)
# ---------------------------------------------------------------------------

def _build_batch_prompt(query: str, results: list[dict]) -> str:
    lines = [
        "You are a search relevance judge for an ecommerce search system.",
        "",
        f"Query: {query}",
        "",
        f"Below are {len(results)} search results. Grade each one for relevance to the "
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
        f"Return ONLY a JSON array of {len(results)} integers, one grade per result, "
        "in order. Example: [3, 2, 1, 0, 2, 3, 1, 2, 0, 1]",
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
# Result serialisation for the judgments file
# ---------------------------------------------------------------------------

def serialize_ce_results(results: list[dict], grades: dict[str, int]) -> list[dict]:
    return [
        {
            "rank":            i + 1,
            "product_id":      r["id"],
            "name":            r["name"],
            "category":        r["category"],
            "subcategory":     r["subcategory"],
            "brand":           r["brand"],
            "price":           r["price"],
            "bm25_score":      r.get("bm25_score"),
            "embedding_score": r.get("embedding_score"),
            "rrf_score":       r.get("rrf_score"),
            "reranker_score":  r.get("reranker_score"),
            "rank_change":     r.get("rank_change"),
            "grade":           grades.get(r["id"], 0),
        }
        for i, r in enumerate(results)
    ]


def serialize_llm_results(results: list[dict], grades: dict[str, int]) -> list[dict]:
    return [
        {
            "rank":          i + 1,
            "product_id":    r["id"],
            "name":          r["name"],
            "category":      r["category"],
            "subcategory":   r["subcategory"],
            "brand":         r["brand"],
            "price":         r["price"],
            "hybrid_rank":   r.get("hybrid_rank"),
            "llm_score":     r.get("llm_score"),
            "llm_reasoning": r.get("llm_reasoning"),
            "reranked_rank": r.get("reranked_rank"),
            "rank_change":   r.get("rank_change"),
            "grade":         grades.get(r["id"], 0),
        }
        for i, r in enumerate(results)
    ]

# ---------------------------------------------------------------------------
# Args
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Cross-Encoder vs. LLM Reasoning Reranker comparison on tail queries (NDCG@10)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--ce-backend", default=DEFAULT_CE_BACKEND,
                   help=f"Cross-encoder reranker backend URL (default: {DEFAULT_CE_BACKEND})")
    p.add_argument("--llm-backend", default=DEFAULT_LLM_BACKEND,
                   help=f"LLM reasoning reranker backend URL (default: {DEFAULT_LLM_BACKEND})")
    p.add_argument("--model", default=DEFAULT_MODEL,
                   help=f"Claude model ID for grading (default: {DEFAULT_MODEL})")
    p.add_argument("--dry-run", action="store_true",
                   help="Skip API calls; use random grades for smoke testing")
    p.add_argument("--resume", action="store_true",
                   help="Skip queries already present in judgments_v2_llm_rerank.json")
    return p.parse_args()

# ---------------------------------------------------------------------------
# Partial save helper
# ---------------------------------------------------------------------------

def save_partial(judgments: list[dict], args: argparse.Namespace, started_at: str) -> None:
    out = {
        "generated_at": started_at,
        "ce_backend":   args.ce_backend,
        "llm_backend":  args.llm_backend,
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


def build_summary(all_judgments: list[dict], field: str) -> dict:
    categories = sorted({j["category"] for j in all_judgments})
    by_cat: dict[str, list[float]] = {c: [] for c in categories}
    overall: list[float] = []

    for j in all_judgments:
        n = j.get(field, 0.0)
        by_cat[j["category"]].append(n)
        overall.append(n)

    return {
        "mean_ndcg_at_10": round(mean(overall), 6),
        "by_category":     {c: round(mean(v), 6) for c, v in by_cat.items()},
    }


def print_summary(all_judgments: list[dict], ce_summary: dict, llm_summary: dict) -> None:
    bar = "─" * 78
    print(f"\n{bar}")
    print(f"  English v2 Tail Eval: Cross-Encoder vs. LLM Reasoning Reranker  (NDCG@{K})")
    print(f"  Queries evaluated: {len(all_judgments)}")
    print(bar)
    print(f"  {'Backend':<16} {'Overall':>8}")
    print(f"  {'─'*16} {'─'*8}")
    print(f"  {'Cross-Encoder':<16} {ce_summary['mean_ndcg_at_10']:>8.4f}")
    print(f"  {'LLM Reranker':<16} {llm_summary['mean_ndcg_at_10']:>8.4f}")
    print(bar)

    deltas = sorted(
        all_judgments,
        key=lambda j: j.get("llm_rerank_ndcg_at_10", 0.0) - j.get("cross_encoder_ndcg_at_10", 0.0),
        reverse=True,
    )
    print()
    print("  Top 5 queries where LLM Reranker beats Cross-Encoder:")
    for j in deltas[:5]:
        ce = j.get("cross_encoder_ndcg_at_10", 0.0)
        llm = j.get("llm_rerank_ndcg_at_10", 0.0)
        print(f"    {llm - ce:>+7.4f}  \"{j['query']}\"")

    print()
    print("  Top 5 queries where LLM Reranker loses to Cross-Encoder:")
    for j in deltas[-5:][::-1]:
        ce = j.get("cross_encoder_ndcg_at_10", 0.0)
        llm = j.get("llm_rerank_ndcg_at_10", 0.0)
        print(f"    {llm - ce:>+7.4f}  \"{j['query']}\"")

    print(f"\n{bar}\n")

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()

    with open(QUERIES_PATH) as f:
        all_queries: list[dict] = json.load(f)

    tail_queries = [q for q in all_queries if q["tier"] == "tail"]
    print(f"Loaded {len(tail_queries)} tail-tier queries from {QUERIES_PATH.name}")

    # Resume: load already-graded query IDs
    graded_ids: set[str] = set()
    existing_judgments: list[dict] = []
    if args.resume and JUDGMENTS_PATH.exists():
        with open(JUDGMENTS_PATH) as f:
            prior = json.load(f)
        existing_judgments = prior.get("queries", [])
        graded_ids = {j["id"] for j in existing_judgments}
        print(f"Resuming: {len(graded_ids)} already graded, "
              f"{len(tail_queries) - len(graded_ids)} remaining.")

    queries = [q for q in tail_queries if q["id"] not in graded_ids]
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

    # Verify backends are up
    try:
        ce_health = _get(f"{args.ce_backend}/health")
        print(f"Cross-encoder backend: {args.ce_backend}  "
              f"product_count={ce_health.get('product_count')}  "
              f"reranker={ce_health.get('reranker')}")
    except Exception as exc:
        sys.exit(f"Cannot reach cross-encoder backend at {args.ce_backend}: {exc}")

    try:
        llm_health = _get(f"{args.llm_backend}/health")
        print(f"LLM reranker backend:  {args.llm_backend}  "
              f"product_count={llm_health.get('product_count')}  "
              f"llm_model={llm_health.get('llm_model')}")
    except Exception as exc:
        sys.exit(f"Cannot reach LLM reranker backend at {args.llm_backend}: {exc}")

    # Grade loop
    new_judgments: list[dict] = []
    started_at = datetime.now(timezone.utc).isoformat()

    for idx, q_obj in enumerate(queries, 1):
        qid, query, cat, tier = (
            q_obj["id"], q_obj["query"], q_obj["category"], q_obj["tier"]
        )

        print(f"\n[{idx:02d}/{total}] \"{query}\"  category={cat}")

        ce_results  = fetch_cross_encoder_results(query, args.ce_backend, limit=CE_LIMIT)
        llm_results = fetch_llm_rerank_results(query, args.llm_backend, limit=LLM_LIMIT)

        print(f"  cross-encoder: {len(ce_results)} results   "
              f"llm-reranker: {len(llm_results)} results")

        union = build_union(ce_results, llm_results, args.ce_backend)
        print(f"  union: {len(union)} unique products")

        if args.dry_run:
            random.seed(hash(qid))
            grades_list = [random.randint(0, 3) for _ in union]
        else:
            grades_list = grade_with_llm(client, query, union, model=args.model)
            time.sleep(INTER_CALL_SLEEP)

        grades_map: dict[str, int] = {u["id"]: g for u, g in zip(union, grades_list)}

        ce_grades  = [grades_map.get(r["id"], 0) for r in ce_results]
        llm_grades = [grades_map.get(r["id"], 0) for r in llm_results]

        ce_ndcg  = ndcg_at_k(ce_grades)
        llm_ndcg = ndcg_at_k(llm_grades)

        print(f"  cross-encoder grades {ce_grades}  NDCG={ce_ndcg:.4f}")
        print(f"  llm-reranker  grades {llm_grades}  NDCG={llm_ndcg:.4f}")
        print(f"  Delta (llm - cross-encoder): {llm_ndcg - ce_ndcg:+.4f}")

        judgment = {
            "id":       qid,
            "query":    query,
            "category": cat,
            "tier":     tier,
            "union_count": len(union),
            "grades":   grades_map,
            "cross_encoder_ndcg_at_10": round(ce_ndcg, 6),
            "cross_encoder_dcg_at_10":  round(dcg_at_k(ce_grades), 6),
            "cross_encoder_idcg_at_10": round(dcg_at_k(sorted(ce_grades, reverse=True)), 6),
            "cross_encoder_grades":     ce_grades,
            "llm_rerank_ndcg_at_10":    round(llm_ndcg, 6),
            "llm_rerank_dcg_at_10":     round(dcg_at_k(llm_grades), 6),
            "llm_rerank_idcg_at_10":    round(dcg_at_k(sorted(llm_grades, reverse=True)), 6),
            "llm_rerank_grades":        llm_grades,
            "cross_encoder_results": serialize_ce_results(ce_results, grades_map),
            "llm_rerank_results":    serialize_llm_results(llm_results, grades_map),
        }

        new_judgments.append(judgment)

        if idx % SAVE_EVERY == 0:
            save_partial(existing_judgments + new_judgments, args, started_at)
            print(f"  [partial] saved {idx} queries → {PARTIAL_PATH.name}")

    all_judgments = existing_judgments + new_judgments

    # Write judgments_v2_llm_rerank.json
    judgments_out = {
        "generated_at": started_at,
        "ce_backend":   args.ce_backend,
        "llm_backend":  args.llm_backend,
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

    # Build summaries
    ce_summary  = build_summary(all_judgments, "cross_encoder_ndcg_at_10")
    llm_summary = build_summary(all_judgments, "llm_rerank_ndcg_at_10")

    per_query: list[dict] = []
    for j in all_judgments:
        ce_n  = j.get("cross_encoder_ndcg_at_10", 0.0)
        llm_n = j.get("llm_rerank_ndcg_at_10", 0.0)
        per_query.append({
            "query":               j["query"],
            "category":            j["category"],
            "cross_encoder_ndcg":  ce_n,
            "llm_rerank_ndcg":     llm_n,
            "delta":               round(llm_n - ce_n, 6),
            "best_backend":        "llm_reranker" if llm_n > ce_n
                                    else ("cross_encoder" if ce_n > llm_n else "tie"),
        })

    delta_overall = round(
        llm_summary["mean_ndcg_at_10"] - ce_summary["mean_ndcg_at_10"], 6
    )

    results_out = {
        "evaluated_at": started_at,
        "dataset":      "en_v2_tail",
        "ce_backend":   args.ce_backend,
        "llm_backend":  args.llm_backend,
        "model":        args.model if not args.dry_run else "dry-run",
        "k":            K,
        "query_count":  len(all_judgments),
        "cross_encoder": ce_summary,
        "llm_reranker":  llm_summary,
        "deltas": {
            "llm_reranker_vs_cross_encoder": {
                "mean_ndcg_at_10": delta_overall,
            },
        },
        "per_query": per_query,
    }
    with open(RESULTS_PATH, "w") as f:
        json.dump(results_out, f, indent=2, ensure_ascii=False)
    print(f"Results written → {RESULTS_PATH}")

    print_summary(all_judgments, ce_summary, llm_summary)


if __name__ == "__main__":
    main()
