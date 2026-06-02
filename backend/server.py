"""
Coupang Search — BM25 backend
Run: uvicorn backend.server:app --reload --port 8000
"""

import json
import re
import time
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from rank_bm25 import BM25Okapi

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(title="Coupang Search API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Global state — populated at startup
# ---------------------------------------------------------------------------

_products: list[dict] = []
_by_id: dict[str, dict] = {}
_stats: dict = {}

# Field weights drive the final score: score = Σ weight_i * bm25_i(q)
_FIELD_WEIGHTS = {
    "name":        3.0,
    "tags":        2.0,
    "description": 1.5,
    "subcategory": 1.5,
    "brand":       1.0,
}

_indexes: dict[str, BM25Okapi] = {}   # field → BM25Okapi
_categories: list[str] = []

# ---------------------------------------------------------------------------
# Tokeniser — shared by index build and query time
# ---------------------------------------------------------------------------

_STOP = frozenset(
    "a an the and or but in on at to for of with is are was were be been "
    "by as from that this it its we you he she they all also".split()
)


def tokenise(text: str) -> list[str]:
    """Lowercase, split on non-alphanumeric, drop stop-words and very short tokens."""
    if not text:
        return []
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if len(t) > 1 and t not in _STOP]


def _field_text(product: dict, field: str) -> str:
    val = product.get(field, "")
    if isinstance(val, list):
        return " ".join(str(v) for v in val)
    return str(val) if val else ""


# ---------------------------------------------------------------------------
# Startup — load data and build indexes
# ---------------------------------------------------------------------------

@app.on_event("startup")
def _startup() -> None:
    global _products, _by_id, _stats, _indexes, _categories

    root = Path(__file__).parent.parent
    products_path = root / "data" / "products.json"
    summary_path  = root / "data" / "products_summary.json"

    print(f"Loading {products_path} …", flush=True)
    with open(products_path, encoding="utf-8") as f:
        _products = json.load(f)

    with open(summary_path, encoding="utf-8") as f:
        _stats = json.load(f)

    _by_id = {p["id"]: p for p in _products}
    _categories = sorted({p["category"] for p in _products})

    print(f"Building BM25 indexes over {len(_products):,} products …", flush=True)
    t0 = time.time()

    for field in _FIELD_WEIGHTS:
        corpus = [tokenise(_field_text(p, field)) for p in _products]
        _indexes[field] = BM25Okapi(corpus)

    elapsed = round((time.time() - t0) * 1000)
    print(f"Indexes ready in {elapsed} ms.", flush=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _combined_scores(query_tokens: list[str]) -> list[float]:
    """Return a per-product array of weighted BM25 scores."""
    combined = [0.0] * len(_products)
    for field, weight in _FIELD_WEIGHTS.items():
        field_scores = _indexes[field].get_scores(query_tokens)
        for i, s in enumerate(field_scores):
            combined[i] += weight * s
    return combined


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/search")
def search(
    q: str = Query(..., min_length=1, description="Search query"),
    category:   Optional[str]   = Query(None, description="Filter by category (case-insensitive)"),
    min_price:  Optional[float] = Query(None, ge=0),
    max_price:  Optional[float] = Query(None, ge=0),
    min_rating: Optional[float] = Query(None, ge=1.0, le=5.0),
    limit:      int             = Query(20, ge=1, le=200),
):
    t0 = time.perf_counter()

    query_tokens = tokenise(q)
    if not query_tokens:
        return {"query": q, "total": 0, "results": [], "took_ms": 0.0}

    scores = _combined_scores(query_tokens)

    # Normalise category filter once
    cat_filter = category.strip().lower() if category else None

    # Collect filtered (score, product) pairs
    hits: list[tuple[float, dict]] = []
    for i, product in enumerate(_products):
        if cat_filter and product["category"].lower() != cat_filter:
            continue
        if min_price is not None and product["price"] < min_price:
            continue
        if max_price is not None and product["price"] > max_price:
            continue
        if min_rating is not None and product["rating"] < min_rating:
            continue
        hits.append((scores[i], product))

    # Sort by score descending, stable secondary sort by rating for ties
    hits.sort(key=lambda x: (x[0], x[1]["rating"]), reverse=True)

    total = len(hits)
    page  = hits[:limit]

    took_ms = round((time.perf_counter() - t0) * 1000, 2)

    return {
        "query":   q,
        "total":   total,
        "results": [
            {
                "id":          p["id"],
                "name":        p["name"],
                "brand":       p["brand"],
                "category":    p["category"],
                "subcategory": p["subcategory"],
                "price":       p["price"],
                "rating":      p["rating"],
                "review_count": p["review_count"],
                "in_stock":    p["in_stock"],
                "tags":        p["tags"],
                "score":       round(score, 6),
                "rank":        rank + 1,
            }
            for rank, (score, p) in enumerate(page)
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
    return {"status": "ok", "product_count": len(_products)}
