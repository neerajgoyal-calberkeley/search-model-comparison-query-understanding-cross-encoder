"""
Reciprocal Rank Fusion (RRF) — pure utility module, no FastAPI dependency.

Formula (Cormack et al. 2009):
    score(d) = Σ 1 / (k + rank(d))
where rank is 1-indexed and k=60 is the standard damping constant.

k=60 prevents a single rank-1 result from dominating (1/61 ≈ 0.016)
while still rewarding high ranks. Lower k = more aggressive top-rank weighting.

Tie-breaking: when two products have identical RRF scores, the one with
the better dense rank is preferred (dense retrieval is the "smarter" arm).
"""


def reciprocal_rank_fusion(
    bm25_ids: list[str],
    dense_ids: list[str],
    k: int = 60,
) -> list[tuple[str, float]]:
    """
    Merge two ranked lists into a single RRF-scored ranking.

    Args:
        bm25_ids:  Product IDs ordered best-first by BM25 (up to top-100).
        dense_ids: Product IDs ordered best-first by bi-encoder (up to top-100).
        k:         Damping constant (default 60, per Cormack et al. 2009).

    Returns:
        List of (product_id, rrf_score) sorted descending by rrf_score.
        Products that appear in only one list still contribute their
        single-arm score; the missing arm contributes 0.
    """
    scores: dict[str, float] = {}

    for rank, pid in enumerate(bm25_ids, start=1):
        scores[pid] = scores.get(pid, 0.0) + 1.0 / (k + rank)

    for rank, pid in enumerate(dense_ids, start=1):
        scores[pid] = scores.get(pid, 0.0) + 1.0 / (k + rank)

    # Tie-break by dense rank (lower index = higher priority)
    dense_rank_of: dict[str, int] = {pid: rank for rank, pid in enumerate(dense_ids)}

    return sorted(
        scores.items(),
        key=lambda item: (-item[1], dense_rank_of.get(item[0], len(dense_ids))),
    )
