# Ecommerce Search System — Day 4: Cross-Encoder Reranking Plan

## What Day 3 Built

| Artifact | Path | Status |
|---|---|---|
| Mandarin dataset | `data/products_zh.json` | 5,000 records |
| Hybrid backend (RRF) | `backend/hybrid_server.py` | Running at `:8003` |
| RRF module | `backend/rrf.py` | Standalone, unit-tested |
| Search UI (three-mode) | `frontend/search-ui/index.html` | BM25 / Dense / Hybrid toggle |
| Mandarin intelligent search | `intelligent_search/server_zh.py` | Running at `:8002` |
| Mandarin eval queries | `evals/queries_zh.json` | 60 queries, 3 tiers |
| Mandarin eval judgments | `evals/judgments_zh.json` | Relevance grades |
| Three-way eval results | `evals/ndcg_three_way.json` | Per-query BM25 / dense / hybrid |
| Inspector UI (three-column) | `frontend/inspector-ui/index.html` | Day 3 live |
| Landing page | `frontend/landing/index.html` | Day 1–3 sections |
| Hybrid RRF research | `research/hybrid_rrf_best_practices.md` | RRF, Chinese search, SPLADE |

### Key Observation from Day 3 Eval

BM25 dominates head and torso queries on Mandarin (jieba tokenisation gives it high precision). The reranker's value is concentrated in **tail queries** — long, multi-attribute, semantically complex queries where dense + cross-encoder interaction modelling beats term-frequency alone. Day 4 targets exactly this gap.

---

## Day 4 Goal

Add a **cross-encoder reranker** as a second stage on top of Day 3's hybrid RRF retrieval. Operate on a new **English product dataset v2** that is richer, heavier on electronics and fashion, and purpose-built for tail queries. Run a four-way eval (BM25 vs dense vs hybrid vs reranked) with tail-query focus.

### Reranking Pipeline Design

```
Query
  │
  ├── BM25 index (top 50)  ──┐
  │                           ├── RRF fusion → top 50 hybrid candidates
  └── FAISS dense (top 50) ──┘
                                        │
                          cross-encoder scores all 50 pairs
                          (4ms × 50 = ~200ms on CPU)
                                        │
                              re-sorted by reranker score
                                        │
                              return top-N with rank_change
```

**Total latency budget:**  
- Hybrid retrieval: ~50ms (BM25 + FAISS parallel, then RRF)  
- Cross-encoder reranking: ~200ms (50 pairs × 4ms each)  
- **End-to-end: ~250ms** — acceptable for interactive search at this scale

---

## Day 4 File Layout

```
coupang-search/
├── data/
│   ├── products.json                   # Day 1: English v1 (untouched)
│   ├── products_korean.json            # Day 2: Korean (untouched)
│   ├── products_zh.json                # Day 3: Mandarin (untouched)
│   └── products_v2.json                # Day 4: English v2 — written by Agent 2
├── backend/
│   ├── server.py                       # Day 1: BM25 at :8000 (untouched)
│   ├── server_biencoder.py             # Day 2: bi-encoder at :8001 (untouched)
│   ├── hybrid_server.py                # Day 3: hybrid at :8003 (untouched)
│   ├── rrf.py                          # Day 3: RRF module (untouched)
│   ├── reranker_server.py              # Day 4: four-mode backend at :8004 — Agent 3
│   └── requirements_day4.txt           # Day 4 deps — Agent 3
├── evals/
│   ├── queries.json                    # Day 1: English v1 queries (untouched)
│   ├── judgments.json                  # Day 1: judgments (untouched)
│   ├── ndcg_results.json               # Day 1: BM25 baseline (untouched)
│   ├── queries_v2.json                 # Day 4: English v2 queries — Agent 6
│   ├── judgments_v2.json               # Day 4: English v2 judgments — Agent 6
│   ├── grade.py                        # updated by Agent 6 (add --mode reranked)
│   └── fourway_results.json            # Day 4: BM25/dense/hybrid/reranked — Agent 6
├── frontend/
│   ├── search-ui/
│   │   ├── index.html                  # updated by Agent 4
│   │   ├── app.js                      # updated by Agent 4
│   │   └── styles.css                  # updated by Agent 4
│   ├── inspector-ui/
│   │   ├── index.html                  # updated by Agent 7
│   │   ├── app.js                      # updated by Agent 7
│   │   └── styles.css                  # updated by Agent 7
│   └── landing/
│       └── index.html                  # updated by Agent 9
├── intelligent_search/
│   ├── __init__.py                     # Day 3 (untouched)
│   ├── parser_zh.py                    # Day 3 (untouched)
│   ├── server_zh.py                    # Day 3 at :8002 (untouched)
│   ├── classifier.py                   # Day 4: head/tail query classifier — Agent 5
│   ├── server_en.py                    # Day 4: English intelligent search at :8005 — Agent 5
│   └── requirements.txt                # updated by Agent 5
└── research/
    ├── best_practices.md               # Day 1–3 research (untouched)
    ├── hybrid_rrf_best_practices.md    # Day 3 research (untouched)
    └── reranking_best_practices.md     # Day 4: cross-encoder research — Agent 8
```

---

## Port Map

| Port | Service | Dataset | Day |
|---|---|---|---|
| 8000 | BM25 backend (`server.py`) | English v1 | Day 1 |
| 8001 | Bi-encoder backend (`server_biencoder.py`) | Korean | Day 2 |
| 8002 | Mandarin intelligent search (`server_zh.py`) | Mandarin | Day 3 |
| 8003 | Hybrid RRF backend (`hybrid_server.py`) | Mandarin | Day 3 |
| 8004 | Reranker backend (`reranker_server.py`) | English v2 | Day 4 |
| 8005 | English intelligent search (`server_en.py`) | English v2 | Day 4 |

---

## Execution Order & Parallelism

```
Agent 8 (research) ─────────────────────────────────────────────────────────────────┐
                                                                                      │
Agent 2 (English v2 data)                                                             │
    └── Agent 3 (reranker backend)                                                    │
            ├── Agent 4 (Search UI four-mode)     ─── parallel ──┐                  │
            ├── Agent 5 (English i-search + head/tail) ─ parallel ─┤                 │
            └── Agent 6 (four-way eval)           ─── parallel ──┤                  │
                        └── Agent 7 (Inspector UI four-column) ───┘                  │
                                    └── Agent 9 (landing page) ◄─────────────────────┘
```

**Wave 1** (immediate, parallel): Agents 2 and 8  
**Wave 2** (after Agent 2): Agent 3  
**Wave 3** (after Agent 3, parallel): Agents 4, 5, 6  
**Wave 4** (after Agents 3 + 6): Agent 7  
**Wave 5** (after Agents 6 + 7 + 8): Agent 9

---

## Agent 2 — `english-v2-data-prep`

### Task
Generate 5,000 synthetic English ecommerce product records with a **heavier mix of
electronics and fashion**, more descriptive product names and descriptions, and product
attributes designed to be discoverable via tail (multi-attribute) queries. Write the
dataset to `data/products_v2.json`.

### Reads
- `data/products.json` — Day 1 English dataset, reference for field structure
  (read-only; do not modify).

### Produces
- `data/products_v2.json` — JSON array of 5,000 objects.

### Record Schema
```json
{
  "id":           "string   — unique, e.g. en2_00001",
  "name":         "string   — descriptive English product title, 5–15 words",
  "description":  "string   — 3–5 sentences with specific attributes, materials, use cases",
  "category":     "string   — one of: electronics | fashion | home_goods | sports | beauty",
  "subcategory":  "string   — English subcategory, e.g. Wireless Headphones, Running Shoes",
  "brand":        "string   — realistic brand names (mix of premium and mid-tier)",
  "price":        "number   — USD, integer",
  "tags":         "string[] — 4–10 specific keywords including attributes and use cases",
  "rating":       "number   — 1.0–5.0, one decimal place",
  "review_count": "integer  — 0–100000",
  "in_stock":     "boolean",
  "attributes":   "object   — category-specific structured attributes (see below)"
}
```

### `attributes` Field by Category
| Category | Required keys |
|---|---|
| electronics | `battery_life_hours`, `weight_grams`, `connectivity` (e.g. "Bluetooth 5.3"), `key_feature` |
| fashion | `material`, `fit` (e.g. "slim", "relaxed"), `occasion`, `sizes_available` |
| home_goods | `material`, `dimensions`, `room_type`, `key_feature` |
| sports | `activity`, `waterproof` (bool), `weight_grams`, `key_feature` |
| beauty | `skin_type`, `key_ingredient`, `size_ml`, `cruelty_free` (bool) |

The `attributes` object must be present and complete for every record. These structured
fields are what make the dataset tail-query-friendly: a query like "lightweight Bluetooth
headphones under 200g with 30-hour battery" can only be answered well if products carry
these attributes in their `name`, `description`, and `tags`.

### Distribution Requirements
| Category | Count | Price range (USD) |
|---|---|---|
| electronics | 1,500 | 19 – 1,999 |
| fashion | 1,500 | 15 – 499 |
| home_goods | 750 | 19 – 999 |
| sports | 750 | 19 – 499 |
| beauty | 500 | 9 – 199 |
| **Total** | **5,000** | |

### Tail-Query-Friendly Requirements
For each category, at least 30% of products must have names/descriptions that specify
**two or more** of the following: material/component, use case/activity, key attribute
(e.g. weight, battery life, waterproof), and target audience (e.g. "professional",
"beginner", "sensitive skin"). This forces the search system to model multi-attribute
queries semantically rather than just term matching.

### Acceptance Criteria
1. `data/products_v2.json` exists and is valid JSON.
2. `len(products_v2) == 5000`.
3. Distribution exactly matches the table: 1,500 electronics, 1,500 fashion, 750
   home_goods, 750 sports, 500 beauty.
4. Every record has all required fields including `attributes`; no null values.
5. `id` values are unique and follow the `en2_NNNNN` pattern.
6. `name` fields average ≥ 7 words; `description` fields average ≥ 3 sentences.
7. `attributes` keys are present and populated for every record (no empty strings).
8. At least 20 distinct brands appear; brands are plausible (not "Brand1", "BrandA").
9. Price, rating, and review_count are within stated ranges.
10. At least 30% of records per category contain two or more specific attributes in their
    name or description (verifiable by string search for attribute-keyword patterns).

### Parallelism
Can start immediately. Run **in parallel with Agent 8**.

---

## Agent 3 — `reranker-backend`

### Task
Build a new four-mode search backend at `backend/reranker_server.py` that indexes
`data/products_v2.json` and serves four retrieval modes: `bm25`, `dense`, `hybrid`,
and `reranked`. The `reranked` mode runs the full two-stage pipeline: hybrid RRF
retrieves the top 50 candidates, then a cross-encoder scores each candidate against
the query and re-sorts the list by `reranker_score`.

The Day 1–3 backends are **not modified**.

### Reads
- `data/products_v2.json` — English v2 corpus to index (written by Agent 2).
- `backend/hybrid_server.py` — reference for the hybrid + RRF pattern (read-only).
- `backend/rrf.py` — import the existing RRF module directly (do not copy it).
- `backend/requirements.txt` — extend with Day 4 deps.

### Produces
- `backend/reranker_server.py` — new standalone four-mode service.
- `backend/requirements_day4.txt` — new file listing Day 4-specific deps:
  `sentence-transformers>=2.7` (already present but ensure cross-encoder support),
  and `cross-encoder/ms-marco-MiniLM-L-6-v2` is loaded via `CrossEncoder` from the
  `sentence_transformers` package.

### Cross-Encoder Model
**Model:** `cross-encoder/ms-marco-MiniLM-L-6-v2`  
Load at startup using `sentence_transformers.CrossEncoder`:

```python
from sentence_transformers import CrossEncoder

reranker = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2', max_length=512)
```

At inference time, call `reranker.predict(query_doc_pairs)` where `query_doc_pairs`
is a list of `[query_text, document_text]` pairs. `document_text` is the concatenation
of `name + " " + description + " " + " ".join(tags)` — the same text used in BM25
indexing. The model returns a list of float scores (logits); higher is more relevant.

CPU throughput: approximately 4ms per pair → 50 pairs × 4ms = ~200ms. This is the
known latency of `ms-marco-MiniLM-L-6-v2` on modern laptop CPUs and matches the
`ms-marco-MiniLM-L-12-v2` paper's small-model benchmark.

### Two-Stage Reranking Pipeline

```python
async def retrieve_reranked(query: str, top_n: int = 20) -> list[dict]:
    # Stage 1: hybrid retrieval (top 50 candidates)
    hybrid_hits = await retrieve_hybrid(query, top_k=50)          # ~50ms
    
    # Stage 2: cross-encoder scoring
    doc_texts = [build_doc_text(products[hit["id"]]) for hit in hybrid_hits]
    pairs = [[query, doc_text] for doc_text in doc_texts]
    scores = reranker.predict(pairs)                                # ~200ms on CPU
    
    # Attach scores and compute rank_change
    for i, (hit, score) in enumerate(zip(hybrid_hits, scores)):
        hit["reranker_score"] = float(score)
        hit["hybrid_rank"] = i + 1
    
    reranked = sorted(hybrid_hits, key=lambda x: x["reranker_score"], reverse=True)
    
    for j, hit in enumerate(reranked):
        hit["reranked_rank"] = j + 1
        hit["rank_change"] = hit["hybrid_rank"] - hit["reranked_rank"]
        # positive = reranker promoted this result
        # negative = reranker demoted this result
    
    return reranked[:top_n]
```

### Hybrid Retrieval (inside `reranker_server.py`)
Implement the same hybrid pattern as Day 3 but for the English v2 corpus.  
- **BM25:** use standard whitespace tokenisation (English doesn't need jieba).  
- **Dense:** use `all-MiniLM-L6-v2` (384-dim, faster than multilingual) since this is
  an English-only dataset.
- **RRF:** import and call `backend.rrf.reciprocal_rank_fusion` directly.
- Candidate size before fusion: top 50 from each arm (sufficient for reranker input).
- **Do not call the Day 3 hybrid backend at port 8003** — this backend is standalone.

### API — `reranker_server.py`

Start command: `uvicorn backend.reranker_server:app --port 8004`

#### `GET /search`
| Parameter | Type | Default | Values |
|---|---|---|---|
| `q` | string | required | free-text query |
| `mode` | string | `reranked` | `bm25`, `dense`, `hybrid`, `reranked` |
| `page` | int | `1` | ≥ 1 |
| `limit` | int | `20` | 1–100 |

Response (mode=reranked):
```json
{
  "query":   "lightweight noise-cancelling headphones long battery",
  "mode":    "reranked",
  "dataset": "en_v2",
  "total":   5000,
  "page":    1,
  "limit":   20,
  "latency_ms": {
    "hybrid_ms":   52,
    "reranker_ms": 198,
    "total_ms":    250
  },
  "results": [
    {
      "id":              "en2_01234",
      "name":            "SoundCore Q45 Active Noise-Cancelling Headphones",
      "category":        "electronics",
      "price":           79,
      "rating":          4.4,
      "brand":           "Anker",
      "tags":            ["noise-cancelling", "wireless", "60h battery"],
      "reranker_score":  8.42,
      "rrf_score":       0.0298,
      "bm25_score":      6.11,
      "embedding_score": 0.843,
      "hybrid_rank":     3,
      "reranked_rank":   1,
      "rank_change":     2
    }
  ]
}
```

- In `mode=bm25`: only `bm25_score` is non-null; all other scores are `null`.
- In `mode=dense`: only `embedding_score` is non-null.
- In `mode=hybrid`: `rrf_score`, `bm25_score`, `embedding_score`, `hybrid_rank` populated;
  `reranker_score`, `reranked_rank`, `rank_change` are `null`.
- In `mode=reranked`: all score fields populated; `latency_ms` block present.
- Pagination applies to all modes, but `reranked` mode always scores all 50 candidates
  before paginating — page 2 of reranked results is results 21–40 from the reranked list.

#### `GET /health`
```json
{
  "status":           "ok",
  "product_count":    5000,
  "dense_index":      "loaded",
  "bm25_index":       "loaded",
  "reranker":         "loaded",
  "reranker_model":   "cross-encoder/ms-marco-MiniLM-L-6-v2",
  "dense_model":      "all-MiniLM-L6-v2",
  "dataset":          "en_v2"
}
```

### Acceptance Criteria
1. Server starts: `uvicorn backend.reranker_server:app --port 8004`.
2. `GET /health` returns `reranker: "loaded"`, `dense_index: "loaded"`, and
   `bm25_index: "loaded"`.
3. `GET /search?q=lightweight+noise+cancelling+headphones&mode=reranked` returns
   results with non-null `reranker_score`, `hybrid_rank`, `reranked_rank`, and
   `rank_change`. `latency_ms.total_ms` is present.
4. `GET /search?q=running+shoes&mode=hybrid` returns results with non-null `rrf_score`
   but `reranker_score` is `null`.
5. `GET /search?q=laptop&mode=bm25` returns results with `bm25_score > 0`; all other
   score fields are `null`.
6. Reranked results differ in order from hybrid results for at least one test query
   (i.e. at least one result has `rank_change != 0`), confirming the reranker is
   actually re-sorting, not just forwarding.
7. `GET /search?q=wireless+earbuds+waterproof+gym&mode=reranked` returns electronics
   products in top-5 — confirms the reranker is ranking relevant results highly for
   a tail query with multiple attributes.
8. `latency_ms.total_ms` ≤ 600ms for a standard reranked query on the 5,000-item corpus
   (generous budget; expected ~250ms).
9. Pagination works across all four modes.
10. `backend/requirements_day4.txt` lists `sentence-transformers>=2.7`.
11. BM25 tokenisation is English whitespace-split (no jieba); dense model is
    `all-MiniLM-L6-v2` (not the multilingual variant).

### Parallelism
Must wait for **Agent 2** (`data/products_v2.json` must exist).

---

## Agent 4 — `search-ui-four-mode`

### Task
Update the Search UI to add a **four-way mode toggle** (BM25 / Dense / Hybrid /
Reranked), display the appropriate score badges for each mode, and add rank-change
indicators in reranked mode.

### Reads
- `backend/reranker_server.py` — understand the four-mode API (read-only).
- `frontend/search-ui/index.html` — existing UI (modify in place).
- `frontend/search-ui/app.js` — existing JS (modify in place).
- `frontend/search-ui/styles.css` — existing styles (modify in place).

### Produces
- `frontend/search-ui/index.html` — updated.
- `frontend/search-ui/app.js` — updated.
- `frontend/search-ui/styles.css` — updated.

### UI Changes Required
| Element | Change |
|---|---|
| Mode toggle | Extend three-mode toggle to four: "BM25" / "Dense" / "Hybrid" / "Reranked" (default: Reranked). |
| Dataset selector | Add "English v2 (Day 4)" option as new default. Keep prior datasets. English v2 queries the reranker backend at port 8004; Day 3 Mandarin queries port 8003; Day 2 Korean queries port 8001; Day 1 English v1 queries port 8000. |
| Result card — reranked mode | Show `reranker_score` as primary badge (e.g. "CE 8.42") in purple. Show `rank_change` as a delta chip: "+2" in green (promoted) or "-3" in red (demoted); "=" if unchanged. Show secondary chips for `hybrid_rank` and `reranked_rank`. |
| Result card — hybrid mode | Show `rrf_score` as primary badge in blue (same as Day 3). |
| Result card — dense mode | Show `embedding_score` as percentage badge (same as Day 2/3). |
| Result card — bm25 mode | Show `bm25_score` (same as Day 1–3). |
| Latency banner | In reranked mode, show the `latency_ms` breakdown below the search bar: "Hybrid 52ms + Reranker 198ms = 250ms total". |
| Rank-change highlight | In reranked mode, cards where `rank_change > 3` get a green left border (reranker significantly promoted). Cards where `rank_change < -3` get a red left border (reranker significantly demoted). |
| Page title / header | Update to "Day 4 — Cross-Encoder Reranking". |
| API constants | Add `RERANKER_API_BASE = 'http://localhost:8004'`. Set `DEFAULT_MODE = 'reranked'` and `DEFAULT_DATASET = 'en_v2'`. |

### Acceptance Criteria
1. Opening `frontend/search-ui/index.html` (backend running) loads without console errors.
2. Searching "lightweight bluetooth headphones long battery life" in Reranked mode shows
   results with reranker scores (purple "CE X.XX" badge) and rank-change chips visible.
3. Latency banner shows the three-part breakdown in reranked mode.
4. Switching to Hybrid shows RRF scores only (blue badge); no reranker fields visible.
5. Switching to Dense shows only `embedding_score` badges.
6. Green/red rank-change borders appear correctly for large `rank_change` values.
7. Switching dataset to "Mandarin (Day 3)" and mode to "Hybrid" queries port 8003
   and shows Mandarin results.
8. With backend stopped, an error-state message renders; no uncaught JS exceptions.

### Parallelism
Must wait for **Agent 3**. Can run **in parallel with Agents 5 and 6**.

---

## Agent 5 — `intelligent-search-en`

### Task
Build an English intelligent search sidecar on port 8005 with **head vs tail query
classification**. When a query is classified as tail, route it to reranked mode to get
the full cross-encoder benefit. When head, route to hybrid (faster, sufficient for
broad queries). Parse English price, category, and attribute filters from natural language.

### Reads
- `backend/reranker_server.py` — understand the four-mode `/search` API (read-only).
- `data/products_v2.json` — derive valid categories, price ranges, and subcategory
  examples for prompt context (read-only).
- `intelligent_search/server_zh.py` — reference for parser + server pattern (read-only).

### Produces
- `intelligent_search/classifier.py` — head/tail query classifier.
- `intelligent_search/server_en.py` — English intelligent search server at port 8005.
- `intelligent_search/requirements.txt` — updated to include `anthropic` (if not present).

### Head vs Tail Classification (`classifier.py`)

A query is **tail** if any of these conditions are met:
1. Token count ≥ 5 (measured by whitespace split).
2. Contains a price indicator: "$", "under", "below", "less than", "between", "cheap",
   "budget", "affordable", "premium", "luxury".
3. Contains an attribute qualifier: "waterproof", "wireless", "long battery", "lightweight",
   "durable", "eco-friendly", "organic", "cruelty-free", or any of the top-20 `attributes`
   keys present in `products_v2.json`.
4. Contains a use-case phrase: "for gym", "for travel", "for work", "for beginners",
   "for sensitive skin", "for oily skin", "for running", "for hiking", etc.

Otherwise, the query is **head**.

```python
def classify_query(query: str) -> str:
    """Return 'head' or 'tail'."""
```

This is a lightweight rule-based classifier — no API call required. Reserve the Claude
call for the structured parsing step.

### Parser Logic (inside `server_en.py`)
Use `claude-haiku-4-5-20251001` to extract structure from English natural language queries.

Input: raw English query string  
Output:
```json
{
  "q":           "cleaned keyword query",
  "category":    "one of the five valid categories or null",
  "min_price":   "number (USD) or null",
  "max_price":   "number (USD) or null",
  "attributes":  {"key": "value", ...},
  "query_tier":  "head or tail",
  "mode":        "reranked (if tail) or hybrid (if head)"
}
```

Example mappings the parser must handle:
| English input | Expected `query_tier` | Expected `mode` |
|---|---|---|
| `laptop` | head | hybrid |
| `shoes` | head | hybrid |
| `lightweight noise-cancelling headphones under $100 for travel` | tail | reranked |
| `waterproof running shoes for marathon training` | tail | reranked |
| `organic cruelty-free moisturizer for sensitive skin under $30` | tail | reranked |
| `Sony WH-1000XM5` | head | hybrid |
| `budget yoga mat for beginners` | tail | reranked |

### API Contract (`server_en.py`)

Start command: `uvicorn intelligent_search.server_en:app --port 8005`

#### `GET /classify?q=<query>`
Returns just the tier classification (no API call):
```json
{"query": "lightweight headphones for gym", "tier": "tail"}
```

#### `GET /parse?q=<raw_query>`
Calls Claude to extract structured parameters plus tier from the classifier.

#### `GET /smart-search?q=<raw_query>&page=1&limit=20`
1. Calls `classify_query` to determine tier.
2. If tail: calls `/parse` via Claude for structured extraction; routes to `mode=reranked`.
3. If head: passes raw query directly; routes to `mode=hybrid` (skips Claude call).
4. Forwards to `http://localhost:8004/search` with appropriate params.
5. Returns backend response augmented with top-level `parsed_query` and `query_tier`.

### Acceptance Criteria
1. Server starts: `uvicorn intelligent_search.server_en:app --port 8005`.
2. `GET /classify?q=laptop` returns `{"tier": "head"}`.
3. `GET /classify?q=waterproof+wireless+earbuds+for+running+under+$50` returns
   `{"tier": "tail"}`.
4. `GET /parse?q=organic+moisturizer+for+dry+skin+under+%2430` returns
   `category: "beauty"`, `max_price: 30`, and `mode: "reranked"`.
5. `GET /smart-search?q=shoes` routes to `mode=hybrid` (head query — no Claude call
   consumed). Verify via response `parsed_query.mode == "hybrid"`.
6. `GET /smart-search?q=lightweight+bluetooth+headphones+60+hour+battery` routes to
   `mode=reranked` and returns electronics products (reranker backend must be running).
7. If the Claude API call fails, the service falls back to raw query + `mode=hybrid`;
   no 500 error.
8. `ANTHROPIC_API_KEY` is read from environment; never hardcoded.
9. `GET /classify` endpoint returns instantly (no API call); measurable latency < 5ms.

### Parallelism
Must wait for **Agent 3**. Can run **in parallel with Agents 4 and 6**.

---

## Agent 6 — `eval-fourway`

### Task
Create an English v2 golden eval dataset and extend `evals/grade.py` to run NDCG@10
against all four retrieval modes, producing a four-way comparison report at
`evals/fourway_results.json`. Emphasise tail queries, where the cross-encoder reranker
is expected to add the most value.

### Reads
- `data/products_v2.json` — select realistic English queries and identify ground-truth
  relevant products.
- `evals/queries.json` + `evals/judgments.json` — Day 1 English eval for structure
  reference (read-only; do not modify).
- `evals/ndcg_three_way.json` — Day 3 three-way results for narrative context (read-only).
- `evals/grade.py` — existing scorer to extend (modify in place).

### Produces
- `evals/queries_v2.json` — 60 English v2 queries with tier labels.
- `evals/judgments_v2.json` — relevance judgements for the English v2 queries.
- `evals/grade.py` — updated to support `--mode bm25|dense|hybrid|reranked|all` and
  `--backend` defaulting to `http://localhost:8004`.
- `evals/fourway_results.json` — final output with all four mode scores.

### English v2 Query Dataset (`queries_v2.json` + `judgments_v2.json`)

Exactly 60 queries. Tier distribution is **deliberately tail-heavy** to stress-test
the reranker:

| Tier | Count | Description |
|---|---|---|
| head | 10 | 1–2 word queries: "laptop", "headphones", "yoga mat" |
| torso | 20 | 3–5 word descriptive queries: "wireless noise cancelling headphones" |
| tail | 30 | 5+ word multi-attribute queries referencing specific attributes |

Category distribution across all 60 queries:
| Category | Count |
|---|---|
| electronics | 18 |
| fashion | 18 |
| home_goods | 9 |
| sports | 9 |
| beauty | 6 |

Tail query examples that must appear (or equivalents):
- "lightweight over-ear headphones with 40+ hour battery for travel"
- "waterproof trail running shoes for wide feet under $120"
- "organic cruelty-free vitamin C serum for hyperpigmentation"
- "slim laptop under 1.5kg for programming with 10-hour battery"
- "moisture-wicking long-sleeve shirt for cold weather running"

```json
// queries_v2.json
[
  {"id": "v01", "query": "headphones", "category": "electronics", "tier": "head"},
  {"id": "v02", "query": "laptop", "category": "electronics", "tier": "head"},
  ...
  {"id": "v31", "query": "lightweight wireless headphones 40 hour battery for travel",
                "category": "electronics", "tier": "tail"},
  ...
]

// judgments_v2.json
[
  {"id": "v01", "grades": {"en2_00012": 3, "en2_00034": 2, "en2_00089": 1}},
  ...
]
```

Relevance scale: 3 = highly relevant, 2 = relevant, 1 = marginal.  
Each query must have ≥ 5 and ≤ 20 graded product IDs.  
All product IDs must exist in `data/products_v2.json`.

### Updated Scoring Script (`grade.py`)

New usage (backwards-compatible — existing flags still work):
```
python evals/grade.py --backend http://localhost:8004 --mode bm25
python evals/grade.py --backend http://localhost:8004 --mode dense
python evals/grade.py --backend http://localhost:8004 --mode hybrid
python evals/grade.py --backend http://localhost:8004 --mode reranked
python evals/grade.py --backend http://localhost:8004 --mode all
```

`--mode all` calls the backend four times per query (once per mode) and writes
`evals/fourway_results.json`. Use `queries_v2.json` and `judgments_v2.json` by default
when backend is port 8004; fall back to original files for ports 8000–8003.

### Output Schema (`fourway_results.json`)
```json
{
  "evaluated_at":           "2026-06-09T...",
  "backend":                "http://localhost:8004",
  "dataset":                "en_v2",
  "day1_bm25_en_baseline":  0.9456,
  "bm25": {
    "mean_ndcg_at_10":  0.XX,
    "by_category": {"electronics": 0.XX, "fashion": 0.XX, "home_goods": 0.XX, "sports": 0.XX, "beauty": 0.XX},
    "by_tier":     {"head": 0.XX, "torso": 0.XX, "tail": 0.XX}
  },
  "dense": {
    "mean_ndcg_at_10":  0.XX,
    "by_category": {...},
    "by_tier":     {...}
  },
  "hybrid": {
    "mean_ndcg_at_10":  0.XX,
    "by_category": {...},
    "by_tier":     {...}
  },
  "reranked": {
    "mean_ndcg_at_10":  0.XX,
    "by_category": {...},
    "by_tier":     {...}
  },
  "deltas": {
    "reranked_vs_hybrid":  {"mean_ndcg_at_10": 0.XX, "tail_ndcg_delta": 0.XX,
                            "comment": "reranker improved over hybrid by X.X pp overall; X.X pp on tail"},
    "reranked_vs_bm25":    {"mean_ndcg_at_10": 0.XX, "comment": "..."},
    "hybrid_vs_bm25":      {"mean_ndcg_at_10": 0.XX, "comment": "..."}
  },
  "per_query": [
    {
      "id":              "v01",
      "query":           "headphones",
      "tier":            "head",
      "bm25_ndcg":       0.XX,
      "dense_ndcg":      0.XX,
      "hybrid_ndcg":     0.XX,
      "reranked_ndcg":   0.XX,
      "best_mode":       "reranked"
    }
  ]
}
```

### Acceptance Criteria
1. `evals/queries_v2.json` contains exactly 60 queries; all product IDs in judgements
   exist in `data/products_v2.json`.
2. Tier distribution: exactly 10 head, 20 torso, 30 tail queries.
3. Category distribution: 18 electronics, 18 fashion, 9 home_goods, 9 sports, 6 beauty.
4. `python evals/grade.py --backend http://localhost:8004 --mode all` completes without
   error (reranker backend must be running with English v2 indexed).
5. `evals/fourway_results.json` is written with four mode keys and floats between 0 and 1.
6. Per-query scores included for all 60 queries with `best_mode` set correctly.
7. `deltas.reranked_vs_hybrid.tail_ndcg_delta` equals
   `reranked.by_tier.tail − hybrid.by_tier.tail`.
8. Reranked `by_tier.tail` NDCG@10 ≥ hybrid `by_tier.tail` NDCG@10 − 0.05 (reranker
   is at least competitive with hybrid on tail queries; ideally it outperforms).
9. Existing `--mode bm25` and `--mode dense` flags still work against port 8000 English
   v1 backend when `--backend http://localhost:8000` is specified.

### Parallelism
Must wait for **Agent 3** (reranker backend must be running for scoring).  
Can run **in parallel with Agents 4 and 5**.

---

## Agent 7 — `inspector-ui-four-column`

### Task
Upgrade the Inspector UI to a **four-column live retrieval comparison** (BM25 / Dense /
Hybrid / Reranked) for English v2 queries, add rank-change highlight annotations, and
update the eval tab to render `evals/fourway_results.json`.

### Reads
- `backend/reranker_server.py` — understand the four-mode API (read-only).
- `evals/fourway_results.json` — loaded via `fetch` at runtime for the eval tab.
- `frontend/inspector-ui/index.html` — existing UI (modify in place).
- `frontend/inspector-ui/app.js` — existing JS (modify in place).
- `frontend/inspector-ui/styles.css` — existing styles (modify in place).

### Produces
- `frontend/inspector-ui/index.html` — updated.
- `frontend/inspector-ui/app.js` — updated.
- `frontend/inspector-ui/styles.css` — updated.

### UI Changes

#### Tab 1 — Dataset Distribution (updated)
Add "English v2 (Day 4)" to the dataset selector (default). Switching to English v2
loads `data/products_v2.json` and renders category/price/rating distribution charts.
Show a new "Attributes coverage" panel displaying the percentage of products per
category that have each key attribute (e.g. "82% of electronics have battery_life_hours").

#### Tab 2 — Retrieval Comparison (updated to four-column)
- Query input, Run button.
- **Four** result columns side by side, all querying the reranker backend at port 8004:
  - Col 1: top 10 BM25 results (`mode=bm25`) — show `bm25_score`.
  - Col 2: top 10 Dense results (`mode=dense`) — show `embedding_score`.
  - Col 3: top 10 Hybrid results (`mode=hybrid`) — show `rrf_score`.
  - Col 4: top 10 Reranked results (`mode=reranked`) — show `reranker_score` +
    `rank_change` delta chip.
- Each row: rank number, product name (truncated to 30 chars), price ($), score.
- **Rank-change highlights in col 4:**
  - Green row: `rank_change > 3` — reranker strongly promoted this result.
  - Red row: `rank_change < -3` — reranker strongly demoted this result.
  - Amber row: result appears in col 4 (Reranked) but NOT in col 3 (Hybrid) top 10 —
    reranker surfaced a result that hybrid missed in the top 10.
- Latency bar below columns showing hybrid time and reranker time as a stacked bar.

#### Tab 3 — Eval Comparison (updated to four-way)
- Loads `evals/fourway_results.json` via `fetch('../evals/fourway_results.json')`.
- Top banner: five scores side by side:
  `Day 1 BM25 (EN v1): 0.9456 | BM25 (EN v2): X.XX | Dense: X.XX | Hybrid: X.XX | Reranked: X.XX`
- Grouped bar chart: per-tier NDCG — four bars per tier (BM25, Dense, Hybrid, Reranked).
  This highlights the reranker's advantage on tail queries.
- Secondary grouped bar chart: per-category NDCG — four bars per category.
- Scatter: hybrid NDCG (x) vs reranked NDCG (y) for each query; dots above the
  y=x diagonal are queries where reranking helped; dots below are regressions.
  Colour-code by tier (head/torso/tail).
- If `fourway_results.json` is absent, show "Eval pending" placeholder.

### Acceptance Criteria
1. Opens in browser without console errors.
2. Tab 1: English v2 toggle loads dataset stats and attribute coverage panel.
3. Tab 2: four-column comparison renders with results when reranker backend is running.
4. Tab 2: green/red row highlights appear correctly for large rank changes.
5. Tab 2: amber highlight appears for results in Reranked but not in Hybrid top 10.
6. Tab 2: latency bar shows hybrid vs reranker split.
7. Tab 2: with backend stopped, shows a warning banner; no uncaught JS exceptions.
8. Tab 3: per-tier grouped bar chart shows four bars per tier.
9. Tab 3: scatter plot renders with correct diagonal reference line and tier colouring.
10. Tab 3: "Eval pending" renders gracefully when `fourway_results.json` is absent.

### Parallelism
Must wait for **Agents 3 and 6** (needs reranker backend and `fourway_results.json`).

---

## Agent 8 — `reranking-research`

### Task
Research and document best practices for cross-encoder reranking in two-stage search
pipelines, focusing on latency trade-offs, candidate set sizing, and head-vs-tail
routing. Produce a new reference document at `research/reranking_best_practices.md`.
Build on, but do not modify, existing research documents.

### Reads
- `research/best_practices.md` — existing research (read-only; do not modify).
- `research/hybrid_rrf_best_practices.md` — Day 3 research (read-only; do not modify).
- Web sources for new content.

### Produces
- `research/reranking_best_practices.md`

### Document Sections Required
1. **Cross-encoder architecture** — how joint query-document encoding differs from
   bi-encoder independent encoding; why cross-attention enables better interaction
   modelling; the accuracy-latency trade-off (cross-encoder O(n) at query time vs
   bi-encoder O(1) with pre-computed vectors).
2. **DISKCO: distilling reranker knowledge** — Amazon's approach to closing the
   quality gap between bi-encoder and cross-encoder via attention-weight distillation
   (arXiv, ACM WWW '24). Key result: 2% improvement over score-only distillation.
   Why this matters for ecommerce: reducing reranking to a bi-encoder operation recovers
   the latency advantage.
3. **SIGIR 2025 early exit for cross-encoders** — layer-skipping when confidence is
   high; 30–50% latency reduction with negligible quality loss. When to enable: high-QPS
   production systems; potential risk of quality regression on ambiguous tail queries.
4. **Production latency budgets** — industry breakdown for a p99 ≤ 300ms search stack:
   first-stage retrieval (~50ms), reranking top-50 vs top-100 vs top-200 (~100–400ms),
   and when reranking is worth the cost. Candidate count vs quality curve: diminishing
   returns past top-100.
5. **Head vs tail routing** — empirical evidence that cross-encoder reranking adds
   more value for tail queries (many attributes, low recall in first stage) than head
   queries (high recall, reranking is redundant). Strategy: rule-based or classifier
   triage sends head queries to hybrid-only, tail queries to full two-stage pipeline.
   Cite Day 3 eval findings (BM25 ≈ hybrid on head; reranker gap wider on tail).
6. **LLM reranking vs cross-encoders** — Formal et al. 2024 comparison: GPT-4 leads
   on zero-shot out-of-domain; cross-encoders remain competitive in-domain at orders of
   magnitude less cost. Practical recommendation for ecommerce: cross-encoder default;
   LLM reranker only for cold-start or new vertical with no fine-tuning data.

### Acceptance Criteria
1. `research/reranking_best_practices.md` exists and is valid Markdown.
2. All six sections are present.
3. DISKCO (Amazon, WWW '24) is cited with the correct venue.
4. SIGIR 2025 early-exit paper is cited.
5. Formal et al. 2024 (cross-encoder vs LLM reranking) is cited.
6. At least one concrete production latency recommendation is made with numbers.
7. Document is ≥ 800 words and ≤ 3,000 words.
8. Existing research files are not modified.

### Parallelism
**No local dependencies.** Can start immediately and run **in parallel with all other agents**.

---

## Agent 9 — `landing-page-day4`

### Task
Update the landing page to add a Day 4 section describing the two-stage reranking
architecture, display the four-way NDCG comparison, link to the new English v2 search
tools, and embed key findings from the reranking research document.

### Reads
- `evals/fourway_results.json` — loaded via `fetch` at runtime for score callout.
- `research/reranking_best_practices.md` — extract the key latency/quality finding.
- `frontend/landing/index.html` — existing landing page with Day 1–3 sections (modify
  in place).
- `frontend/search-ui/index.html` — confirm relative link path (read-only).
- `frontend/inspector-ui/index.html` — confirm relative link path (read-only).

### Produces
- `frontend/landing/index.html` — updated with Day 4 section appended.

### Page Changes Required
| Section | Change |
|---|---|
| Day 1–3 sections | Keep existing content unchanged and clearly labelled. |
| Day 4 header | Add "Day 4 — Cross-Encoder Reranking" section below Day 3. |
| Architecture diagram | Add Day 4 row: English v2 Dataset → [BM25 ∥ Dense] → RRF top-50 → Cross-Encoder → FastAPI :8004 → UIs. |
| Score callout | Fetch `../evals/fourway_results.json`. Display five scores: "Day 1 BM25 (EN v1): 0.9456 \| BM25 (EN v2): X.XX \| Dense: X.XX \| Hybrid: X.XX \| Reranked: X.XX". Show "Scores pending" if absent. |
| Latency card | Display pipeline budget: "Hybrid ~50ms + Reranker ~200ms = ~250ms total" in a callout box alongside the candidate funnel diagram: "5,000 → BM25 top-50 + Dense top-50 → RRF top-50 → Cross-Encoder → top-20". |
| Tail query insight | One-paragraph explanation of why the reranker adds more value for tail queries, citing the `by_tier` deltas from `fourway_results.json`. |
| Research highlight | One-paragraph summary of the key finding from `research/reranking_best_practices.md` with a link to the file. |
| Tech stack | Add to existing list: `cross-encoder/ms-marco-MiniLM-L-6-v2` (reranker), `sentence_transformers.CrossEncoder` (inference). |
| Footer | Keep "Built with Claude Code"; add "Day 4 complete". |

### Link Targets (all must work as relative paths from `frontend/landing/`)
| Element | Links to |
|---|---|
| Search UI card | `../search-ui/index.html` |
| Inspector UI card | `../inspector-ui/index.html` |
| Eval Results card | `../../evals/fourway_results.json` |
| Research document | `../../research/reranking_best_practices.md` |

### Acceptance Criteria
1. `frontend/landing/index.html` opens in a browser without console errors.
2. Day 1–3 sections are preserved and clearly labelled.
3. Score callout shows all five NDCG scores when `fourway_results.json` exists.
4. Score callout shows "Scores pending" gracefully when the file is absent.
5. Latency card and candidate funnel are visible in the Day 4 section.
6. Tail query insight paragraph is present with quantitative delta.
7. All four link targets are present and use the correct relative paths.
8. Page is responsive at 375 px (mobile) and 1280 px (desktop).

### Parallelism
Must wait for **Agents 6, 7, and 8** (needs eval results and research document).

---

## Summary Table

| Agent | Task | Reads | Writes | Waits For | Parallel With |
|---|---|---|---|---|---|
| 2 | English v2 data | `products.json` (ref) | `data/products_v2.json` | — | Agent 8 |
| 3 | Reranker backend | `products_v2.json`, `hybrid_server.py` (ref), `rrf.py` (import) | `reranker_server.py`, `requirements_day4.txt` | Agent 2 | — |
| 4 | Search UI four-mode | `reranker_server.py` (ref), `search-ui/*` | updated `search-ui/*` | Agent 3 | Agents 5, 6 |
| 5 | English i-search + head/tail | `reranker_server.py` (ref), `products_v2.json`, `server_zh.py` (ref) | `classifier.py`, `server_en.py`, updated `requirements.txt` | Agent 3 | Agents 4, 6 |
| 6 | Four-way eval | `products_v2.json`, existing evals | `queries_v2.json`, `judgments_v2.json`, `fourway_results.json`, updated `grade.py` | Agent 3 | Agents 4, 5 |
| 7 | Inspector UI four-column | `reranker_server.py` (ref), `fourway_results.json`, `inspector-ui/*` | updated `inspector-ui/*` | Agents 3, 6 | — |
| 8 | Reranking research | web + existing research (ref) | `research/reranking_best_practices.md` | — | Agents 2–7 |
| 9 | Landing page Day 4 | `fourway_results.json`, `reranking_best_practices.md`, `landing/index.html` | updated `landing/index.html` | Agents 6, 7, 8 | — |

---

## Key Design Decisions

### Why English v2 for the reranker (not Mandarin)?
`cross-encoder/ms-marco-MiniLM-L-6-v2` is fine-tuned on MS MARCO, an English passage
ranking dataset. Its cross-attention captures English lexical and semantic nuance well.
Applying it to Mandarin queries would degrade quality because the model lacks Chinese
vocabulary in its fine-tuning data. Using English v2 isolates the reranker's contribution
cleanly, and the richer attribute schema of v2 gives the cross-encoder meaningful
multi-attribute interactions to model. A future day could add a Chinese cross-encoder
(e.g., `BAAI/bge-reranker-base`).

### Why top 50 into the reranker (not 100)?
At ~4ms per pair on CPU: 50 pairs = 200ms, 100 pairs = 400ms. The 400ms total pipeline
exceeds comfortable interactive latency. Research shows diminishing returns on candidate
count beyond 50 for small corpora (5,000 items, high first-stage recall). For a
production corpus of millions, the sweet spot shifts to 100–200; at 5K it's 50. If the
Day 6 eval shows recall gaps at 50, this can be tuned upward.

### Why `all-MiniLM-L6-v2` for the dense arm (not multilingual)?
The v2 dataset is English-only. The multilingual model (`paraphrase-multilingual-MiniLM-L12-v2`)
is optimised across 50+ languages and is 12 layers vs the English model's 6. For a
monolingual corpus `all-MiniLM-L6-v2` is faster, has smaller index size, and matches
or exceeds the multilingual model on English benchmarks (MTEB English subset). Keeping
the best model for the job per language is the correct architecture.

### Why 30 tail queries out of 60 in the eval?
Day 3 showed that BM25 ≈ hybrid ≈ reranked on head queries (NDCG@10 ≥ 0.98 for all
modes on simple one-word queries). The discriminating signal is in tail queries.
A 50% tail-query eval set gives statistical power to measure the reranker's contribution
where it actually matters, rather than averaging over head queries where all systems
are already near ceiling.

### Why `rank_change = hybrid_rank − reranked_rank` (not the reverse)?
A positive `rank_change` means the reranker moved the result up (hybrid rank was 8,
reranked rank is 2 → rank_change = +6). Positive = good promotion. Negative = demotion.
This is the intuitive direction for display in the UI: green badge "+6" means the
reranker rescued this result.

### Why a rule-based head/tail classifier (not a model)?
The classification heuristics (query length, price keywords, attribute keywords) are
fast (< 1ms), transparent, and reliable for English product search. A neural classifier
would add latency and inference cost for negligible quality gain on clear-cut cases.
The rule-based approach is also inspectable — when it misclassifies, the rule is
obvious and fixable. It handles the 90% case; edge cases can be addressed later with
a lightweight fine-tuned classifier if needed.
