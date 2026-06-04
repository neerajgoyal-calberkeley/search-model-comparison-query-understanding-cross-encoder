"""
Coupang Search — Bi-encoder dense retrieval backend, English dataset (Day 2)
Model: paraphrase-multilingual-MiniLM-L12-v2 (Korean / English / Chinese)
Run: uvicorn backend.server_biencoder_english:app --reload --port 8002
"""

import json
import re
import time
from pathlib import Path
from typing import Optional

import faiss
import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(title="Coupang Search API — Bi-encoder (English)", version="2.0.0")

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
_INDEX_PATH  = _BACKEND_DIR / "faiss_english.index"

# ---------------------------------------------------------------------------
# Global state — populated at startup
# ---------------------------------------------------------------------------

_products: list[dict]  = []
_by_id:    dict        = {}
_stats:    dict        = {}
_categories: list[str] = []

_model:      SentenceTransformer = None   # type: ignore[assignment]
_faiss_index = None                        # faiss.IndexFlatIP

_bm25: BM25Okapi = None                   # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------

def _product_text(p: dict) -> str:
    """Concatenate indexable fields into a single string for embedding."""
    tags = " ".join(p.get("tags", []))
    return f"{p['name']} {p['subcategory']} {p['description']} {tags}"


def _tokenise(text: str) -> list[str]:
    """
    Whitespace-friendly tokeniser for English + Latin text.
    Matches Hangul syllable blocks and ASCII alphanumerics; drops 1-char tokens.
    """
    if not text:
        return []
    tokens = re.findall(r"[가-힣]+|[a-z0-9]+", text.lower())
    return [t for t in tokens if len(t) > 1]


# ---------------------------------------------------------------------------
# Startup — load products, model, FAISS index, BM25
# ---------------------------------------------------------------------------

@app.on_event("startup")
def _startup() -> None:
    global _products, _by_id, _stats, _categories
    global _model, _faiss_index, _bm25

    # ── 1. Products ──────────────────────────────────────────────────────────
    products_path = _DATA_DIR / "products.json"
    summary_path  = _DATA_DIR / "products_summary.json"

    print(f"Loading {products_path} …", flush=True)
    with open(products_path, encoding="utf-8") as f:
        _products = json.load(f)
    with open(summary_path, encoding="utf-8") as f:
        _stats = json.load(f)

    _by_id      = {p["id"]: p for p in _products}
    _categories = sorted({p["category"] for p in _products})
    print(f"Loaded {len(_products):,} products.", flush=True)

    # ── 2. Sentence-transformer model ────────────────────────────────────────
    print("Loading sentence-transformer model …", flush=True)
    t0 = time.time()
    _model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    print(f"Model ready in {round((time.time() - t0) * 1000):,} ms.", flush=True)

    # ── 3. FAISS index ───────────────────────────────────────────────────────
    if _INDEX_PATH.exists():
        print(f"Loading FAISS index from {_INDEX_PATH} …", flush=True)
        _faiss_index = faiss.read_index(str(_INDEX_PATH))
        print(f"FAISS index loaded — {_faiss_index.ntotal:,} vectors.", flush=True)
    else:
        print("Building FAISS index (first run — encodes 5 K products) …", flush=True)
        t0 = time.time()

        texts = [_product_text(p) for p in _products]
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

        elapsed = round((time.time() - t0) * 1000)
        print(
            f"FAISS index built and saved in {elapsed:,} ms "
            f"({dim}-dim, {_faiss_index.ntotal:,} vectors).",
            flush=True,
        )

    # ── 4. BM25 index (powers /compare) ─────────────────────────────────────
    print("Building BM25 index for /compare …", flush=True)
    t0 = time.time()
    corpus = [_tokenise(_product_text(p)) for p in _products]
    _bm25 = BM25Okapi(corpus)
    print(f"BM25 index ready in {round((time.time() - t0) * 1000):,} ms.", flush=True)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _serialize(rank: int, score: float, p: dict) -> dict:
    return {
        "id":           p["id"],
        "name":         p["name"],
        "brand":        p["brand"],
        "category":     p["category"],
        "subcategory":  p["subcategory"],
        "price":        p["price"],
        "rating":       p["rating"],
        "review_count": p["review_count"],
        "in_stock":     p["in_stock"],
        "tags":         p["tags"],
        "score":        round(float(score), 6),
        "rank":         rank + 1,
    }


def _dense_search(
    q: str,
    category:   Optional[str]   = None,
    min_price:  Optional[float] = None,
    max_price:  Optional[float] = None,
    min_rating: Optional[float] = None,
    limit: int = 20,
) -> list[tuple[float, dict]]:
    """Encode query, search FAISS, apply post-filters, return (score, product) pairs."""
    query_emb = _model.encode([q], normalize_embeddings=True).astype(np.float32)

    # Retrieve enough candidates to absorb filter losses.
    k = min(len(_products), max(limit * 30, 300))
    scores, indices = _faiss_index.search(query_emb, k)

    cat_filter = category.strip().lower() if category else None
    hits: list[tuple[float, dict]] = []

    for score, idx in zip(scores[0], indices[0]):
        if idx < 0:
            continue
        p = _products[idx]
        if cat_filter and p["category"].lower() != cat_filter:
            continue
        if min_price  is not None and p["price"]  < min_price:
            continue
        if max_price  is not None and p["price"]  > max_price:
            continue
        if min_rating is not None and p["rating"] < min_rating:
            continue
        hits.append((float(score), p))
        if len(hits) == limit:
            break

    return hits


def _bm25_search(q: str, limit: int = 10) -> list[dict]:
    """BM25 search over the English product corpus."""
    tokens = _tokenise(q)
    if not tokens:
        return []
    raw_scores = _bm25.get_scores(tokens)
    top_idx = np.argsort(raw_scores)[::-1][:limit]
    return [
        _serialize(rank, float(raw_scores[idx]), _products[idx])
        for rank, idx in enumerate(top_idx)
    ]


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/search")
def search(
    q:          str            = Query(..., min_length=1, description="Search query"),
    category:   Optional[str]  = Query(None,  description="Filter by category"),
    min_price:  Optional[float]= Query(None,  ge=0,        description="Min price USD"),
    max_price:  Optional[float]= Query(None,  ge=0,        description="Max price USD"),
    min_rating: Optional[float]= Query(None,  ge=1.0, le=5.0),
    limit:      int            = Query(20,    ge=1,   le=200),
):
    t0 = time.perf_counter()
    hits = _dense_search(q, category, min_price, max_price, min_rating, limit)
    took_ms = round((time.perf_counter() - t0) * 1000, 2)

    return {
        "query":   q,
        "total":   len(hits),
        "results": [_serialize(rank, score, p) for rank, (score, p) in enumerate(hits)],
        "took_ms": took_ms,
    }


@app.get("/compare")
def compare(
    q:     str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(10, ge=1, le=50,  description="Results per system"),
):
    """
    Run the same query through both BM25 and the bi-encoder and return
    results side by side.  Powers the Inspector UI comparison panel.
    """
    t0 = time.perf_counter()

    dense_hits = _dense_search(q, limit=limit)
    bm25_hits  = _bm25_search(q,  limit=limit)

    took_ms = round((time.perf_counter() - t0) * 1000, 2)

    return {
        "query":             q,
        "bm25_results":      bm25_hits,
        "biencoder_results": [
            _serialize(rank, score, p)
            for rank, (score, p) in enumerate(dense_hits)
        ],
        "took_ms": took_ms,
    }


@app.get("/product/{product_id}")
def get_product(product_id: str):
    product = _by_id.get(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail=f"Product '{product_id}' not found")
    return product


@app.get("/stats")
def get_stats():
    return _stats


@app.get("/categories")
def get_categories():
    return _categories


@app.get("/health")
def health():
    return {
        "status":        "ok",
        "product_count": len(_products),
        "index_vectors": _faiss_index.ntotal if _faiss_index is not None else 0,
        "model":         "paraphrase-multilingual-MiniLM-L12-v2",
    }
