"""
Coupang Search — Unified Pipeline Backend, Automatic Routing (Day 5)
Corpus: data/products_v2.json. Run: uvicorn backend.pipeline_server:app --port 8005

Reuses reranker_server.py's retrieval primitives (_retrieve_bm25, _retrieve_dense,
_rerank_candidates, _serialize) by pointing its module globals at the v3 corpus/index
— no retrieval logic is reimplemented, only routing + per-stage timing.

classify_query() -> 'tail' (hybrid top-50 + rerank, route="full_pipeline")
                   | 'head_or_torso' (hybrid top-100 only, route="hybrid_only")
"""

import asyncio
import json
import time
from pathlib import Path

import faiss
import numpy as np
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer

from . import rrf as rrf_mod
from . import reranker_server as rs

app = FastAPI(title="Coupang Search API — Unified Pipeline (Day 5)", version="5.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])

_BACKEND_DIR = Path(__file__).parent
_DATA_DIR    = _BACKEND_DIR.parent / "data"
_INDEX_PATH  = _BACKEND_DIR / "faiss_en_v2.index"

_routing_stats = {
    "full_pipeline": 0, "hybrid_only": 0,
    "full_pipeline_latencies_ms": [], "hybrid_only_latencies_ms": [],
}

# Strong signal: an explicit price ceiling (worth 2 points on its own).
_PRICE_WORDS = [
    "under $", "below $", "less than $", "budget", "cheap", "affordable",
    "under 1", "under 2", "under 3", "under 4", "under 5",
]

# Specific technical attribute — only the first match counts (max 1 point).
_ATTRIBUTE_WORDS = [
    "waterproof", "noise cancelling", "noise-cancelling",
    "battery life", "cruelty-free", "cruelty free",
    "organic", "hypoallergenic", "lightweight",
    "anti-aging", "anti aging", "spf", "hepa",
    "non-slip", "non slip", "adjustable", "rechargeable",
    "wide fit", "extra wide", "hot-swap", "rgb backlit",
]

# Specific use-case phrase (must be a phrase, not just the bare word "for").
_USE_CASE_PHRASES = [
    "for hiking", "for running", "for travel",
    "for gym", "for office", "for sensitive skin",
    "for beginners", "for swimming", "for cycling",
    "for gaming", "for hot sleepers", "for pet hair",
    "for oily skin", "for dry skin", "for college",
    "for programming", "for work", "for outdoor",
]

# Skin/hair/fit specificity.
_SPECIFIC_PHRASES = [
    "sensitive skin", "oily skin", "dry skin",
    "combination skin", "damaged hair", "color treated",
    "wide feet", "narrow feet", "overpronation",
]

def _classify_with_signals(query: str) -> tuple[str, int]:
    """Return (tier, tail_signals). tier is 'head', 'tail', or 'head_or_torso'."""
    tokens = query.lower().split()
    q = query.lower()
    if len(tokens) <= 2:
        return "head", 0
    if len(tokens) >= 6:
        return "tail", 0
    tail_signals = 0
    if any(w in q for w in _PRICE_WORDS):
        tail_signals += 2
    for attr in _ATTRIBUTE_WORDS:
        if attr in q:
            tail_signals += 1
            break
    if any(uc in q for uc in _USE_CASE_PHRASES):
        tail_signals += 1
    if any(s in q for s in _SPECIFIC_PHRASES):
        tail_signals += 1
    if tail_signals >= 2:
        return "tail", tail_signals
    return "head_or_torso", tail_signals

def classify_query(query: str) -> str:
    """Rule-based tier classifier, <1ms. Returns 'head', 'tail', or 'head_or_torso'."""
    return _classify_with_signals(query)[0]

@app.on_event("startup")
def _startup() -> None:
    products_path = _DATA_DIR / "products_v2.json"
    print(f"Loading {products_path} …", flush=True)
    with open(products_path, encoding="utf-8") as f:
        rs._products = json.load(f)
    rs._by_id      = {p["id"]: p for p in rs._products}
    rs._categories = sorted({p["category"] for p in rs._products})
    print(f"Loaded {len(rs._products):,} English v3 products.", flush=True)
    print("Loading all-MiniLM-L6-v2 …", flush=True)
    rs._dense_model = SentenceTransformer("all-MiniLM-L6-v2")
    if _INDEX_PATH.exists():
        print(f"Loading FAISS index from {_INDEX_PATH} …", flush=True)
        rs._faiss_index = faiss.read_index(str(_INDEX_PATH))
        print(f"FAISS index loaded — {rs._faiss_index.ntotal:,} vectors.", flush=True)
    else:
        print("Building FAISS index (encoding 5K v3 products) …", flush=True)
        t0 = time.time()
        texts = [rs._product_text_dense(p) for p in rs._products]
        embeddings = rs._dense_model.encode(
            texts, batch_size=128, show_progress_bar=True, normalize_embeddings=True,
        ).astype(np.float32)
        rs._faiss_index = faiss.IndexFlatIP(embeddings.shape[1])
        rs._faiss_index.add(embeddings)
        faiss.write_index(rs._faiss_index, str(_INDEX_PATH))
        print(f"FAISS index built in {round((time.time() - t0) * 1000):,} ms.", flush=True)
    print("Building BM25 indexes …", flush=True)
    rs._bm25_indexes = {
        field: BM25Okapi([rs._tokenise_en(rs._field_text(p, field)) for p in rs._products])
        for field in rs._FIELD_WEIGHTS
    }
    print("Loading cross-encoder/ms-marco-MiniLM-L-6-v2 …", flush=True)
    rs._reranker_model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2", max_length=512)
    print("Pipeline ready — serving on :8005.", flush=True)

async def _run_hybrid_timed(query: str, top_k: int):
    """BM25 then dense (timed separately) -> RRF fusion (timed separately)."""
    t0 = time.perf_counter()
    bm25_raw = await asyncio.to_thread(rs._retrieve_bm25, query, top_k)
    t1 = time.perf_counter()
    dense_raw = await asyncio.to_thread(rs._retrieve_dense, query, top_k)
    t2 = time.perf_counter()
    fused = rrf_mod.reciprocal_rank_fusion(
        [pid for pid, _ in bm25_raw], [pid for pid, _ in dense_raw], k=60,
    )
    t3 = time.perf_counter()
    timings = {
        "bm25_retrieval_ms":  round((t1 - t0) * 1000, 2),
        "dense_retrieval_ms": round((t2 - t1) * 1000, 2),
        "rrf_fusion_ms":      round((t3 - t2) * 1000, 2),
    }
    return bm25_raw, dense_raw, fused, timings

def _serialize_hybrid(fused, bm25_score_of, dense_score_of):
    return [
        rs._serialize(pid, bm25_score=bm25_score_of.get(pid), embedding_score=dense_score_of.get(pid),
                       rrf_score=rrf_score, hybrid_rank=rank + 1)
        for rank, (pid, rrf_score) in enumerate(fused)
    ]

def _serialize_reranked(reranked):
    return [
        rs._serialize(h["id"], bm25_score=h.get("bm25_score"), embedding_score=h.get("embedding_score"),
                       rrf_score=h.get("rrf_score"), hybrid_rank=h.get("hybrid_rank"),
                       reranker_score=h.get("reranker_score"), reranked_rank=h.get("reranked_rank"),
                       rank_change=h.get("rank_change"))
        for h in reranked
    ]

@app.get("/search")
async def search(
    q:     str = Query(..., min_length=1, description="Search query"),
    page:  int = Query(1,  ge=1,         description="Page number (1-indexed)"),
    limit: int = Query(20, ge=1, le=100, description="Results per page"),
):
    """Automatic routing: tail -> hybrid+rerank, head/torso -> hybrid only."""
    t_total = time.perf_counter()
    t0 = time.perf_counter()
    tier = classify_query(q)
    classification_ms = round((time.perf_counter() - t0) * 1000, 3)
    top_k = 50 if tier == "tail" else 100
    bm25_raw, dense_raw, fused, timings = await _run_hybrid_timed(q, top_k)
    bm25_score_of  = {pid: s for pid, s in bm25_raw}
    dense_score_of = {pid: s for pid, s in dense_raw}
    reranker_ms = 0.0
    if tier == "tail":
        route_taken = "full_pipeline"
        candidates = [
            {"id": pid, "rrf_score": rrf_score,
             "bm25_score": bm25_score_of.get(pid), "embedding_score": dense_score_of.get(pid)}
            for pid, rrf_score in fused
        ]
        t_r0 = time.perf_counter()
        reranked = await asyncio.to_thread(rs._rerank_candidates, q, candidates)
        reranker_ms = round((time.perf_counter() - t_r0) * 1000, 2)
        all_results = _serialize_reranked(reranked)
    else:
        route_taken = "hybrid_only"
        all_results = _serialize_hybrid(fused, bm25_score_of, dense_score_of)
    total_ms = round((time.perf_counter() - t_total) * 1000, 2)
    latency_ms = {
        "classification_ms":  classification_ms,
        "bm25_retrieval_ms":  timings["bm25_retrieval_ms"],
        "dense_retrieval_ms": timings["dense_retrieval_ms"],
        "rrf_fusion_ms":      timings["rrf_fusion_ms"],
        "reranker_ms":        reranker_ms,
        "total_ms":           total_ms,
        "route_taken":        route_taken,
    }
    _routing_stats[route_taken] += 1
    _routing_stats[f"{route_taken}_latencies_ms"].append(total_ms)
    total = len(all_results)
    start = (page - 1) * limit
    return {
        "query": q, "query_tier": tier, "route_taken": route_taken, "dataset": "en_v2",
        "total": total, "page": page, "limit": limit,
        "results": all_results[start : start + limit], "latency_ms": latency_ms,
    }

@app.get("/classify")
def classify(q: str = Query(..., min_length=1, description="Search query")):
    """Expose the tier classifier for debugging/inspection."""
    tier, signals = _classify_with_signals(q)
    return {"query": q, "tier": tier, "signals": signals}

@app.get("/health")
def health():
    return {
        "status":        "ok",
        "product_count": len(rs._products),
        "bm25_index":    "loaded" if rs._bm25_indexes        else "not_loaded",
        "dense_index":   "loaded" if rs._faiss_index    is not None else "not_loaded",
        "reranker":      "loaded" if rs._reranker_model is not None else "not_loaded",
        "dataset":       "en_v2",
        "routing":       "automatic",
    }

@app.get("/routing_stats")
def routing_stats():
    fp = _routing_stats["full_pipeline_latencies_ms"]
    ho = _routing_stats["hybrid_only_latencies_ms"]
    return {
        "total_queries": _routing_stats["full_pipeline"] + _routing_stats["hybrid_only"],
        "full_pipeline": _routing_stats["full_pipeline"],
        "hybrid_only":   _routing_stats["hybrid_only"],
        "avg_latency_full_pipeline_ms": round(sum(fp) / len(fp), 2) if fp else None,
        "avg_latency_hybrid_only_ms":   round(sum(ho) / len(ho), 2) if ho else None,
    }

@app.get("/compare")
async def compare(
    q:     str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(10, ge=1, le=50,  description="Results per retriever"),
):
    """Run bm25 / dense / hybrid / reranked explicitly, side by side."""
    t0 = time.perf_counter()
    bm25_raw, dense_raw = await asyncio.gather(
        asyncio.to_thread(rs._retrieve_bm25, q, 100),
        asyncio.to_thread(rs._retrieve_dense, q, 100),
    )
    bm25_score_of  = {pid: s for pid, s in bm25_raw}
    dense_score_of = {pid: s for pid, s in dense_raw}
    fused_100 = rrf_mod.reciprocal_rank_fusion(
        [pid for pid, _ in bm25_raw], [pid for pid, _ in dense_raw], k=60,
    )
    candidates = [
        {"id": pid, "rrf_score": rrf_score,
         "bm25_score": bm25_score_of.get(pid), "embedding_score": dense_score_of.get(pid)}
        for pid, rrf_score in fused_100[:50]
    ]
    reranked = await asyncio.to_thread(rs._rerank_candidates, q, candidates)
    return {
        "query": q,
        "bm25_results":    [rs._serialize(pid, bm25_score=bm25_score_of[pid]) for pid, _ in bm25_raw[:limit]],
        "dense_results":   [rs._serialize(pid, embedding_score=dense_score_of[pid]) for pid, _ in dense_raw[:limit]],
        "hybrid_results":  _serialize_hybrid(fused_100[:limit], bm25_score_of, dense_score_of),
        "reranked_results": _serialize_reranked(reranked[:limit]),
        "took_ms": round((time.perf_counter() - t0) * 1000, 2),
    }
