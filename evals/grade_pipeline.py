#!/usr/bin/env python3
"""
grade_pipeline.py — Day 5 routed-pipeline eval.

Reuses the same 60 English v2 queries (evals/queries_v2.json) from Day 4.
For each query, hits TWO backends concurrently with asyncio:

  - http://localhost:8005/search                 (Day 5 unified pipeline, auto-routed)
  - http://localhost:8004/search?mode=reranked   (Day 4 always-rerank baseline)

Running both requests concurrently (instead of sequentially) roughly halves
the wall-clock time of the eval, since each reranked call costs ~150-300ms.

Only the pipeline (8005) results are graded with the LLM (one batch call per
query grades all 10 results). The Day 4 reranked NDCG is pulled from
evals/fourway_results.json (already graded on Day 4) and reported as a fixed
baseline. The 8004 latency numbers ARE used live, though — they form the
"always rerank" baseline for the latency-savings comparison.

Usage
-----
    # Full run (requires ANTHROPIC_API_KEY, both backends running):
    python evals/grade_pipeline.py

    # Smoke-test without API calls (random grades):
    python evals/grade_pipeline.py --dry-run

    # Resume a partial run:
    python evals/grade_pipeline.py --resume
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
EVALS_DIR        = Path(__file__).parent
DATA_DIR         = EVALS_DIR.parent / "data"
QUERIES_PATH     = EVALS_DIR / "queries_v2.json"
PRODUCTS_V3_PATH = DATA_DIR / "products_v3.json"
FOURWAY_PATH     = EVALS_DIR / "fourway_results.json"
PARTIAL_PATH     = EVALS_DIR / "pipeline_results_partial.json"
RESULTS_PATH     = EVALS_DIR / "pipeline_results.json"

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------
PIPELINE_BACKEND = "http://localhost:8005"
DAY4_BACKEND     = "http://localhost:8004"
DEFAULT_MODEL    = "claude-haiku-4-5-20251001"
K                = 10
INTER_CALL_SLEEP = 1
RETRY_WAIT       = 5
MAX_RETRIES      = 3
SAVE_EVERY       = 10
DAY4_FALLBACK_NDCG = 0.9429

# ---------------------------------------------------------------------------
# HTTP helpers (async, run both backends concurrently)
# ---------------------------------------------------------------------------

async def fetch_pipeline(client: httpx.AsyncClient, query: str, limit: int = K) -> dict | None:
    try:
        resp = await client.get(f"{PIPELINE_BACKEND}/search", params={"q": query, "limit": limit})
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        print(f"  [WARN] pipeline (8005) search failed for '{query}': {exc}", file=sys.stderr)
        return None


async def fetch_day4(client: httpx.AsyncClient, query: str, limit: int = K) -> dict | None:
    try:
        resp = await client.get(
            f"{DAY4_BACKEND}/search", params={"q": query, "mode": "reranked", "limit": limit}
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        print(f"  [WARN] day4 (8004) search failed for '{query}': {exc}", file=sys.stderr)
        return None


async def fetch_both(client: httpx.AsyncClient, query: str, limit: int = K) -> tuple[dict | None, dict | None]:
    """Hit the pipeline (8005) and Day 4 reranked (8004) endpoints concurrently."""
    return await asyncio.gather(
        fetch_pipeline(client, query, limit),
        fetch_day4(client, query, limit),
    )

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


def grade_with_llm(client, query: str, results: list[dict], model: str) -> list[int]:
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
        description="Day 5 routed-pipeline eval (NDCG@10 + latency vs Day 4 always-rerank)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--model", default=DEFAULT_MODEL,
                   help=f"Claude model ID (default: {DEFAULT_MODEL})")
    p.add_argument("--limit", type=int, default=K,
                   help=f"Results to fetch and grade per query (default: {K})")
    p.add_argument("--dry-run", action="store_true",
                   help="Skip API calls; use random grades for smoke testing")
    p.add_argument("--resume", action="store_true",
                   help="Skip queries already present in pipeline_results_partial.json")
    return p.parse_args()

# ---------------------------------------------------------------------------
# Partial save helper
# ---------------------------------------------------------------------------

def save_partial(per_query: list[dict], args: argparse.Namespace, started_at: str) -> None:
    out = {
        "generated_at": started_at,
        "model":        args.model if not args.dry_run else "dry-run",
        "k":            K,
        "query_count":  len(per_query),
        "per_query":    per_query,
    }
    with open(PARTIAL_PATH, "w") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def mean(vals: list[float]) -> float:
    return sum(vals) / len(vals) if vals else 0.0


def load_day4_baseline() -> float:
    try:
        with open(FOURWAY_PATH) as f:
            fourway = json.load(f)
        return fourway["reranked"]["mean_ndcg_at_10"]
    except Exception:
        return DAY4_FALLBACK_NDCG

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main_async() -> None:
    args = parse_args()

    with open(QUERIES_PATH) as f:
        all_queries: list[dict] = json.load(f)
    print(f"Loaded {len(all_queries)} English v2 queries from {QUERIES_PATH.name}")

    # Local product lookup for v3 corpus (pipeline results don't carry
    # descriptions, and pipeline_server has no /product/:id endpoint).
    with open(PRODUCTS_V3_PATH, encoding="utf-8") as f:
        v3_products: list[dict] = json.load(f)
    v3_by_id = {p["id"]: p for p in v3_products}
    print(f"Loaded {len(v3_products):,} English v3 products for description lookup.")

    # Resume: load already-graded query IDs
    graded_ids: set[str] = set()
    existing_per_query: list[dict] = []
    if args.resume and PARTIAL_PATH.exists():
        with open(PARTIAL_PATH) as f:
            prior = json.load(f)
        existing_per_query = prior.get("per_query", [])
        graded_ids = {j["id"] for j in existing_per_query}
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

    # Verify backends are up
    async with httpx.AsyncClient(timeout=60) as http_client:
        try:
            pl_health = (await http_client.get(f"{PIPELINE_BACKEND}/health")).json()
            print(f"Pipeline backend (8005): product_count={pl_health.get('product_count')} "
                  f"dataset={pl_health.get('dataset')}")
        except Exception as exc:
            sys.exit(f"Cannot reach pipeline backend at {PIPELINE_BACKEND}: {exc}")

        try:
            d4_health = (await http_client.get(f"{DAY4_BACKEND}/health")).json()
            print(f"Day 4 backend (8004): product_count={d4_health.get('product_count')} "
                  f"dataset={d4_health.get('dataset')}")
        except Exception as exc:
            sys.exit(f"Cannot reach Day 4 backend at {DAY4_BACKEND}: {exc}")

        new_per_query: list[dict] = []
        started_at = datetime.now(timezone.utc).isoformat()

        for idx, q_obj in enumerate(queries, 1):
            qid, query, cat, tier = (
                q_obj["id"], q_obj["query"], q_obj["category"], q_obj["tier"]
            )
            print(f"\n[{idx:02d}/{total}] \"{query}\"  tier={tier}  category={cat}")

            pipeline_resp, day4_resp = await fetch_both(http_client, query, limit=args.limit)

            # ---- Pipeline (8005) results -----------------------------------
            query_tier  = pipeline_resp.get("query_tier")  if pipeline_resp else None
            route_taken = pipeline_resp.get("route_taken") if pipeline_resp else None
            pipeline_latency_ms = (
                pipeline_resp.get("latency_ms", {}).get("total_ms") if pipeline_resp else None
            )
            pipeline_results = pipeline_resp.get("results", []) if pipeline_resp else []

            # Enrich with descriptions from the local v3 corpus for grading.
            enriched = []
            for r in pipeline_results:
                product = v3_by_id.get(r["id"])
                desc = product.get("description", "") if product else ""
                enriched.append({**r, "description": desc})

            if args.dry_run:
                random.seed(hash(f"{qid}_pipeline"))
                grades = [random.randint(0, 3) for _ in enriched]
            else:
                grades = grade_with_llm(client, query, enriched, model=args.model)
                time.sleep(INTER_CALL_SLEEP)

            n10  = ndcg_at_k(grades)
            d10  = dcg_at_k(grades)
            id10 = dcg_at_k(sorted(grades, reverse=True))

            print(f"  pipeline   tier={query_tier:<13} route={route_taken:<13} "
                  f"latency={pipeline_latency_ms}ms  grades={grades}  NDCG={n10:.4f}")

            # ---- Day 4 (8004) latency, for "always rerank" baseline --------
            day4_latency_ms = (
                day4_resp.get("latency_ms", {}).get("total_ms") if day4_resp else None
            )
            print(f"  day4       latency={day4_latency_ms}ms (reranked, not regraded)")

            new_per_query.append({
                "id":                  qid,
                "query":               query,
                "category":            cat,
                "tier":                tier,
                "query_tier":          query_tier,
                "route_taken":         route_taken,
                "pipeline_ndcg_at_10": round(n10, 6),
                "pipeline_dcg_at_10":  round(d10, 6),
                "pipeline_idcg_at_10": round(id10, 6),
                "pipeline_grades":     grades,
                "pipeline_latency_ms": pipeline_latency_ms,
                "day4_latency_ms":     day4_latency_ms,
            })

            if idx % SAVE_EVERY == 0:
                save_partial(existing_per_query + new_per_query, args, started_at)
                print(f"  [partial] saved {idx} queries → {PARTIAL_PATH.name}")

    all_per_query = existing_per_query + new_per_query

    if PARTIAL_PATH.exists():
        PARTIAL_PATH.unlink()

    # -------------------------------------------------------------------
    # Aggregate
    # -------------------------------------------------------------------
    overall_ndcg: list[float] = [j["pipeline_ndcg_at_10"] for j in all_per_query]

    by_tier: dict[str, list[float]] = {"head_or_torso": [], "tail": []}
    by_route: dict[str, dict] = {
        "full_pipeline": {"ndcgs": [], "latencies": []},
        "hybrid_only":   {"ndcgs": [], "latencies": []},
    }
    all_total_latencies: list[float] = []
    day4_latencies: list[float] = []

    for j in all_per_query:
        qt = j["query_tier"]
        rt = j["route_taken"]
        n  = j["pipeline_ndcg_at_10"]
        lat = j["pipeline_latency_ms"]

        if qt in by_tier:
            by_tier[qt].append(n)
        if rt in by_route:
            by_route[rt]["ndcgs"].append(n)
            if lat is not None:
                by_route[rt]["latencies"].append(lat)
        if lat is not None:
            all_total_latencies.append(lat)
        if j["day4_latency_ms"] is not None:
            day4_latencies.append(j["day4_latency_ms"])

    day4_baseline_ndcg = load_day4_baseline()

    full_pipeline_count = len(by_route["full_pipeline"]["ndcgs"])
    hybrid_only_count   = len(by_route["hybrid_only"]["ndcgs"])
    total_count         = len(all_per_query)

    avg_total_ms        = mean(all_total_latencies)
    avg_full_pipeline_ms = mean(by_route["full_pipeline"]["latencies"])
    avg_hybrid_only_ms  = mean(by_route["hybrid_only"]["latencies"])
    avg_always_rerank_ms = mean(day4_latencies)

    savings_pct = (
        (avg_always_rerank_ms - avg_total_ms) / avg_always_rerank_ms * 100
        if avg_always_rerank_ms else 0.0
    )

    results_out = {
        "evaluated_at": started_at,
        "dataset":      "en_v3 (pipeline) vs en_v2 (day4 baseline)",
        "model":        args.model if not args.dry_run else "dry-run",
        "k":            K,
        "query_count":  total_count,
        "pipeline": {
            "mean_ndcg_at_10": round(mean(overall_ndcg), 6),
            "by_tier": {
                "head_or_torso": round(mean(by_tier["head_or_torso"]), 6),
                "tail":          round(mean(by_tier["tail"]), 6),
            },
            "by_route": {
                "full_pipeline": {
                    "count":          full_pipeline_count,
                    "mean_ndcg":      round(mean(by_route["full_pipeline"]["ndcgs"]), 6),
                    "avg_latency_ms": round(avg_full_pipeline_ms, 2),
                },
                "hybrid_only": {
                    "count":          hybrid_only_count,
                    "mean_ndcg":      round(mean(by_route["hybrid_only"]["ndcgs"]), 6),
                    "avg_latency_ms": round(avg_hybrid_only_ms, 2),
                },
            },
        },
        "day4_reranked_baseline": {
            "mean_ndcg_at_10": day4_baseline_ndcg,
        },
        "routing_distribution": {
            "tail_queries":            full_pipeline_count,
            "head_or_torso_queries":   hybrid_only_count,
            "pct_routed_to_full_pipeline": round(full_pipeline_count / total_count, 6) if total_count else 0.0,
        },
        "latency_analysis": {
            "avg_total_ms":         round(avg_total_ms, 2),
            "avg_full_pipeline_ms": round(avg_full_pipeline_ms, 2),
            "avg_hybrid_only_ms":   round(avg_hybrid_only_ms, 2),
            "avg_always_rerank_ms": round(avg_always_rerank_ms, 2),
            "estimated_savings_vs_always_rerank": f"{savings_pct:.1f}%",
        },
        "per_query": all_per_query,
    }

    with open(RESULTS_PATH, "w") as f:
        json.dump(results_out, f, indent=2, ensure_ascii=False)
    print(f"\nPipeline results written → {RESULTS_PATH}")

    print_summary(results_out)


def print_summary(results_out: dict) -> None:
    bar = "─" * 78
    rd  = results_out["routing_distribution"]
    pl  = results_out["pipeline"]
    la  = results_out["latency_analysis"]
    total = results_out["query_count"]

    pct_tail = rd["tail_queries"] / total * 100 if total else 0.0
    pct_head = rd["head_or_torso_queries"] / total * 100 if total else 0.0

    print(f"\n{bar}")
    print(f"  Day 5 Routed Pipeline Eval  (NDCG@{results_out['k']})")
    print(f"  Queries evaluated: {total}")
    print(bar)
    print(f"  Routing distribution: {pct_tail:.1f}% tail, {pct_head:.1f}% head/torso")
    print(f"  Pipeline mean NDCG: {pl['mean_ndcg_at_10']:.4f}")
    print(f"  Day 4 reranked baseline: {results_out['day4_reranked_baseline']['mean_ndcg_at_10']:.4f}")
    print(f"  Avg latency full pipeline: {la['avg_full_pipeline_ms']:.0f}ms")
    print(f"  Avg latency hybrid only: {la['avg_hybrid_only_ms']:.0f}ms")
    print(f"  Estimated avg latency with routing: {la['avg_total_ms']:.0f}ms")
    print(f"  vs always reranking: {la['avg_always_rerank_ms']:.0f}ms")
    print(f"  Latency savings: {la['estimated_savings_vs_always_rerank']}")
    print(f"{bar}\n")


def main() -> None:
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
