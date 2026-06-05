# Ecommerce Search System — Day 3: Hybrid Retrieval Plan

## What Day 2 Built

| Artifact | Path | Status |
|---|---|---|
| Korean product dataset | `data/products_korean.json` | 5,000 records |
| BM25 backend | `backend/server.py` | Running at `:8000` |
| Bi-encoder backend | `backend/server_biencoder.py` | Running at `:8001` |
| Search UI (dense mode) | `frontend/search-ui/index.html` | Mode toggle, embedding_score badges |
| Korean eval queries | `evals/queries_korean.json` | 60 Korean queries |
| Korean eval judgments | `evals/judgments_korean.json` | Relevance grades |
| BM25 vs bi-encoder comparison | `evals/ndcg_comparison.json` | Per-query NDCG@10 |
| Inspector UI (Day 2) | `frontend/inspector-ui/index_day2.html` | Three-column comparison |
| Landing page | `frontend/landing/index.html` | Day 1 + Day 2 sections |
| Research doc | `research/best_practices.md` | RRF, hybrid, multilingual coverage |

## Day 3 Goal

Upgrade the search backend to **hybrid retrieval**: combine BM25 (exact-match) and
bi-encoder (semantic) scores using **Reciprocal Rank Fusion (RRF)**, operating on a new
**Mandarin (Chinese) product dataset**. Run a three-way eval (BM25 vs bi-encoder vs
hybrid) and surface the results across all UIs.

Key design constraints (see Agent 3 for details):
- RRF formula: `score(d) = 1/(k + rank_bm25) + 1/(k + rank_biencoder)`, `k = 60`
- Take top 100 candidates from each algorithm before fusion
- Run BM25 and bi-encoder retrieval **in parallel using asyncio**
- Hybrid backend runs on **port 8003** as a standalone service

---

## Day 3 File Layout

```
coupang-search/
├── data/
│   ├── products.json                  # Day 1: English (untouched)
│   ├── products_korean.json           # Day 2: Korean (untouched)
│   └── products_zh.json               # Day 3: Mandarin — written by Agent 2
├── backend/
│   ├── server.py                      # Day 1: BM25 at :8000 (untouched)
│   ├── server_biencoder.py            # Day 2: bi-encoder at :8001 (untouched)
│   ├── hybrid_server.py               # Day 3: hybrid at :8003 — written by Agent 3
│   ├── rrf.py                         # Day 3: RRF fusion module — written by Agent 3
│   └── requirements.txt               # updated by Agent 3 (asyncio already stdlib)
├── evals/
│   ├── queries.json                   # Day 1: English queries (untouched)
│   ├── judgments.json                 # Day 1: English judgments (untouched)
│   ├── ndcg_results.json              # Day 1: BM25 baseline = 0.9456 (untouched)
│   ├── queries_korean.json            # Day 2: Korean queries (untouched)
│   ├── judgments_korean.json          # Day 2: Korean judgments (untouched)
│   ├── ndcg_comparison.json           # Day 2: BM25 vs bi-encoder (untouched)
│   ├── queries_zh.json                # Day 3: Mandarin queries — written by Agent 6
│   ├── judgments_zh.json              # Day 3: Mandarin judgments — written by Agent 6
│   ├── grade.py                       # updated by Agent 6 (add --mode hybrid/all)
│   └── threeway_results.json          # Day 3: BM25 vs dense vs hybrid — written by Agent 6
├── frontend/
│   ├── search-ui/
│   │   ├── index.html                 # updated by Agent 4
│   │   ├── app.js                     # updated by Agent 4
│   │   └── styles.css                 # updated by Agent 4
│   ├── inspector-ui/
│   │   ├── index.html                 # updated by Agent 7
│   │   ├── app.js                     # updated by Agent 7
│   │   └── styles.css                 # updated by Agent 7
│   └── landing/
│       └── index.html                 # updated by Agent 9
├── intelligent_search/                # new package — Agent 5
│   ├── __init__.py
│   ├── parser_zh.py
│   ├── server_zh.py
│   └── requirements.txt
└── research/
    └── hybrid_rrf_best_practices.md   # Agent 8
```

---

## Port Map

| Port | Service | Day |
|---|---|---|
| 8000 | BM25 backend (`server.py`) | Day 1 |
| 8001 | Bi-encoder backend (`server_biencoder.py`) | Day 2 |
| 8002 | Mandarin intelligent search sidecar | Day 3 |
| 8003 | Hybrid BM25 + bi-encoder + RRF backend | Day 3 |

---

## Execution Order & Parallelism

```
Agent 8 (research) ──────────────────────────────────────────────────────────────────┐
                                                                                      │
Agent 2 (Mandarin data)                                                               │
    └── Agent 3 (hybrid backend)                                                      │
            ├── Agent 4 (Search UI)       ─── parallel ──┐                           │
            ├── Agent 5 (Mandarin i-search) ── parallel ──┤                           │
            └── Agent 6 (three-way eval)  ─── parallel ──┤                           │
                        └── Agent 7 (Inspector UI) ──────┘                           │
                                    └── Agent 9 (landing page) ◄─────────────────────┘
```

**Wave 1** (immediate, parallel): Agents 2 and 8  
**Wave 2** (after Agent 2): Agent 3  
**Wave 3** (after Agent 3, parallel): Agents 4, 5, 6  
**Wave 4** (after Agents 3 + 6): Agent 7  
**Wave 5** (after Agents 6 + 7 + 8): Agent 9

---

## Agent 2 — `mandarin-data-prep`

### Task
Generate 5,000 synthetic Mandarin ecommerce product records and write them to
`data/products_zh.json`. Fields mirror the Day 1/2 schema but with Simplified Chinese
`name`, `description`, `subcategory`, and `tags` fields. Brands should mix Chinese
tech and consumer brands with international ones.

### Reads
- `data/products_korean.json` — reference for field structure and distribution pattern
  (read-only; do not modify).

### Produces
- `data/products_zh.json` — JSON array of 5,000 objects.

### Record Schema
```json
{
  "id":           "string   — unique, e.g. zh_00001",
  "name":         "string   — Simplified Chinese product title, 4–12 words",
  "description":  "string   — 2–4 Simplified Chinese sentences of searchable text",
  "category":     "string   — one of: electronics | fashion | home_goods | sports | beauty",
  "subcategory":  "string   — Chinese subcategory, e.g. 智能手机, 跑步鞋, 沙发",
  "brand":        "string   — mix of Chinese brands (小米, 华为, 联想, 安踏, 完美日记, 百雀羚…) and international brands",
  "price":        "number   — CNY (Chinese Yuan/RMB), integer",
  "tags":         "string[] — 3–8 relevant Simplified Chinese keywords",
  "rating":       "number   — 1.0–5.0, one decimal place",
  "review_count": "integer  — 0–100000",
  "in_stock":     "boolean"
}
```

### Distribution Requirements
| Category     | Count | Price range (CNY) |
|---|---|---|
| electronics  | 1,000 | 99 – 9,999        |
| fashion      | 1,000 | 29 – 2,999        |
| home_goods   | 1,000 | 49 – 4,999        |
| sports       | 1,000 | 39 – 2,999        |
| beauty       | 1,000 | 19 – 999          |

### Acceptance Criteria
1. `data/products_zh.json` exists and is valid JSON.
2. `len(products_zh) == 5000`.
3. Each of the five categories contains exactly 1,000 records.
4. Every record has all required fields; no null values.
5. `id` values are unique and follow the `zh_NNNNN` pattern.
6. `name` and `description` fields contain Simplified Chinese text (Unicode range
   U+4E00–U+9FFF present in each record).
7. Price, rating, and review_count are within stated ranges.
8. At least 10 distinct Chinese brands appear across the dataset.
9. `tags` array contains words that semantically overlap with `name` and `description`.

### Parallelism
Can start immediately. Run **in parallel with Agent 8**.

---

## Agent 3 — `hybrid-backend`

### Task
Build a new hybrid retrieval backend at `backend/hybrid_server.py` that indexes
`data/products_zh.json` and serves three retrieval modes: `bm25`, `dense`, and
`hybrid`. In `hybrid` mode, both algorithms run **in parallel via asyncio**, their top
100 candidates are fused with **Reciprocal Rank Fusion**, and the merged list is
returned sorted by descending RRF score.

The Day 1 and Day 2 servers (`server.py`, `server_biencoder.py`) are **not modified**.

### Reads
- `data/products_zh.json` — Mandarin corpus to index (written by Agent 2).
- `backend/server.py` — reference for BM25 tokeniser and index pattern (read-only).
- `backend/server_biencoder.py` — reference for FAISS index pattern (read-only).
- `backend/requirements.txt` — extend with any new dependencies.

### Produces
- `backend/hybrid_server.py` — new standalone hybrid service.
- `backend/rrf.py` — pure-function RRF fusion module (no FastAPI dependency).
- `backend/requirements_day3.txt` — new file listing Day 3-specific deps: `jieba>=0.42`
  (Chinese tokeniser for BM25). All other deps (`sentence-transformers`, `faiss-cpu`,
  `rank_bm25`, `fastapi`, `uvicorn`) are already in `backend/requirements.txt` from
  Day 2 and do not need to be repeated.

### Model
Use `paraphrase-multilingual-MiniLM-L12-v2` from `sentence-transformers` — the same
model used in Day 2. It supports Mandarin (Chinese) out of the box. This keeps the
dense component constant so the three-way eval isolates the effect of RRF fusion, not
a model upgrade.

Embed all 5,000 products at startup. Store a FAISS `IndexFlatIP` index in memory
(L2-normalise all vectors so inner product equals cosine similarity).

### Jieba Tokeniser for BM25

Chinese text has no whitespace between words, so splitting on whitespace produces one
token per phrase and BM25 scores near zero. **jieba** (`pip install jieba`) performs
Chinese word segmentation and must be used for **all text field tokenisation** — both
at index-build time and at query time.

```python
import jieba

def tokenise_zh(text: str) -> list[str]:
    """Segment Mandarin text with jieba; drop single-character tokens and punctuation."""
    tokens = [t.strip() for t in jieba.cut(text) if t.strip()]
    return [t for t in tokens if len(t) > 1]  # drop single chars (particles, punctuation)
```

Apply `tokenise_zh` to the concatenated `name + " " + description + " " + " ".join(tags)`
for each product when building the BM25 index, and to the incoming query string before
BM25 scoring. The dense (FAISS) path does not use jieba — the sentence-transformer
model handles Chinese tokenisation internally.

### RRF Module (`rrf.py`)

```python
def reciprocal_rank_fusion(
    bm25_ids: list[str],    # ordered list of product IDs, best first (up to 100)
    dense_ids: list[str],   # ordered list of product IDs, best first (up to 100)
    k: int = 60,
) -> list[tuple[str, float]]:
    """Return [(product_id, rrf_score), ...] sorted descending by rrf_score."""
```

- `score(d) = 1/(k + rank_bm25(d)) + 1/(k + rank_dense(d))`
- Products that appear in only one list still get a score (the missing rank is treated
  as infinity, contributing 0 from that component).
- `k = 60` is the default; callers may override.

### API — `hybrid_server.py`

Start command: `uvicorn backend.hybrid_server:app --port 8003`

#### `GET /search`
| Parameter | Type   | Default  | Values |
|---|---|---|---|
| `q`       | string | required | free-text query |
| `mode`    | string | `hybrid` | `bm25`, `dense`, `hybrid` |
| `page`    | int    | `1`      | ≥ 1 |
| `limit`   | int    | `20`     | 1–100 |

Response:
```json
{
  "query":   "无线耳机",
  "mode":    "hybrid",
  "dataset": "zh",
  "total":   5000,
  "page":    1,
  "limit":   20,
  "results": [
    {
      "id":              "zh_00042",
      "name":            "小米无线蓝牙耳机 Pro",
      "category":        "electronics",
      "price":           299,
      "rating":          4.5,
      "brand":           "小米",
      "tags":            ["无线", "蓝牙", "耳机"],
      "rrf_score":       0.0312,
      "bm25_score":      7.42,
      "embedding_score": 0.871,
      "bm25_rank":       3,
      "dense_rank":      5
    }
  ]
}
```

- In `mode=bm25`: `embedding_score`, `rrf_score`, `bm25_rank`, `dense_rank` are `null`.
- In `mode=dense`: `bm25_score`, `rrf_score`, `bm25_rank`, `dense_rank` are `null`.
- In `mode=hybrid`: all score fields are populated.

#### Parallelism inside hybrid mode
```python
import asyncio

async def retrieve_hybrid(query: str, top_k: int = 100):
    bm25_task  = asyncio.to_thread(retrieve_bm25,  query, top_k)
    dense_task = asyncio.to_thread(retrieve_dense, query, top_k)
    bm25_hits, dense_hits = await asyncio.gather(bm25_task, dense_task)
    return rrf.reciprocal_rank_fusion(bm25_hits, dense_hits, k=60)
```

`retrieve_bm25` and `retrieve_dense` are synchronous functions; `asyncio.to_thread`
runs them in a thread-pool executor without blocking the event loop.

#### `GET /health`
```json
{
  "status":        "ok",
  "product_count": 5000,
  "dense_index":   "loaded",
  "bm25_index":    "loaded",
  "model":         "paraphrase-multilingual-MiniLM-L12-v2"
}
```

### Acceptance Criteria
1. Server starts: `uvicorn backend.hybrid_server:app --port 8003`.
2. `GET /health` returns `dense_index: "loaded"` and `bm25_index: "loaded"`.
3. `GET /search?q=无线耳机&mode=hybrid` returns results with non-null `rrf_score`,
   `bm25_score`, `embedding_score`, `bm25_rank`, and `dense_rank`.
4. `GET /search?q=运动鞋&mode=bm25` returns results with `bm25_score > 0`; `rrf_score`
   and `embedding_score` are `null`.
5. `GET /search?q=运动鞋&mode=dense` returns results with `embedding_score > 0`; `rrf_score`
   and `bm25_score` are `null`.
6. Hybrid mode returns a **different rank ordering** from both bm25-only and dense-only
   for at least one test query — confirming RRF is actually fusing, not just forwarding.
7. `rrf.py` unit-testable independently of FastAPI: `reciprocal_rank_fusion(['a','b'],
   ['b','a'])` returns `'b'` ranked first (it appears in position 1 of dense, tying
   with position 1 of bm25 — check the math).
8. Pagination works across all three modes.
9. Query latency for `mode=hybrid` ≤ 500 ms for top-20 results (both retrievers run
   concurrently, so latency ≈ max(BM25, dense), not sum).
10. jieba is used for tokenisation: `GET /search?q=无线耳机&mode=bm25` returns
    `bm25_score > 0` — confirming jieba segmented "无线耳机" into ["无线", "耳机"]
    rather than treating the whole phrase as a single unseen token.
11. `backend/requirements_day3.txt` exists and contains `jieba>=0.42`.

### Parallelism
Must wait for **Agent 2** to complete (`data/products_zh.json` must exist).

---

## Agent 4 — `search-ui-hybrid`

### Task
Update the Search UI to add a **three-way mode toggle** (BM25 / Dense / Hybrid),
display the appropriate score badges for each mode, and default to the Mandarin dataset
and hybrid mode.

### Reads
- `backend/hybrid_server.py` — understand the updated `/search` API modes (read-only).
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
| Mode toggle | Replace two-option toggle with three-option toggle: "BM25" / "Dense" / "Hybrid" (default: Hybrid). Sends `mode=bm25`, `mode=dense`, or `mode=hybrid`. |
| Dataset selector | Add "Mandarin (Day 3)" option (default). Keep "Korean (Day 2)" and "English (Day 1)". Mandarin queries the hybrid backend at port 8003; Korean and English query port 8001 and 8000 respectively. |
| Result card — hybrid mode | Show `rrf_score` as primary badge (e.g., "RRF 0.0312") in blue; show `bm25_rank` and `dense_rank` as secondary chips (e.g., "BM25 #3" "Dense #5"). |
| Result card — dense mode | Show `embedding_score` as percentage similarity badge (same as Day 2). |
| Result card — bm25 mode | Show `bm25_score` (same as Day 1/2). |
| Rank divergence highlight | In hybrid mode, if `abs(bm25_rank - dense_rank) > 10`, highlight the card border in amber — this signals a product where BM25 and dense strongly disagreed and RRF resolved the tie. |
| Page title / header | Update to "Day 3 — Hybrid Retrieval". |
| API constants | Add `HYBRID_API_BASE = 'http://localhost:8003'` alongside existing `API_BASE`. Set `DEFAULT_MODE = 'hybrid'` and `DEFAULT_DATASET = 'zh'`. |

### Acceptance Criteria
1. Opening `frontend/search-ui/index.html` (backend running) loads without console errors.
2. Searching "无线耳机" in Hybrid mode returns Mandarin products with RRF score and
   rank chips visible.
3. Switching to BM25 mode shows only `bm25_score` badges; switching to Dense shows only
   `embedding_score` badges.
4. Switching dataset to "Korean (Day 2)" and mode to "Dense" returns Korean products
   from port 8001.
5. Amber highlight appears when `abs(bm25_rank - dense_rank) > 10`.
6. With all backends stopped, an error-state message renders rather than crashing.

### Parallelism
Must wait for **Agent 3**. Can run **in parallel with Agents 5 and 6**.

---

## Agent 5 — `intelligent-search-zh`

### Task
Build a Mandarin-aware intelligent search sidecar service that parses natural-language
Chinese queries into structured parameters, then proxies to the hybrid backend.
Must be startable with `uvicorn intelligent_search.server_zh:app --port 8002`.

### Reads
- `backend/hybrid_server.py` — understand the `/search` API shape (read-only).
- `data/products_zh.json` — derive valid category names, price ranges, and
  representative subcategories for prompt context (read-only).

### Produces
- `intelligent_search/__init__.py` (create if absent)
- `intelligent_search/parser_zh.py`
- `intelligent_search/server_zh.py`
- `intelligent_search/requirements.txt` — must include `fastapi`, `uvicorn`, `anthropic`.

### Parser Logic (`parser_zh.py`)
Use Claude API (`claude-haiku-4-5-20251001`) to extract structure from Mandarin
free-text queries.

Input: raw Mandarin query string  
Output:
```json
{
  "q":         "cleaned keyword query (price/budget words removed)",
  "category":  "one of the five valid categories or null",
  "min_price": "number (CNY) or null",
  "max_price": "number (CNY) or null",
  "mode":      "hybrid"
}
```

Example mappings the parser must handle:
| Mandarin input | Expected output |
|---|---|
| `100元以下跑步鞋` | `{q:"跑步鞋", category:"sports", max_price:100}` |
| `200到500元之间的护肤品` | `{q:"护肤品", category:"beauty", min_price:200, max_price:500}` |
| `4K电视` | `{q:"4K电视", category:"electronics"}` |
| `便宜的瑜伽垫` | `{q:"瑜伽垫", category:"sports", max_price:100}` |
| `蓝色牛仔夹克` | `{q:"蓝色牛仔夹克", category:"fashion"}` |
| `小米手机` | `{q:"小米手机", category:"electronics"}` |

### API Contract (`server_zh.py`)

#### `GET /parse?q=<raw_query>`
Returns the parsed parameter object (does not call backend).

#### `GET /smart-search?q=<raw_query>&page=1&limit=20`
1. Calls `/parse` internally.
2. Forwards parsed params (including `mode=hybrid`) to `http://localhost:8003/search`.
3. Returns backend response augmented with a top-level `parsed_query` field.

### Acceptance Criteria
1. Server starts: `uvicorn intelligent_search.server_zh:app --port 8002`.
2. `GET /parse?q=100元以下蓝牙耳机` returns `category: "electronics"` and
   `max_price: 100`.
3. `GET /parse?q=瑜伽垫` returns `category: "sports"`.
4. `GET /smart-search?q=便宜的口红` returns beauty products with relevant items
   (hybrid backend must be running).
5. If the Claude API call fails, the service falls back to passing the raw query
   unchanged with `mode=hybrid`; no 500 error.
6. `ANTHROPIC_API_KEY` is read from environment; never hardcoded.
7. Parser prompt is bilingual (Chinese + English instructions) so Claude handles both
   languages in the query string.

### Parallelism
Must wait for **Agent 3**. Can run **in parallel with Agents 4 and 6**.

---

## Agent 6 — `eval-threeway`

### Task
Create a Mandarin golden eval dataset and extend `evals/grade.py` to run NDCG@10
against all three retrieval modes simultaneously, producing a three-way comparison
report at `evals/threeway_results.json`.

### Reads
- `data/products_zh.json` — select realistic Mandarin queries and identify ground-truth
  relevant products.
- `evals/queries_korean.json` + `evals/judgments_korean.json` — Day 2 eval for reference
  structure (read-only; do not modify).
- `evals/ndcg_comparison.json` — Day 2 BM25 vs bi-encoder baseline (read-only).
- `evals/grade.py` — existing scorer to extend (modify in place).

### Produces
- `evals/queries_zh.json` — 60 Mandarin queries with tier labels.
- `evals/judgments_zh.json` — relevance judgements for the Mandarin queries.
- `evals/grade.py` — updated to support `--mode bm25|dense|hybrid|all` and
  `--backend` defaulting to `http://localhost:8003`.
- `evals/threeway_results.json` — final output with all three scores.

### Mandarin Query Dataset (`queries_zh.json` + `judgments_zh.json`)

Exactly 60 queries (12 per category, 4 head / 4 torso / 4 tail each):

```json
// queries_zh.json
[
  { "id": "z01", "query": "耳机",     "category": "Electronics", "tier": "head" },
  { "id": "z02", "query": "笔记本电脑", "category": "Electronics", "tier": "head" },
  ...
]

// judgments_zh.json
[
  { "id": "z01", "grades": { "zh_00012": 3, "zh_00034": 2, ... } },
  ...
]
```

Relevance scale: 3 = highly relevant, 2 = relevant, 1 = marginal.  
Each query must have ≥ 5 and ≤ 15 graded product IDs.  
All product IDs must exist in `data/products_zh.json`.

### Updated Scoring Script (`grade.py`)

New usage (backwards-compatible — old flags still work):
```
python evals/grade.py --backend http://localhost:8003 --mode bm25
python evals/grade.py --backend http://localhost:8003 --mode dense
python evals/grade.py --backend http://localhost:8003 --mode hybrid
python evals/grade.py --backend http://localhost:8003 --mode all
```

`--mode all` calls the backend three times per query (once per mode) and writes a
combined three-way report to `evals/threeway_results.json`.

### Output Schema (`threeway_results.json`)
```json
{
  "evaluated_at":       "2026-06-04T...",
  "backend":            "http://localhost:8003",
  "dataset":            "zh",
  "day1_bm25_en_baseline": 0.9456,
  "bm25_zh": {
    "mean_ndcg_at_10": 0.XX,
    "by_category": { "electronics": 0.XX, "fashion": 0.XX, "home_goods": 0.XX, "sports": 0.XX, "beauty": 0.XX },
    "by_tier":     { "head": 0.XX, "torso": 0.XX, "tail": 0.XX }
  },
  "dense_zh": {
    "mean_ndcg_at_10": 0.XX,
    "by_category": { ... },
    "by_tier":     { ... }
  },
  "hybrid_zh": {
    "mean_ndcg_at_10": 0.XX,
    "by_category": { ... },
    "by_tier":     { ... }
  },
  "deltas": {
    "hybrid_vs_bm25":  { "mean_ndcg_at_10": 0.XX, "comment": "hybrid improved over bm25 by X.X pp" },
    "hybrid_vs_dense": { "mean_ndcg_at_10": 0.XX, "comment": "hybrid improved over dense by X.X pp" }
  },
  "per_query": [
    {
      "id":          "z01",
      "query":       "耳机",
      "bm25_ndcg":   0.XX,
      "dense_ndcg":  0.XX,
      "hybrid_ndcg": 0.XX,
      "best_mode":   "hybrid"
    }
  ]
}
```

### Acceptance Criteria
1. `evals/queries_zh.json` contains exactly 60 queries; all product IDs in judgements
   exist in `data/products_zh.json`.
2. Distribution: exactly 12 queries per category, 4 per tier.
3. `python evals/grade.py --backend http://localhost:8003 --mode all` completes without
   error (hybrid backend must be running with Mandarin data indexed).
4. `evals/threeway_results.json` is written with `bm25_zh`, `dense_zh`, and `hybrid_zh`
   mean NDCG@10 values as floats between 0 and 1.
5. Per-query scores included for all 60 queries, with `best_mode` correctly set to
   whichever of the three modes scored highest for that query.
6. `deltas.hybrid_vs_bm25.mean_ndcg_at_10` equals
   `hybrid_zh.mean_ndcg_at_10 − bm25_zh.mean_ndcg_at_10`.
7. Hybrid NDCG@10 ≥ max(bm25_zh, dense_zh) — 0.05 (hybrid is within 5 pp of the better
   individual retriever; ideally it outperforms both).
8. Existing `--mode bm25` and `--mode dense` flags still work against the original Day 1
   English backend at port 8000.

### Parallelism
Must wait for **Agent 3** (hybrid backend must be running for scoring).  
Can run **in parallel with Agents 4 and 5**.

---

## Agent 7 — `inspector-ui-threeway`

### Task
Upgrade the Inspector UI to show a **three-way retrieval comparison** (BM25, dense,
hybrid) for Mandarin queries, and add a new eval tab that renders the
`evals/threeway_results.json` data.

### Reads
- `backend/hybrid_server.py` — understand the updated API (read-only).
- `data/products_zh.json` — loaded via `fetch` at runtime for dataset stats.
- `evals/threeway_results.json` — loaded via `fetch` at runtime for the eval tab.
- `frontend/inspector-ui/index.html` — existing UI (modify in place).
- `frontend/inspector-ui/app.js` — existing JS (modify in place).
- `frontend/inspector-ui/styles.css` — existing styles (modify in place).

### Produces
- `frontend/inspector-ui/index.html` — updated.
- `frontend/inspector-ui/app.js` — updated.
- `frontend/inspector-ui/styles.css` — updated.

### UI Changes

#### Tab 1 — Dataset Distribution (updated)
Add "Mandarin (Day 3)" to the dataset selector. Switching to Mandarin loads
`data/products_zh.json` and re-renders all five category/price/rating charts. Prices
are formatted as `¥XX` (CNY).

#### Tab 2 — Retrieval Comparison (updated to three-way)
- Query input, Run button.
- **Three** result columns side by side, all querying the hybrid backend (port 8003):
  - Left: top 10 BM25 results (`mode=bm25`) — show `bm25_score`.
  - Centre: top 10 Dense results (`mode=dense`) — show `embedding_score`.
  - Right: top 10 Hybrid results (`mode=hybrid`) — show `rrf_score`.
- Each row: rank, product name (Chinese), price (¥ formatted), score.
- **Diff highlights:**
  - Amber: product appears in BM25 or Dense but not in Hybrid top 10 (hybrid dropped it).
  - Green: product appears in Hybrid top 10 but not in both BM25 and Dense (hybrid rescued it).
  - Red: rank position differs by > 5 between any two columns.

#### Tab 3 — Eval Comparison (updated from Day 2 two-way to three-way)
- Loads `evals/threeway_results.json` via `fetch('../evals/threeway_results.json')`.
- Top banner: four scores side by side:
  `Day 1 BM25 (EN): 0.9456 | BM25 (ZH): X.XX | Dense (ZH): X.XX | Hybrid (ZH): X.XX`
- Grouped bar chart: per-category NDCG — three bars per category (BM25, Dense, Hybrid).
- Scatter plot: BM25 score (x-axis) vs Hybrid score (y-axis); colour-code dots by whether
  Dense was higher or lower than Hybrid.
- If `threeway_results.json` is absent, show "Eval pending" placeholder.

### Acceptance Criteria
1. Opens in browser without console errors.
2. Tab 1: Mandarin dataset toggle works; category totals sum to 5,000; prices shown in ¥.
3. Tab 2: three-column comparison renders with results when hybrid backend is running.
4. Tab 2: green and amber highlights appear as described.
5. Tab 2: with backend stopped, shows a warning banner rather than crashing.
6. Tab 3: banner shows all four NDCG scores when `threeway_results.json` is present.
7. Tab 3: grouped bar chart shows three bars per category.
8. Tab 3: "Eval pending" renders gracefully when `threeway_results.json` is absent.

### Parallelism
Must wait for **Agents 3 and 6** (needs hybrid backend and `threeway_results.json`).

---

## Agent 8 — `hybrid-rrf-research`

### Task
Research and document best practices for hybrid BM25 + dense retrieval with RRF fusion,
with particular attention to Mandarin (Chinese) ecommerce search. Produce a concise
reference document at `research/hybrid_rrf_best_practices.md`.

### Reads
- `research/best_practices.md` — existing research (read-only; extend, do not replace).
- Web sources only for new content.

### Produces
- `research/hybrid_rrf_best_practices.md`

### Document Sections Required
1. **RRF deep-dive** — derivation of the RRF formula, intuition behind `k=60`, empirical
   results vs CombSUM / CombMNZ / linear interpolation; when to tune `k`.
2. **BM25 + dense fusion strategies** — RRF vs score normalisation vs learned fusion
   weights (LambdaMART, etc.); data requirements for each; zero-shot vs supervised.
3. **Chinese-specific dense models** — comparison of `paraphrase-multilingual-MiniLM-L12-v2`,
   `BAAI/bge-base-zh-v1.5`, `BAAI/bge-m3`, `intfloat/multilingual-e5-base` for Chinese
   ecommerce; trade-offs on quality, speed, and model size.
4. **Chinese tokenisation for BM25** — why character-level or jieba tokenisation is
   necessary (Chinese has no whitespace word boundaries); impact on BM25 recall vs
   Western text; practical recommendation.
5. **Hybrid at scale** — latency profile of parallel BM25 + FAISS vs sequential;
   candidate-list size trade-offs (top-50 vs top-100 vs top-200 before fusion);
   industry deployments (OpenSearch, Elasticsearch, Weaviate hybrid search).
6. **Evaluation methodology for hybrid systems** — why NDCG@10 is appropriate; when
   MRR or Recall@k is a better signal; statistical significance testing for small
   eval sets.

### Acceptance Criteria
1. `research/hybrid_rrf_best_practices.md` exists and is valid Markdown.
2. All six sections are present.
3. At least one concrete model recommendation for Chinese ecommerce is made with rationale.
4. At least one source URL is cited per section.
5. Document is ≥ 800 words and ≤ 3,000 words.
6. Cites the Cormack et al. (2009) RRF paper and at least one 2024+ source.

### Parallelism
**No local dependencies.** Can start immediately and run **in parallel with all other agents**.

---

## Agent 9 — `landing-page-day3`

### Task
Update the landing page to add a Day 3 section describing the hybrid RRF architecture,
display the three-way NDCG comparison, link to the new Mandarin search tools, and embed
key findings from the hybrid research document.

### Reads
- `frontend/search-ui/index.html` — confirm link path (read-only).
- `frontend/inspector-ui/index.html` — confirm link path (read-only).
- `evals/threeway_results.json` — loaded via `fetch` at runtime for score callout.
- `research/hybrid_rrf_best_practices.md` — extract the key model recommendation (read-only).
- `frontend/landing/index.html` — existing landing page (modify in place).

### Produces
- `frontend/landing/index.html` — updated.

### Page Changes Required

| Section | Change |
|---|---|
| Day 1 + Day 2 sections | Keep existing content unchanged and clearly labelled. |
| Day 3 header | Add new "Day 3 — Hybrid Retrieval" section below Day 2. |
| Architecture diagram | Add Day 3 row: Mandarin Dataset → [BM25 ∥ Bi-Encoder] → RRF Fusion → FastAPI :8003 → UIs. |
| Score comparison callout | Fetch `../evals/threeway_results.json`. Display four scores: "Day 1 BM25 (EN): 0.9456 \| BM25 (ZH): X.XX \| Dense (ZH): X.XX \| Hybrid (ZH): X.XX". |
| RRF formula card | Display formula `score(d) = 1/(60+rank_bm25) + 1/(60+rank_dense)` in a monospaced callout box. |
| Research highlight | One-paragraph summary of the key finding from `research/hybrid_rrf_best_practices.md` with a link to the file. |
| Tech stack | Add to existing list: `asyncio` (parallel retrieval), `rrf.py` (custom fusion). |
| Footer | Keep "Built with Claude Code"; add "Day 3 complete". |

### Link Targets (all must work as relative paths from `frontend/landing/`)
| Element | Links to |
|---|---|
| Search UI card | `../search-ui/index.html` |
| Inspector UI card | `../inspector-ui/index.html` |
| Eval Results card | `../../evals/threeway_results.json` |
| Research document | `../../research/hybrid_rrf_best_practices.md` |

### Acceptance Criteria
1. `frontend/landing/index.html` opens in a browser without console errors.
2. Day 1 and Day 2 sections are preserved and clearly labelled.
3. Score comparison callout shows all four NDCG scores when `threeway_results.json` exists.
4. Score comparison callout shows "Score pending" gracefully when the file is absent.
5. RRF formula card is visible in the Day 3 section.
6. All four link targets are present and use the correct relative paths.
7. Page is responsive at 375 px (mobile) and 1280 px (desktop).

### Parallelism
Must wait for **Agents 6, 7, and 8** (needs eval results and research document).

---

## Summary Table

| Agent | Task | Reads | Writes | Waits For | Parallel With |
|---|---|---|---|---|---|
| 2 | Mandarin data | `products_korean.json` (ref) | `data/products_zh.json` | — | Agent 8 |
| 3 | Hybrid backend | `products_zh.json`, `server.py` (ref), `server_biencoder.py` (ref) | `hybrid_server.py`, `rrf.py`, `requirements.txt` | Agent 2 | — |
| 4 | Search UI hybrid | `hybrid_server.py` (ref), `search-ui/*` | updated `search-ui/*` | Agent 3 | Agents 5, 6 |
| 5 | Mandarin i-search | `hybrid_server.py` (ref), `products_zh.json` | `intelligent_search/parser_zh.py`, `server_zh.py` | Agent 3 | Agents 4, 6 |
| 6 | Three-way eval | `products_zh.json`, existing evals | `queries_zh.json`, `judgments_zh.json`, `threeway_results.json`, updated `grade.py` | Agent 3 | Agents 4, 5 |
| 7 | Inspector UI three-way | `hybrid_server.py` (ref), `products_zh.json`, `threeway_results.json`, `inspector-ui/*` | updated `inspector-ui/*` | Agents 3, 6 | — |
| 8 | Hybrid RRF research | web + `best_practices.md` (ref) | `research/hybrid_rrf_best_practices.md` | — | Agents 2–7 |
| 9 | Landing page Day 3 | `threeway_results.json`, `hybrid_rrf_best_practices.md`, `landing/index.html` | updated `landing/index.html` | Agents 6, 7, 8 | — |

---

## Key Design Decisions

### Why RRF over score normalisation?
RRF is rank-based and therefore score-scale agnostic: BM25 scores (typically 0–20+) and
cosine similarity scores (0–1) are on incompatible scales. Normalising them requires
knowing the global score distribution at query time, which is expensive and corpus-dependent.
RRF sidesteps this entirely — it only looks at rank order, not magnitude. The research
literature (Cormack et al. 2009; OpenSearch 2024) confirms RRF as the zero-shot default
before investing in learned weights.

### Why `k=60`?
The damping constant `k=60` prevents a rank-1 result from dominating the fusion score
(1/(60+1) ≈ 0.016) while still rewarding high ranks. Lower `k` (e.g., `k=10`) gives
more weight to top results — useful when retrieval precision is already high. `k=60` is
the most-cited default across the RRF literature and production deployments.

### Why top-100 from each algorithm before fusion?
RRF fusion can only consider products both algorithms surfaced. Taking top-100 (not
top-20) gives RRF enough overlap to work with, especially for tail queries where BM25
and dense have low intersection in top-10. Products ranked 21–100 by one retriever but
top-5 by the other will be appropriately rescued by RRF. At 5,000 products, fetching
100 is negligible cost.

### Why asyncio for parallel retrieval?
BM25 and FAISS queries are CPU-bound but brief (~1–5 ms each at 5K scale). Running them
sequentially wastes wall-clock time; `asyncio.gather` with `asyncio.to_thread` runs both
in the thread-pool concurrently, so hybrid latency ≈ max(BM25, dense) ≈ single-algorithm
latency, not 2×. This pattern also scales cleanly to more retrievers in future days.

### Why the same bi-encoder model as Day 2?
Using `paraphrase-multilingual-MiniLM-L12-v2` for both Day 2 (Korean) and Day 3
(Mandarin) keeps the dense component constant. The three-way eval therefore isolates
the effect of **RRF fusion** rather than confounding it with a model upgrade. If hybrid
beats dense-only with the same model, that is clean evidence that BM25 contributes
orthogonal signal. Agent 8's research section covers better Chinese-specific models
(e.g., `BAAI/bge-base-zh-v1.5`) for a future upgrade.

### Currency
Day 3 uses CNY (Chinese Yuan/RMB) throughout. The UI formats prices as `¥XX` (or
`¥X,XXX` for thousands). Note that `¥` is the symbol for both Japanese Yen and
Chinese Yuan; context (CNY in metadata) disambiguates.
