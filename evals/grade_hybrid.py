#!/usr/bin/env python3
"""
grade_hybrid.py — Three-way BM25 vs dense vs hybrid comparison on Mandarin queries.

Hits a single backend at localhost:8003 with ?mode=bm25|dense|hybrid, grades
all three result sets with the same Claude-based batch grading, and emits
NDCG@10 comparisons so you can see where RRF fusion wins or loses.

Usage
-----
    # Full run (requires ANTHROPIC_API_KEY, backend running on :8003):
    python evals/grade_hybrid.py

    # Custom backend / model:
    python evals/grade_hybrid.py --backend http://localhost:8003 --model claude-haiku-4-5-20251001

    # Smoke-test without API calls (random grades):
    python evals/grade_hybrid.py --dry-run

    # Resume a partial run:
    python evals/grade_hybrid.py --resume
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
QUERIES_PATH   = EVALS_DIR / "queries_zh.json"
JUDGMENTS_PATH = EVALS_DIR / "judgments_zh.json"
PARTIAL_PATH   = EVALS_DIR / "judgments_zh_partial.json"
THREE_WAY_PATH = EVALS_DIR / "ndcg_three_way.json"

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------
DEFAULT_BACKEND = "http://localhost:8003"
DEFAULT_MODEL   = "claude-haiku-4-5-20251001"
MODES           = ["bm25", "dense", "hybrid"]
K               = 10
INTER_CALL_SLEEP = 1
RETRY_WAIT      = 5
MAX_RETRIES     = 3
SAVE_EVERY      = 10

# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

def _get(url: str, timeout: int = 20) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read())


def fetch_search_results(
    query: str, backend: str, mode: str, limit: int = K
) -> list[dict]:
    encoded = urllib.parse.quote(query, safe="")
    url = f"{backend}/search?mode={mode}&q={encoded}&limit={limit}"
    try:
        data = _get(url)
        return data.get("results", data) if isinstance(data, dict) else data
    except Exception as exc:
        print(
            f"  [WARN] search failed for '{query}' mode={mode}: {exc}",
            file=sys.stderr,
        )
        return []


def fetch_product(product_id: str, backend: str) -> dict | None:
    url = f"{backend}/product/{product_id}"
    try:
        return _get(url)
    except Exception:
        return None


def enrich_with_description(
    results: list[dict], backend: str, cache: dict[str, str]
) -> list[dict]:
    enriched = []
    for r in results:
        pid = r["id"]
        if pid not in cache:
            full = fetch_product(pid, backend)
            cache[pid] = (full or {}).get("description", "")
        r = {**r, "description": cache[pid]}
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
# LLM grading — batch prompt, one API call per (query, mode) pair
# ---------------------------------------------------------------------------

def _build_batch_prompt(query: str, results: list[dict]) -> str:
    lines = [
        "You are a search relevance judge for a Chinese ecommerce search system.",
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
        description="Three-way BM25 vs dense vs hybrid comparison on Mandarin queries (NDCG@10)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--backend",  default=DEFAULT_BACKEND,
                   help=f"Search backend URL (default: {DEFAULT_BACKEND})")
    p.add_argument("--model",    default=DEFAULT_MODEL,
                   help=f"Claude model ID (default: {DEFAULT_MODEL})")
    p.add_argument("--limit",    type=int, default=K,
                   help=f"Results to fetch and grade per query per mode (default: {K})")
    p.add_argument("--dry-run",  action="store_true",
                   help="Skip API calls; use random grades for smoke testing")
    p.add_argument("--resume",   action="store_true",
                   help="Skip queries already present in judgments_zh.json")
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
        "modes":        MODES,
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


def print_summary(all_judgments: list[dict]) -> None:
    tiers = ["head", "torso", "tail"]

    # Collect NDCG values by mode and tier
    by_tier: dict[str, dict[str, list[float]]] = {
        m: {t: [] for t in tiers} for m in MODES
    }
    overall: dict[str, list[float]] = {m: [] for m in MODES}

    for j in all_judgments:
        t = j["tier"]
        for m in MODES:
            v = j.get(f"{m}_ndcg_at_10", 0.0)
            overall[m].append(v)
            if t in by_tier[m]:
                by_tier[m][t].append(v)

    bar = "─" * 68
    print(f"\n{bar}")
    print(f"  Mandarin Query Eval: BM25 vs Dense vs Hybrid  (NDCG@{K})")
    print(f"  Queries evaluated: {len(all_judgments)}")
    print(bar)
    print(f"  {'Algorithm':<12}  {'Overall':>8}  {'Head':>8}  {'Torso':>8}  {'Tail':>8}")
    print(f"  {'─'*12}  {'─'*8}  {'─'*8}  {'─'*8}  {'─'*8}")
    for m in MODES:
        label = m.capitalize()
        row = [
            f"{mean(overall[m]):>8.4f}",
            f"{mean(by_tier[m]['head']):>8.4f}",
            f"{mean(by_tier[m]['torso']):>8.4f}",
            f"{mean(by_tier[m]['tail']):>8.4f}",
        ]
        print(f"  {label:<12}  {'  '.join(row)}")
    print(bar)

    # Top 5 where hybrid beats both other modes
    hybrid_wins = [
        j for j in all_judgments
        if (j.get("hybrid_ndcg_at_10", 0.0) > j.get("bm25_ndcg_at_10", 0.0) and
            j.get("hybrid_ndcg_at_10", 0.0) > j.get("dense_ndcg_at_10", 0.0))
    ]
    hybrid_wins.sort(
        key=lambda j: j.get("hybrid_ndcg_at_10", 0.0)
                      - max(j.get("bm25_ndcg_at_10", 0.0), j.get("dense_ndcg_at_10", 0.0)),
        reverse=True,
    )
    print()
    print("  Top 5 queries where Hybrid beats both BM25 and Dense:")
    for j in hybrid_wins[:5]:
        h  = j.get("hybrid_ndcg_at_10", 0.0)
        b  = j.get("bm25_ndcg_at_10",  0.0)
        d  = j.get("dense_ndcg_at_10", 0.0)
        gain = h - max(b, d)
        print(f"    {gain:>+7.4f}  [{j['tier']:5}]  \"{j['query']}\"  "
              f"(bm25={b:.3f}, dense={d:.3f}, hybrid={h:.3f})")

    # Top 5 where hybrid loses to either mode
    hybrid_loses = [
        j for j in all_judgments
        if (j.get("hybrid_ndcg_at_10", 0.0) < j.get("bm25_ndcg_at_10", 0.0) or
            j.get("hybrid_ndcg_at_10", 0.0) < j.get("dense_ndcg_at_10", 0.0))
    ]
    hybrid_loses.sort(
        key=lambda j: j.get("hybrid_ndcg_at_10", 0.0)
                      - max(j.get("bm25_ndcg_at_10", 0.0), j.get("dense_ndcg_at_10", 0.0)),
    )
    print()
    print("  Top 5 queries where Hybrid loses to BM25 or Dense:")
    for j in hybrid_loses[:5]:
        h    = j.get("hybrid_ndcg_at_10", 0.0)
        b    = j.get("bm25_ndcg_at_10",  0.0)
        d    = j.get("dense_ndcg_at_10", 0.0)
        loss = h - max(b, d)
        print(f"    {loss:>+7.4f}  [{j['tier']:5}]  \"{j['query']}\"  "
              f"(bm25={b:.3f}, dense={d:.3f}, hybrid={h:.3f})")

    print(f"\n{bar}\n")

# ---------------------------------------------------------------------------
# Rank / score helpers
#
# The hybrid backend names rank and score fields differently per mode:
#   mode=bm25:    bm25_rank,  bm25_score
#   mode=dense:   dense_rank, embedding_score
#   mode=hybrid:  rrf_rank (absent — fall back to list position), rrf_score
# ---------------------------------------------------------------------------

_RANK_FIELD  = {"bm25": "bm25_rank", "dense": "dense_rank", "hybrid": "rrf_rank"}
_SCORE_FIELD = {"bm25": "bm25_score", "dense": "embedding_score", "hybrid": "rrf_score"}


def _result_rank(r: dict, mode: str, position: int) -> int:
    """Return the rank for a result, falling back to list position if field is absent."""
    field = _RANK_FIELD.get(mode)
    if field and r.get(field) is not None:
        return r[field]
    # secondary: try any recognised rank field before giving up
    for f in ("bm25_rank", "dense_rank", "rrf_rank", "rank"):
        if r.get(f) is not None:
            return r[f]
    return position


def _result_score(r: dict, mode: str):
    """Return the primary relevance score for a result, or None if unavailable."""
    field = _SCORE_FIELD.get(mode)
    if field and r.get(field) is not None:
        return r[field]
    for f in ("rrf_score", "bm25_score", "embedding_score", "score"):
        if r.get(f) is not None:
            return r[f]
    return None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()

    with open(QUERIES_PATH) as f:
        all_queries: list[dict] = json.load(f)
    print(f"Loaded {len(all_queries)} Mandarin queries from {QUERIES_PATH.name}")

    # Resume: load already-graded query IDs
    graded_ids: set[str] = set()
    existing_judgments: list[dict] = []
    if args.resume and JUDGMENTS_PATH.exists():
        with open(JUDGMENTS_PATH) as f:
            prior = json.load(f)
        existing_judgments = prior.get("queries", [])
        graded_ids = {j["id"] for j in existing_judgments}
        print(
            f"Resuming: {len(graded_ids)} already graded, "
            f"{len(all_queries) - len(graded_ids)} remaining."
        )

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
        print(f"Backend: {args.backend}  product_count={health.get('product_count')}")
    except Exception as exc:
        sys.exit(f"Cannot reach backend at {args.backend}: {exc}")

    # Description cache — shared across all modes for the same product
    desc_cache: dict[str, str] = {}

    # Grade loop
    new_judgments: list[dict] = []
    started_at = datetime.now(timezone.utc).isoformat()

    for idx, q_obj in enumerate(queries, 1):
        qid, query, cat, tier = (
            q_obj["id"], q_obj["query"], q_obj["category"], q_obj["tier"]
        )

        print(f"\n[{idx:02d}/{total}] \"{query}\"  tier={tier}")

        judgment: dict = {
            "id": qid, "query": query, "category": cat, "tier": tier,
        }

        for mode in MODES:
            results = fetch_search_results(query, args.backend, mode, limit=args.limit)
            if not results:
                print(f"  {mode:<8} no results")
                judgment[f"{mode}_ndcg_at_10"] = 0.0
                judgment[f"{mode}_dcg_at_10"]  = 0.0
                judgment[f"{mode}_idcg_at_10"] = 0.0
                judgment[f"{mode}_grades"]     = []
                judgment[f"{mode}_results"]    = []
                continue

            if not args.no_enrich:
                results = enrich_with_description(results, args.backend, desc_cache)

            if args.dry_run:
                random.seed(hash(f"{qid}_{mode}"))
                grades = [random.randint(0, 3) for _ in results]
            else:
                grades = grade_with_llm(client, query, results, model=args.model)
                time.sleep(INTER_CALL_SLEEP)

            n10  = ndcg_at_k(grades)
            d10  = dcg_at_k(grades)
            id10 = dcg_at_k(sorted(grades, reverse=True))

            print(f"  {mode:<8} grades {grades}  NDCG={n10:.4f}")

            judgment[f"{mode}_ndcg_at_10"] = round(n10, 6)
            judgment[f"{mode}_dcg_at_10"]  = round(d10, 6)
            judgment[f"{mode}_idcg_at_10"] = round(id10, 6)
            judgment[f"{mode}_grades"]     = grades
            judgment[f"{mode}_results"]    = [
                {
                    "rank":        _result_rank(r, mode, pos),
                    "product_id":  r["id"],
                    "name":        r["name"],
                    "category":    r["category"],
                    "subcategory": r["subcategory"],
                    "brand":       r["brand"],
                    "price":       r["price"],
                    "score":       _result_score(r, mode),
                    "grade":       g,
                }
                for pos, (r, g) in enumerate(zip(results, grades), 1)
            ]

        b = judgment.get("bm25_ndcg_at_10",   0.0)
        d = judgment.get("dense_ndcg_at_10",  0.0)
        h = judgment.get("hybrid_ndcg_at_10", 0.0)
        print(f"  bm25={b:.4f}  dense={d:.4f}  hybrid={h:.4f}")

        new_judgments.append(judgment)

        if idx % SAVE_EVERY == 0:
            save_partial(existing_judgments + new_judgments, args, started_at)
            print(f"  [partial] saved {idx} queries → {PARTIAL_PATH.name}")

    all_judgments = existing_judgments + new_judgments

    # Write judgments_zh.json
    judgments_out = {
        "generated_at": started_at,
        "backend":      args.backend,
        "model":        args.model if not args.dry_run else "dry-run",
        "modes":        MODES,
        "k":            K,
        "query_count":  len(all_judgments),
        "queries":      all_judgments,
    }
    with open(JUDGMENTS_PATH, "w") as f:
        json.dump(judgments_out, f, indent=2, ensure_ascii=False)
    print(f"\nJudgments written → {JUDGMENTS_PATH}")

    if PARTIAL_PATH.exists():
        PARTIAL_PATH.unlink()

    # Write ndcg_three_way.json
    def best_mode(j: dict) -> str:
        scores = {m: j.get(f"{m}_ndcg_at_10", 0.0) for m in MODES}
        return max(scores, key=scores.__getitem__)

    three_way: list[dict] = [
        {
            "id":          j["id"],
            "query":       j["query"],
            "category":    j["category"],
            "tier":        j["tier"],
            "bm25_ndcg":   j.get("bm25_ndcg_at_10",   0.0),
            "dense_ndcg":  j.get("dense_ndcg_at_10",  0.0),
            "hybrid_ndcg": j.get("hybrid_ndcg_at_10", 0.0),
            "best_mode":   best_mode(j),
        }
        for j in all_judgments
    ]
    with open(THREE_WAY_PATH, "w") as f:
        json.dump(three_way, f, indent=2, ensure_ascii=False)
    print(f"Three-way NDCG written → {THREE_WAY_PATH}")

    print_summary(all_judgments)


if __name__ == "__main__":
    main()
