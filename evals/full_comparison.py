#!/usr/bin/env python3
"""
full_comparison.py — Five-way search stack comparison (Day 1-5), NDCG@10.

Reads existing eval result files only (no re-running):
  - evals/fourway_results.json  (Day 1-4: BM25 / Dense / Hybrid / Reranked, en_v2)
  - evals/pipeline_results.json (Day 5: routed pipeline, en_v3)

Day 5's head/torso/tail breakdown is computed by grouping pipeline_results.json's
per_query records by their original "tier" field (head/torso/tail), since
pipeline_results.json's own by_tier only distinguishes head_or_torso vs tail.

Writes evals/full_comparison_summary.json and prints the comparison table.
"""

import json
from pathlib import Path

EVALS_DIR     = Path(__file__).parent
FOURWAY_PATH  = EVALS_DIR / "fourway_results.json"
PIPELINE_PATH = EVALS_DIR / "pipeline_results.json"
OUT_PATH      = EVALS_DIR / "full_comparison_summary.json"

TIE_EPS = 0.001  # NDCG difference within which two algorithms are considered tied

DAY_NUM = {
    "Day 1 BM25": "1", "Day 2 Dense": "2", "Day 3 Hybrid": "3",
    "Day 4 Reranked": "4", "Day 5 Pipeline": "5",
}


def mean(vals: list[float]) -> float:
    return sum(vals) / len(vals) if vals else 0.0


def main() -> None:
    with open(FOURWAY_PATH) as f:
        fourway = json.load(f)
    with open(PIPELINE_PATH) as f:
        pipeline = json.load(f)

    rows = {
        "Day 1 BM25":     {"overall": fourway["bm25"]["mean_ndcg_at_10"],     **fourway["bm25"]["by_tier"]},
        "Day 2 Dense":    {"overall": fourway["dense"]["mean_ndcg_at_10"],    **fourway["dense"]["by_tier"]},
        "Day 3 Hybrid":   {"overall": fourway["hybrid"]["mean_ndcg_at_10"],   **fourway["hybrid"]["by_tier"]},
        "Day 4 Reranked": {"overall": fourway["reranked"]["mean_ndcg_at_10"], **fourway["reranked"]["by_tier"]},
    }

    # Day 5: regroup per_query NDCGs by their original head/torso/tail tier.
    by_tier_ndcgs: dict[str, list[float]] = {"head": [], "torso": [], "tail": []}
    for q in pipeline["per_query"]:
        by_tier_ndcgs[q["tier"]].append(q["pipeline_ndcg_at_10"])

    rows["Day 5 Pipeline"] = {
        "overall": pipeline["pipeline"]["mean_ndcg_at_10"],
        "head":    mean(by_tier_ndcgs["head"]),
        "torso":   mean(by_tier_ndcgs["torso"]),
        "tail":    mean(by_tier_ndcgs["tail"]),
    }

    # Best algorithm per column (ties within TIE_EPS shown as "DayX/DayY").
    columns = ["overall", "head", "torso", "tail"]
    best = {}
    for col in columns:
        col_vals = {algo: vals[col] for algo, vals in rows.items()}
        max_val = max(col_vals.values())
        winners = [DAY_NUM[a] for a, v in col_vals.items() if max_val - v <= TIE_EPS]
        best[col] = "Day" + "/".join(winners)

    # Routing distribution + pipeline quality vs always-reranking.
    pct_tail = pipeline["routing_distribution"]["pct_routed_to_full_pipeline"] * 100
    pct_head = 100 - pct_tail
    pipeline_ndcg     = pipeline["pipeline"]["mean_ndcg_at_10"]
    always_rerank_ndcg = pipeline["day4_reranked_baseline"]["mean_ndcg_at_10"]
    quality_delta = pipeline_ndcg - always_rerank_ndcg

    # ---- Print table ----
    bar = "═" * 58
    print(bar)
    print("  Complete Search Stack Progression — NDCG@10")
    print(bar)
    print(f"  {'Algorithm':<17} {'Overall':>7}   {'Head':>5}   {'Torso':>5}   {'Tail':>5}")
    print(f"  {'─'*17} {'─'*7}   {'─'*5}   {'─'*5}   {'─'*5}")
    for algo, vals in rows.items():
        print(f"  {algo:<17} {vals['overall']:>7.4f}   {vals['head']:>5.3f}   {vals['torso']:>5.3f}   {vals['tail']:>5.3f}")
    print(f"  {'─'*17} {'─'*7}   {'─'*5}   {'─'*5}   {'─'*5}")
    print(f"  {'Best algorithm':<17} {best['overall']:>7}   {best['head']:>5}   {best['torso']:>5}   {best['tail']:>5}")
    print(bar)
    print()
    print(f"  Routing: {pct_tail:.0f}% tail → full pipeline, {pct_head:.0f}% head/torso → hybrid")
    sign = "+" if quality_delta >= 0 else ""
    print(f"  Pipeline quality vs always-reranking: {sign}{quality_delta:.4f} NDCG")
    print()

    # ---- Save summary JSON ----
    summary = {
        "source_files": {
            "fourway":  FOURWAY_PATH.name,
            "pipeline": PIPELINE_PATH.name,
        },
        "ndcg_at_10": {
            algo: {k: round(v, 6) for k, v in vals.items()}
            for algo, vals in rows.items()
        },
        "best_algorithm": best,
        "routing": {
            "pct_tail_to_full_pipeline":   round(pct_tail, 2),
            "pct_head_or_torso_to_hybrid": round(pct_head, 2),
        },
        "pipeline_vs_always_rerank": {
            "pipeline_mean_ndcg":      round(pipeline_ndcg, 6),
            "always_rerank_mean_ndcg": round(always_rerank_ndcg, 6),
            "delta":                   round(quality_delta, 6),
        },
    }
    with open(OUT_PATH, "w") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"Summary written → {OUT_PATH}")


if __name__ == "__main__":
    main()
