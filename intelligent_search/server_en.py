"""
Coupang Search — English Intelligent Search (Day 4)

Sidecar service that sits in front of the reranker backend (backend/reranker_server.py
at :8004) and adds head/tail query routing for the English v2 corpus
(data/products_v2.json).

  - Head queries (short, no price/attribute/use-case signals) are fast and
    already well served by hybrid retrieval, so they skip the Claude call
    entirely and route to mode=hybrid.
  - Tail queries (long, multi-attribute, price-qualified) benefit from the
    cross-encoder reranker, so they're parsed with Claude into structured
    search parameters and routed to mode=reranked.

Run: uvicorn intelligent_search.server_en:app --port 8005
"""

import json
import os
import re
import time
from typing import Optional

import httpx
from anthropic import Anthropic
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .classifier import classify_query

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="Coupang Search — Intelligent Search EN (Day 4)", version="4.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

RERANKER_BACKEND_URL = "http://localhost:8004"
CLAUDE_MODEL = "claude-haiku-4-5-20251001"
VALID_CATEGORIES = {"electronics", "fashion", "home_goods", "sports", "beauty"}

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
# Claude-based query parser
# ---------------------------------------------------------------------------

PARSE_SYSTEM_PROMPT = """You are a query parser for an English ecommerce product-search engine.

Given a raw shopper search query, extract structured search parameters and \
respond with ONLY a JSON object (no markdown fences, no explanation) with \
exactly these fields:

- "q": the cleaned keyword query with price phrases and filler words removed, \
suitable for full-text/semantic search. Keep product type, attributes, and \
use-case terms.
- "category": one of "electronics", "fashion", "home_goods", "sports", "beauty", \
or null if the query does not clearly belong to a single category.
- "min_price": the minimum price in USD as a number, or null if not specified.
- "max_price": the maximum price in USD as a number, or null if not specified.

Examples:

Query: "lightweight noise-cancelling headphones under $100 for travel"
{"q": "lightweight noise-cancelling headphones for travel", "category": "electronics", "min_price": null, "max_price": 100}

Query: "waterproof running shoes for marathon training"
{"q": "waterproof running shoes for marathon training", "category": "sports", "min_price": null, "max_price": null}

Query: "organic cruelty-free moisturizer for sensitive skin under $30"
{"q": "organic cruelty-free moisturizer for sensitive skin", "category": "beauty", "min_price": null, "max_price": 30}

Query: "budget yoga mat for beginners"
{"q": "yoga mat for beginners", "category": "sports", "min_price": null, "max_price": null}

Query: "laptop"
{"q": "laptop", "category": "electronics", "min_price": null, "max_price": null}
"""

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.MULTILINE)


def _fallback_parse(query: str, tier: str) -> dict:
    """Raw query, no filters, routed by tier alone (used when Claude is unavailable)."""
    return {
        "q": query,
        "category": None,
        "min_price": None,
        "max_price": None,
        "query_tier": tier,
        "mode": "reranked" if tier == "tail" else "hybrid",
    }


def parse_query(query: str) -> dict:
    """
    Classify the query (head/tail) and, if Claude is available, ask it to
    extract category and price filters. Falls back to the raw query +
    mode=hybrid if the API key is missing or the call fails.
    """
    tier = classify_query(query)
    fallback = _fallback_parse(query, tier)

    client = _get_client()
    if client is None:
        return fallback

    try:
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=300,
            system=PARSE_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": query}],
        )
        text = response.content[0].text.strip()
        text = _JSON_FENCE_RE.sub("", text).strip()
        parsed = json.loads(text)

        category = parsed.get("category")
        if category not in VALID_CATEGORIES:
            category = None

        return {
            "q": parsed.get("q") or query,
            "category": category,
            "min_price": parsed.get("min_price"),
            "max_price": parsed.get("max_price"),
            "query_tier": tier,
            "mode": "reranked" if tier == "tail" else "hybrid",
        }
    except Exception:
        return fallback


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/classify")
def classify(q: str = Query(..., min_length=1, description="Search query")):
    """Instant head/tail classification — no API call."""
    return {"query": q, "tier": classify_query(q)}


@app.get("/parse")
def parse(q: str = Query(..., min_length=1, description="Raw search query")):
    """Classify the query and extract structured filters via Claude."""
    return parse_query(q)


@app.get("/smart-search")
async def smart_search(
    q:     str = Query(..., min_length=1, description="Raw search query"),
    page:  int = Query(1,  ge=1,         description="Page number (1-indexed)"),
    limit: int = Query(20, ge=1, le=100, description="Results per page"),
):
    """
    1. Classify the query as head or tail.
    2. Tail  -> parse with Claude, route to mode=reranked.
       Head  -> skip Claude, route to mode=hybrid with the raw query.
    3. Forward to the reranker backend (:8004) and return its response
       augmented with the parsed query and tier.
    """
    tier = classify_query(q)

    if tier == "tail":
        parsed = parse_query(q)
    else:
        parsed = _fallback_parse(q, tier)

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.get(
                f"{RERANKER_BACKEND_URL}/search",
                params={"q": parsed["q"], "mode": parsed["mode"], "page": page, "limit": limit},
            )
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Reranker backend unavailable: {exc}",
            ) from exc

    backend_response = resp.json()
    backend_response["parsed_query"] = parsed
    backend_response["query_tier"] = tier
    return backend_response


@app.get("/health")
def health():
    return {
        "status": "ok",
        "anthropic_configured": _get_client() is not None,
        "claude_model": CLAUDE_MODEL,
        "reranker_backend": RERANKER_BACKEND_URL,
    }
