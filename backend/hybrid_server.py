"""
Coupang Search — Hybrid BM25 + Bi-encoder + RRF backend (Day 3)
Corpus: Mandarin Chinese product dataset (data/products_zh.json)
Model:  paraphrase-multilingual-MiniLM-L12-v2

Run: uvicorn backend.hybrid_server:app --port 8003

Three retrieval modes via ?mode=:
  bm25   — field-weighted BM25 with jieba Chinese tokenisation
  dense  — bi-encoder FAISS cosine similarity
  hybrid — BM25 and dense run in parallel (asyncio), fused with RRF (k=60)

BM25 uses jieba.cut_for_search() for both index build and query time.
This emits both sub-words and compound terms ("无线耳机" → "无线","耳机","无线耳机"),
ensuring queries on individual terms still match compound-word products.
"""

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Optional

import faiss
import jieba
import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from . import rrf as rrf_mod

# Suppress jieba's verbose startup messages
jieba.setLogLevel(logging.WARNING)

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="Coupang Search API — Hybrid (Day 3)", version="3.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

_BACKEND_DIR = Path(__file__).parent
_DATA_DIR    = _BACKEND_DIR.parent / "data"
_INDEX_PATH  = _BACKEND_DIR / "faiss_chinese.index"

# ---------------------------------------------------------------------------
# Global state — populated at startup
# ---------------------------------------------------------------------------

_products:   list[dict]      = []
_by_id:      dict[str, dict] = {}
_categories: list[str]       = []

_model:       Optional[SentenceTransformer] = None
_faiss_index = None                           # faiss.IndexFlatIP

# Per-field BM25 indexes; field-weighted score = Σ weight_i × bm25_i(q)
_FIELD_WEIGHTS = {
    "name":        3.0,
    "tags":        2.0,
    "description": 1.5,
    "subcategory": 1.5,
    "brand":       1.0,
}
_bm25_indexes: dict[str, BM25Okapi] = {}

# ---------------------------------------------------------------------------
# Tokeniser
# ---------------------------------------------------------------------------

def tokenise_zh(text: str) -> list[str]:
    """
    Segment Mandarin text for BM25 using jieba.cut_for_search().

    cut_for_search emits both compound words and their sub-words:
      "无线耳机" → ["无线", "耳机", "无线耳机"]
      "笔记本电脑" → ["笔记", "电脑", "笔记本", "笔记本电脑"]
    This ensures queries on sub-terms ("无线") and full phrases ("无线耳机")
    both match indexed products.

    ASCII tokens (brand names like OPPO, vivo, TCL) are lower-cased and
    kept if len > 1. Single-character tokens (particles, punctuation) are
    dropped. Duplicates are removed while preserving order.

    Applied identically at index build time and query time.
    """
    if not text:
        return []
    seen: set[str] = set()
    tokens: list[str] = []
    for tok in jieba.cut_for_search(text):
        tok = tok.strip()
        if not tok or tok in seen:
            continue
        if tok.isascii():
            if len(tok) > 1:
                t = tok.lower()
                if t not in seen:
                    tokens.append(t)
                    seen.add(t)
        else:
            if len(tok) > 1:          # drop single Chinese chars (的, 了, 在…)
                tokens.append(tok)
                seen.add(tok)
    return tokens


def _field_text(product: dict, field: str) -> str:
    val = product.get(field, "")
    if isinstance(val, list):
        return " ".join(str(v) for v in val)
    return str(val) if val else ""


def _product_text_dense(p: dict) -> str:
    """Concatenated text for dense embedding — richer than any single field."""
    tags = " ".join(p.get("tags", []))
    return f"{p['name']} {p['subcategory']} {p['brand']} {p['description']} {tags}"


# ---------------------------------------------------------------------------
# Startup — load data, model, FAISS index, BM25 indexes
# ---------------------------------------------------------------------------

@app.on_event("startup")
def _startup() -> None:
    global _products, _by_id, _categories, _model, _faiss_index, _bm25_indexes

    # ── 1. Products ──────────────────────────────────────────────────────────
    products_path = _DATA_DIR / "products_zh.json"
    print(f"Loading {products_path} …", flush=True)
    with open(products_path, encoding="utf-8") as f:
        _products = json.load(f)
    _by_id      = {p["id"]: p for p in _products}
    _categories = sorted({p["category"] for p in _products})
    print(f"Loaded {len(_products):,} Mandarin products.", flush=True)

    # ── 2. Sentence-transformer model ────────────────────────────────────────
    print("Loading paraphrase-multilingual-MiniLM-L12-v2 …", flush=True)
    t0 = time.time()
    _model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    print(f"Model ready in {round((time.time() - t0) * 1000):,} ms.", flush=True)

    # ── 3. FAISS index (load saved, or build on first run) ───────────────────
    if _INDEX_PATH.exists():
        print(f"Loading FAISS index from {_INDEX_PATH} …", flush=True)
        _faiss_index = faiss.read_index(str(_INDEX_PATH))
        print(f"FAISS index loaded — {_faiss_index.ntotal:,} vectors.", flush=True)
    else:
        print("Building FAISS index (first run — encoding 5 K products) …", flush=True)
        t0 = time.time()
        texts = [_product_text_dense(p) for p in _products]
        embeddings: np.ndarray = _model.encode(
            texts,
            batch_size=64,
            show_progress_bar=True,
            normalize_embeddings=True,   # unit-norm → inner product = cosine sim
        ).astype(np.float32)
        dim = embeddings.shape[1]
        _faiss_index = faiss.IndexFlatIP(dim)
        _faiss_index.add(embeddings)
        faiss.write_index(_faiss_index, str(_INDEX_PATH))
        print(
            f"FAISS index built and saved in {round((time.time() - t0) * 1000):,} ms "
            f"({dim}-dim, {_faiss_index.ntotal:,} vectors).",
            flush=True,
        )

    # ── 4. BM25 indexes with jieba tokenisation ──────────────────────────────
    print("Building BM25 indexes (jieba tokenisation) …", flush=True)
    t0 = time.time()
    for field in _FIELD_WEIGHTS:
        corpus = [tokenise_zh(_field_text(p, field)) for p in _products]
        _bm25_indexes[field] = BM25Okapi(corpus)
    print(f"BM25 indexes ready in {round((time.time() - t0) * 1000):,} ms.", flush=True)


# ---------------------------------------------------------------------------
# Retrieval functions (sync — invoked via asyncio.to_thread)
# ---------------------------------------------------------------------------

def _retrieve_bm25(query: str, top_k: int = 100) -> list[tuple[str, float]]:
    """Field-weighted BM25 over jieba-tokenised Mandarin corpus."""
    tokens = tokenise_zh(query)
    if not tokens:
        return []
    combined = np.zeros(len(_products))
    for field, weight in _FIELD_WEIGHTS.items():
        combined += weight * np.array(_bm25_indexes[field].get_scores(tokens))
    top_idx = np.argsort(combined)[::-1][:top_k]
    return [(_products[int(i)]["id"], float(combined[i])) for i in top_idx]


def _retrieve_dense(query: str, top_k: int = 100) -> list[tuple[str, float]]:
    """Bi-encoder cosine similarity search via FAISS IndexFlatIP."""
    query_emb = _model.encode([query], normalize_embeddings=True).astype(np.float32)
    scores, indices = _faiss_index.search(query_emb, top_k)
    results: list[tuple[str, float]] = []
    for score, idx in zip(scores[0], indices[0]):
        if idx >= 0:
            results.append((_products[int(idx)]["id"], float(score)))
    return results


# ---------------------------------------------------------------------------
# Result serialiser
# ---------------------------------------------------------------------------

def _serialize(
    pid:              str,
    bm25_score:       Optional[float],
    embedding_score:  Optional[float],
    rrf_score:        Optional[float],
    bm25_rank:        Optional[int],
    dense_rank:       Optional[int],
    source:           str = "unknown",
) -> dict:
    p = _by_id[pid]
    return {
        "id":              p["id"],
        "name":            p["name"],
        "brand":           p["brand"],
        "category":        p["category"],
        "subcategory":     p["subcategory"],
        "price":           p["price"],
        "rating":          p["rating"],
        "review_count":    p["review_count"],
        "in_stock":        p["in_stock"],
        "tags":            p["tags"],
        "bm25_score":      round(bm25_score,      6) if bm25_score      is not None else None,
        "embedding_score": round(embedding_score, 6) if embedding_score is not None else None,
        "rrf_score":       round(rrf_score,       6) if rrf_score       is not None else None,
        "bm25_rank":       bm25_rank,
        "dense_rank":      dense_rank,
        "source":          source,
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/search")
async def search(
    q:     str = Query(..., min_length=1, description="Search query (Mandarin or pinyin)"),
    mode:  str = Query("hybrid", description="bm25 | dense | hybrid"),
    page:  int = Query(1,  ge=1,          description="Page number (1-indexed)"),
    limit: int = Query(20, ge=1, le=100,  description="Results per page"),
):
    """
    Three retrieval modes over the Mandarin Chinese product corpus.

    hybrid: BM25 and bi-encoder run concurrently via asyncio.gather, top-100
            from each are fused with RRF (k=60), results sorted by rrf_score.
    bm25:   Field-weighted BM25 with jieba tokenisation; returns bm25_score.
    dense:  Bi-encoder FAISS cosine similarity; returns embedding_score.
    """
    TOP_K = 100
    t0 = time.perf_counter()

    if mode == "bm25":
        bm25_raw = await asyncio.to_thread(_retrieve_bm25, q, TOP_K)
        bm25_score_of = {pid: score for pid, score in bm25_raw}
        all_results = [
            _serialize(pid, bm25_score_of[pid], None, None, rank + 1, None, "bm25_only")
            for rank, (pid, _) in enumerate(bm25_raw)
        ]

    elif mode == "dense":
        dense_raw = await asyncio.to_thread(_retrieve_dense, q, TOP_K)
        dense_score_of = {pid: score for pid, score in dense_raw}
        all_results = [
            _serialize(pid, None, dense_score_of[pid], None, None, rank + 1, "dense_only")
            for rank, (pid, _) in enumerate(dense_raw)
        ]

    else:  # hybrid — both arms run in parallel
        bm25_task  = asyncio.to_thread(_retrieve_bm25,  q, TOP_K)
        dense_task = asyncio.to_thread(_retrieve_dense, q, TOP_K)
        bm25_raw, dense_raw = await asyncio.gather(bm25_task, dense_task)

        bm25_score_of  = {pid: score for pid, score in bm25_raw}
        dense_score_of = {pid: score for pid, score in dense_raw}
        bm25_rank_of   = {pid: rank + 1 for rank, (pid, _) in enumerate(bm25_raw)}
        dense_rank_of  = {pid: rank + 1 for rank, (pid, _) in enumerate(dense_raw)}

        bm25_set  = set(bm25_score_of)
        dense_set = set(dense_score_of)

        fused = rrf_mod.reciprocal_rank_fusion(
            [pid for pid, _ in bm25_raw],
            [pid for pid, _ in dense_raw],
            k=60,
        )
        all_results = [
            _serialize(
                pid,
                bm25_score_of.get(pid),
                dense_score_of.get(pid),
                rrf_score,
                bm25_rank_of.get(pid),
                dense_rank_of.get(pid),
                source=(
                    "both"       if pid in bm25_set and pid in dense_set else
                    "bm25_only"  if pid in bm25_set else
                    "dense_only"
                ),
            )
            for pid, rrf_score in fused
        ]

    took_ms = round((time.perf_counter() - t0) * 1000, 2)
    total   = len(all_results)
    start   = (page - 1) * limit
    return {
        "query":   q,
        "mode":    mode,
        "dataset": "zh",
        "total":   total,
        "page":    page,
        "limit":   limit,
        "results": all_results[start : start + limit],
        "took_ms": took_ms,
    }


@app.get("/health")
def health():
    return {
        "status":        "ok",
        "product_count": len(_products),
        "dense_index":   "loaded" if _faiss_index is not None else "not_loaded",
        "bm25_index":    "loaded" if _bm25_indexes else "not_loaded",
        "model":         "paraphrase-multilingual-MiniLM-L12-v2",
        "tokenizer":     "jieba",
    }


@app.get("/compare")
async def compare(
    q:     str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(10, ge=1, le=50,   description="Results per retriever"),
):
    """Run the same query through all three modes and return results side by side."""
    TOP_K = 100
    t0 = time.perf_counter()

    bm25_task  = asyncio.to_thread(_retrieve_bm25,  q, TOP_K)
    dense_task = asyncio.to_thread(_retrieve_dense, q, TOP_K)
    bm25_raw, dense_raw = await asyncio.gather(bm25_task, dense_task)

    bm25_score_of  = {pid: score for pid, score in bm25_raw}
    dense_score_of = {pid: score for pid, score in dense_raw}
    bm25_rank_of   = {pid: rank + 1 for rank, (pid, _) in enumerate(bm25_raw)}
    dense_rank_of  = {pid: rank + 1 for rank, (pid, _) in enumerate(dense_raw)}
    bm25_set       = set(bm25_score_of)
    dense_set      = set(dense_score_of)

    fused = rrf_mod.reciprocal_rank_fusion(
        [pid for pid, _ in bm25_raw],
        [pid for pid, _ in dense_raw],
        k=60,
    )

    bm25_results = [
        _serialize(pid, bm25_score_of[pid], None, None, rank + 1, None, "bm25_only")
        for rank, (pid, _) in enumerate(bm25_raw[:limit])
    ]
    dense_results = [
        _serialize(pid, None, dense_score_of[pid], None, None, rank + 1, "dense_only")
        for rank, (pid, _) in enumerate(dense_raw[:limit])
    ]
    hybrid_results = [
        _serialize(
            pid,
            bm25_score_of.get(pid),
            dense_score_of.get(pid),
            rrf_score,
            bm25_rank_of.get(pid),
            dense_rank_of.get(pid),
            source=(
                "both"       if pid in bm25_set and pid in dense_set else
                "bm25_only"  if pid in bm25_set else
                "dense_only"
            ),
        )
        for pid, rrf_score in fused[:limit]
    ]

    return {
        "query":          q,
        "bm25_results":   bm25_results,
        "dense_results":  dense_results,
        "hybrid_results": hybrid_results,
        "took_ms":        round((time.perf_counter() - t0) * 1000, 2),
    }


@app.get("/stats")
def get_stats():
    stats_path = _DATA_DIR / "products_zh_summary.json"
    if stats_path.exists():
        with open(stats_path, encoding="utf-8") as f:
            return json.load(f)
    return {"product_count": len(_products)}


@app.get("/categories")
def get_categories():
    return _categories


@app.get("/product/{product_id}")
def get_product(product_id: str):
    p = _by_id.get(product_id)
    if p is None:
        raise HTTPException(status_code=404, detail=f"Product '{product_id}' not found")
    return p
