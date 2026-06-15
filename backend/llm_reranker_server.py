"""
Coupang Search — LLM Reasoning Reranker Backend (Day 6)
Corpus:  English product dataset v2 (data/products_v2.json) — reused from Day 4
Models:  all-MiniLM-L6-v2 (dense arm, loaded via the prebuilt faiss_en_v2.index)
         claude-haiku-4-5-20251001 (chain-of-thought reasoning reranker)

Run: uvicorn backend.llm_reranker_server:app --port 8006

Pipeline:
  Stage 1 — hybrid retrieval: BM25 top-50 ∥ dense top-50 → RRF (k=60) → top 20
            fused candidates, of which the top 10 are sent on to the LLM
            (~50 ms, same pattern as backend/reranker_server.py).
  Stage 2 — ONE batched chain-of-thought call to claude-haiku-4-5-20251001:
            (1) decompose the query into explicit criteria, (2) check each of
            the 10 candidates (condensed: id, name, brand, price, tags, and a
            100-character description snippet) against those criteria using
            both the catalog text AND the model's world knowledge about
            brands/product lines, (3) emit a 1-3 sentence reasoning + a 0-3
            relevance score per candidate (same rubric as
            evals/grade_fourway.py). ~3-5 s.
  Stage 3 — rerank the 10 candidates by llm_score descending (stable sort, so
            candidates the LLM couldn't score keep their hybrid order).

rank_change semantics (same as reranker_server.py):
  positive → LLM reranker PROMOTED this result vs hybrid order
  negative → LLM reranker DEMOTED  this result
  zero     → no change

Reuse from Day 4 — NOT rebuilt here:
  - data/products_v2.json   (same 5,000-product English corpus)
  - backend/faiss_en_v2.index (same all-MiniLM-L6-v2 embeddings, loaded as-is)
"""

import asyncio
import json
import os
import re
import time
from pathlib import Path
from typing import Optional

import faiss
import numpy as np
from anthropic import Anthropic
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from . import rrf as rrf_mod

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="Coupang Search API — LLM Reasoning Reranker (Day 6)", version="6.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Paths / config
# ---------------------------------------------------------------------------

_BACKEND_DIR = Path(__file__).parent
_DATA_DIR    = _BACKEND_DIR.parent / "data"
_INDEX_PATH  = _BACKEND_DIR / "faiss_en_v2.index"  # built by Day 4's reranker_server.py

CLAUDE_MODEL    = "claude-haiku-4-5-20251001"
MAX_RETRIES     = 3
RETRY_WAIT      = 1  # seconds

# ---------------------------------------------------------------------------
# Global state — populated at startup
# ---------------------------------------------------------------------------

_products:   list[dict]      = []
_by_id:      dict[str, dict] = {}
_categories: list[str]       = []

_dense_model: Optional[SentenceTransformer] = None
_faiss_index = None  # faiss.IndexFlatIP, loaded from disk

# Field-weighted BM25 — same weights as reranker_server.py
_FIELD_WEIGHTS = {
    "name":        3.0,
    "subcategory": 2.0,
    "tags":        2.0,
    "description": 1.0,
}
_bm25_indexes: dict[str, BM25Okapi] = {}

_anthropic_client: Optional[Anthropic] = None


def _get_client() -> Optional[Anthropic]:
    """Lazily construct the Anthropic client. Returns None if no API key is set."""
    global _anthropic_client
    if _anthropic_client is None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            return None
        _anthropic_client = Anthropic(api_key=api_key)
    return _anthropic_client


# ---------------------------------------------------------------------------
# Tokeniser — English whitespace split (no jieba needed for English corpus)
# ---------------------------------------------------------------------------

def _tokenise_en(text: str) -> list[str]:
    """Lowercase whitespace tokenisation for English BM25."""
    return text.lower().split() if text else []


def _field_text(product: dict, field: str) -> str:
    val = product.get(field, "")
    if isinstance(val, list):
        return " ".join(str(v) for v in val)
    return str(val) if val else ""


# ---------------------------------------------------------------------------
# Startup — load data, dense model, FAISS index (reused), BM25 indexes
# ---------------------------------------------------------------------------

@app.on_event("startup")
def _startup() -> None:
    global _products, _by_id, _categories, _dense_model, _faiss_index, _bm25_indexes

    # ── 1. Products (same corpus as Day 4's :8004) ──────────────────────────
    products_path = _DATA_DIR / "products_v2.json"
    print(f"Loading {products_path} …", flush=True)
    with open(products_path, encoding="utf-8") as f:
        _products = json.load(f)
    _by_id      = {p["id"]: p for p in _products}
    _categories = sorted({p["category"] for p in _products})
    print(f"Loaded {len(_products):,} English v2 products.", flush=True)

    # ── 2. Dense model (English-only) ────────────────────────────────────────
    print("Loading all-MiniLM-L6-v2 (dense arm) …", flush=True)
    t0 = time.time()
    _dense_model = SentenceTransformer("all-MiniLM-L6-v2")
    print(f"Dense model ready in {round((time.time() - t0) * 1000):,} ms.", flush=True)

    # ── 3. FAISS index — load Day 4's prebuilt index directly, do NOT rebuild ─
    if not _INDEX_PATH.exists():
        raise FileNotFoundError(
            f"{_INDEX_PATH} not found. Day 6 reuses Day 4's FAISS index — "
            "start backend/reranker_server.py at least once to build it."
        )
    print(f"Loading FAISS index from {_INDEX_PATH} …", flush=True)
    _faiss_index = faiss.read_index(str(_INDEX_PATH))
    print(f"FAISS index loaded — {_faiss_index.ntotal:,} vectors.", flush=True)

    # ── 4. BM25 indexes (field-weighted, same as reranker_server.py) ─────────
    print("Building BM25 indexes …", flush=True)
    t0 = time.time()
    for field in _FIELD_WEIGHTS:
        corpus = [_tokenise_en(_field_text(p, field)) for p in _products]
        _bm25_indexes[field] = BM25Okapi(corpus)
    print(f"BM25 indexes ready in {round((time.time() - t0) * 1000):,} ms.", flush=True)

    api_key_status = "set" if os.environ.get("ANTHROPIC_API_KEY") else "missing"
    print(f"ANTHROPIC_API_KEY: {api_key_status}.", flush=True)
    print("All indexes and models loaded. Ready to serve on :8006.", flush=True)


# ---------------------------------------------------------------------------
# Synchronous retrieval functions (run in thread pool via asyncio.to_thread)
# ---------------------------------------------------------------------------

def _retrieve_bm25(query: str, top_k: int = 50) -> list[tuple[str, float]]:
    """Field-weighted BM25 over English corpus."""
    tokens = _tokenise_en(query)
    if not tokens:
        return []
    combined = np.zeros(len(_products))
    for field, weight in _FIELD_WEIGHTS.items():
        combined += weight * np.array(_bm25_indexes[field].get_scores(tokens))
    top_idx = np.argsort(combined)[::-1][:top_k]
    return [(_products[int(i)]["id"], float(combined[i])) for i in top_idx]


def _retrieve_dense(query: str, top_k: int = 50) -> list[tuple[str, float]]:
    """all-MiniLM-L6-v2 cosine similarity search via the reused FAISS index."""
    q_emb = _dense_model.encode([query], normalize_embeddings=True).astype(np.float32)
    scores, indices = _faiss_index.search(q_emb, top_k)
    results: list[tuple[str, float]] = []
    for score, idx in zip(scores[0], indices[0]):
        if idx >= 0:
            results.append((_products[int(idx)]["id"], float(score)))
    return results


async def _run_hybrid(
    query: str,
    top_k: int = 50,
) -> tuple[list[tuple[str, float]], list[tuple[str, float]], list[tuple[str, float]]]:
    """
    Run BM25 and dense retrieval concurrently, fuse with RRF.
    Returns (bm25_raw, dense_raw, fused) where fused is [(pid, rrf_score), ...].
    """
    bm25_task  = asyncio.to_thread(_retrieve_bm25,  query, top_k)
    dense_task = asyncio.to_thread(_retrieve_dense, query, top_k)
    bm25_raw, dense_raw = await asyncio.gather(bm25_task, dense_task)

    fused = rrf_mod.reciprocal_rank_fusion(
        [pid for pid, _ in bm25_raw],
        [pid for pid, _ in dense_raw],
        k=60,
    )
    return bm25_raw, dense_raw, fused


# ---------------------------------------------------------------------------
# Chain-of-thought reranking — single batched LLM call
# ---------------------------------------------------------------------------

_RUBRIC_LINES = [
    "- 0 = not relevant to the query",
    "- 1 = partially relevant, matches some criteria",
    "- 2 = relevant, matches most criteria",
    "- 3 = perfectly relevant, matches all criteria",
]

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.MULTILINE)


def _build_cot_prompt(query: str, candidates: list[dict]) -> str:
    lines = [
        "You are a search relevance expert for an ecommerce platform.",
        "",
        f"Query: {query}",
        "",
        "Step 1: Extract the key criteria from this query. List each specific "
        "requirement: product type, attributes (material, battery life, "
        "waterproof, weight, etc.), use case, target audience, brand "
        "requirements.",
        "",
        f"Step 2: For each of the following {len(candidates)} products, check "
        "each criterion against the product's name, tags, and description "
        "(truncated to 100 characters).",
        "IMPORTANT: Use your world knowledge about brands and product lines to "
        "fill gaps. For example:",
        "- If a brand is known for noise cancellation, infer it even if not "
        "stated in the description",
        "- If a brand is known to be cruelty-free, note it even if the "
        "description doesn't say so",
        "- Cite when you are using world knowledge vs. description text",
        "",
        "Products:",
    ]
    for c in candidates:
        p = _by_id[c["id"]]
        description = p.get("description", "")[:100]
        lines.append(
            f"- id: {p['id']}\n"
            f"  name: {p['name']}\n"
            f"  brand: {p['brand']}\n"
            f"  price: {p['price']}\n"
            f"  tags: {', '.join(p.get('tags', []))}\n"
            f"  description: {description}"
        )
    lines += [
        "",
        "Step 3: For each product provide:",
        "- reasoning: 1-3 sentences citing which criteria are met/unmet and "
        "whether world knowledge was used",
        "- score: 0-3 using this rubric:",
        *_RUBRIC_LINES,
        "",
        "Return ONLY a JSON object with no markdown fences:",
        '{"criteria": ["criterion1", "criterion2", ...], '
        '"results": [{"id": "en2_XXXXX", "reasoning": "...", "score": 2}, ...]}',
        "Results must be in the SAME ORDER as the products listed above.",
    ]
    return "\n".join(lines)


def _clamp_score(score) -> int:
    try:
        return max(0, min(3, int(score)))
    except (TypeError, ValueError):
        return 0


def _call_llm_rerank(
    client: Anthropic,
    query: str,
    candidates: list[dict],
    model: str,
) -> Optional[dict]:
    """
    One batched chain-of-thought call covering all candidates.
    Returns {"criteria": [...], "results": [{"id", "reasoning", "score"}, ...]}
    in the same order as `candidates`, or None if all retries fail.
    """
    prompt = _build_cot_prompt(query, candidates)
    expected_ids = {c["id"] for c in candidates}
    raw = ""

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.messages.create(
                model=model,
                max_tokens=min(4096, 300 + len(candidates) * 180),
                temperature=0,
                messages=[{"role": "user", "content": prompt}],
            )
            raw = response.content[0].text.strip()

            if not raw:
                raise ValueError("Empty response from API")

            raw = _JSON_FENCE_RE.sub("", raw).strip()
            parsed = json.loads(raw)

            if not isinstance(parsed, dict) or "results" not in parsed:
                raise ValueError(f"Expected a JSON object with 'results', got: {parsed!r}")

            results = parsed["results"]
            if len(results) != len(candidates):
                raise ValueError(
                    f"Expected {len(candidates)} results, got {len(results)}"
                )
            for r in results:
                if r.get("id") not in expected_ids:
                    raise ValueError(f"Unknown product id in results: {r.get('id')!r}")

            return {
                "criteria": parsed.get("criteria", []),
                "results": results,
            }

        except Exception as exc:
            print(
                f"  [attempt {attempt}/{MAX_RETRIES}] LLM rerank failed for "
                f"'{query}': {exc}. Retrying in {RETRY_WAIT}s…",
                flush=True,
            )
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_WAIT)

    print(
        f"  [WARN] All {MAX_RETRIES} attempts failed for '{query}'. "
        f"Raw response was: {raw!r}.",
        flush=True,
    )
    return None


# ---------------------------------------------------------------------------
# Result serialiser
# ---------------------------------------------------------------------------

def _serialize(
    pid:             str,
    bm25_score:      Optional[float] = None,
    embedding_score: Optional[float] = None,
    rrf_score:       Optional[float] = None,
    hybrid_rank:     Optional[int]   = None,
    llm_score:       Optional[int]   = None,
    llm_reasoning:   Optional[str]   = None,
    reranked_rank:   Optional[int]   = None,
    rank_change:     Optional[int]   = None,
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
        "description":     p["description"],
        "bm25_score":      round(bm25_score,      6) if bm25_score      is not None else None,
        "embedding_score": round(embedding_score, 6) if embedding_score is not None else None,
        "rrf_score":       round(rrf_score,        6) if rrf_score       is not None else None,
        "hybrid_rank":     hybrid_rank,
        "llm_score":       llm_score,
        "llm_reasoning":   llm_reasoning,
        "reranked_rank":   reranked_rank,
        "rank_change":     rank_change,
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/search")
async def search(
    q:     str = Query(..., min_length=1, description="Search query"),
    page:  int = Query(1,  ge=1,         description="Page number (1-indexed)"),
    limit: int = Query(10, ge=1, le=10,  description="Results per page (max 10 — full candidate pool)"),
):
    """
    Hybrid top-20 → top-10 → single chain-of-thought LLM call (claude-haiku-4-5) →
    rerank by llm_score (0-3), with visible per-candidate reasoning.
    """
    t_total = time.perf_counter()

    # Stage 1 — hybrid retrieval (top-50 each arm → RRF → top 20 → top 10 for the LLM)
    t_hybrid_start = time.perf_counter()
    bm25_raw, dense_raw, fused = await _run_hybrid(q, top_k=50)
    hybrid_ms = round((time.perf_counter() - t_hybrid_start) * 1000, 1)

    bm25_score_of  = {pid: score for pid, score in bm25_raw}
    dense_score_of = {pid: score for pid, score in dense_raw}

    candidates = [
        {
            "id":              pid,
            "rrf_score":       rrf_score,
            "bm25_score":      bm25_score_of.get(pid),
            "embedding_score": dense_score_of.get(pid),
            "hybrid_rank":     rank + 1,
        }
        for rank, (pid, rrf_score) in enumerate(fused[:20][:10])
    ]

    # Stage 2 — single batched chain-of-thought LLM call
    client = _get_client()
    llm_ms: Optional[float] = None
    llm_result: Optional[dict] = None

    if client is not None and candidates:
        t_llm_start = time.perf_counter()
        llm_result = await asyncio.to_thread(_call_llm_rerank, client, q, candidates, CLAUDE_MODEL)
        llm_ms = round((time.perf_counter() - t_llm_start) * 1000, 1)

    if llm_result is not None:
        criteria = llm_result["criteria"]
        llm_by_id = {r["id"]: r for r in llm_result["results"]}
        for c in candidates:
            r = llm_by_id.get(c["id"])
            if r is not None:
                c["llm_score"]     = _clamp_score(r.get("score"))
                c["llm_reasoning"] = r.get("reasoning") or ""
            else:
                c["llm_score"]     = None
                c["llm_reasoning"] = "LLM reranking unavailable"
    else:
        criteria = []
        for c in candidates:
            c["llm_score"]     = None
            c["llm_reasoning"] = "LLM reranking unavailable"

    # Stage 3 — rerank by llm_score descending (stable: ties keep hybrid order,
    # so an all-None fallback preserves the original hybrid ranking)
    ranked = sorted(
        candidates,
        key=lambda c: c["llm_score"] if c["llm_score"] is not None else -1,
        reverse=True,
    )
    for j, c in enumerate(ranked):
        c["reranked_rank"] = j + 1
        c["rank_change"]   = c["hybrid_rank"] - c["reranked_rank"]

    total_ms = round((time.perf_counter() - t_total) * 1000, 1)

    all_results = [
        _serialize(
            c["id"],
            bm25_score=c.get("bm25_score"),
            embedding_score=c.get("embedding_score"),
            rrf_score=c.get("rrf_score"),
            hybrid_rank=c.get("hybrid_rank"),
            llm_score=c.get("llm_score"),
            llm_reasoning=c.get("llm_reasoning"),
            reranked_rank=c.get("reranked_rank"),
            rank_change=c.get("rank_change"),
        )
        for c in ranked
    ]

    total = len(all_results)
    start = (page - 1) * limit

    return {
        "query":           q,
        "dataset":         "en_v2",
        "candidate_count": len(candidates),
        "total":           total,
        "page":            page,
        "limit":           limit,
        "criteria":        criteria,
        "latency_ms": {
            "hybrid_ms": hybrid_ms,
            "llm_ms":    llm_ms,
            "total_ms":  total_ms,
        },
        "results": all_results[start : start + limit],
    }


@app.get("/health")
def health():
    return {
        "status":            "ok",
        "product_count":     len(_products),
        "dataset":           "en_v2",
        "bm25_index":        "loaded" if _bm25_indexes else "not_loaded",
        "dense_index":       "loaded" if _faiss_index  is not None else "not_loaded",
        "dense_model":       "all-MiniLM-L6-v2",
        "llm_model":         CLAUDE_MODEL,
        "anthropic_api_key": "set" if os.environ.get("ANTHROPIC_API_KEY") else "missing",
    }


@app.get("/product/{product_id}")
def get_product(product_id: str):
    p = _by_id.get(product_id)
    if p is None:
        raise HTTPException(status_code=404, detail=f"Product '{product_id}' not found")
    return p
