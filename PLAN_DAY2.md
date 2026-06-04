# Ecommerce Search System — Day 2: Bi-Encoder Upgrade Plan

## What Day 1 Built

| Artifact | Path | Status |
|---|---|---|
| English product dataset | `data/products.json` | 5,000 records |
| BM25 FastAPI backend | `backend/server.py` | Running at `:8000` |
| Search UI | `frontend/search-ui/index.html` | Static SPA |
| Eval harness | `evals/grade.py` | NDCG@10 scorer |
| English eval results | `evals/ndcg_results.json` | **mean NDCG@10 = 0.9456** (baseline) |
| Inspector UI | `frontend/inspector-ui/index.html` | Charts + BM25 diff view |
| Landing page | `frontend/landing/index.html` | Project overview |

## Day 2 Goal

Replace the BM25 retrieval backend with a **bi-encoder + FAISS** dense retrieval system
operating on a Korean-language product dataset. Measure the quality difference between
the two approaches and surface it in all UIs.

---

## Day 2 File Layout

```
coupang-search/
├── data/
│   ├── products.json              # Day 1: English (untouched)
│   └── products_ko.json           # Day 2: Korean — written by Agent 2
├── backend/
│   ├── server.py                  # Day 1: BM25 — modified by Agent 3
│   ├── dense_index.py             # Day 2: new — written by Agent 3
│   └── requirements.txt           # updated by Agent 3
├── evals/
│   ├── queries.json               # Day 1: English queries (untouched)
│   ├── judgments.json             # Day 1: English judgments (untouched)
│   ├── ndcg_results.json          # Day 1: BM25 baseline = 0.9456 (untouched)
│   ├── queries_ko.json            # Day 2: Korean queries — written by Agent 6
│   ├── judgments_ko.json          # Day 2: Korean judgments — written by Agent 6
│   ├── grade.py                   # updated by Agent 6 (dual-mode support)
│   └── comparison_results.json    # Day 2: BM25 vs dense — written by Agent 6
├── frontend/
│   ├── search-ui/
│   │   ├── index.html             # updated by Agent 4
│   │   ├── app.js                 # updated by Agent 4
│   │   └── styles.css             # updated by Agent 4
│   ├── inspector-ui/
│   │   ├── index.html             # updated by Agent 7
│   │   ├── app.js                 # updated by Agent 7
│   │   └── styles.css             # updated by Agent 7
│   └── landing/
│       └── index.html             # updated by Agent 9
├── intelligent_search/            # new package — Agent 5
│   ├── __init__.py
│   ├── parser.py
│   ├── server.py
│   └── requirements.txt
└── research/
    └── biencoder_best_practices.md  # Agent 8
```

---

## Execution Order & Parallelism

```
Agent 8 (research) ──────────────────────────────────────────────────────────────────┐
                                                                                      │
Agent 2 (Korean data)                                                                 │
    └── Agent 3 (bi-encoder backend)                                                  │
            ├── Agent 4 (Search UI scores)   ─── parallel ──┐                        │
            ├── Agent 5 (Korean i-search)    ─── parallel ──┤                        │
            └── Agent 6 (eval comparison)    ─── parallel ──┤                        │
                        └── Agent 7 (Inspector UI update) ──┘                        │
                                    └── Agent 9 (landing page) ◄─────────────────────┘
```

**Wave 1** (immediate, parallel): Agents 2 and 8  
**Wave 2** (after Agent 2): Agent 3  
**Wave 3** (after Agent 3, parallel): Agents 4, 5, 6  
**Wave 4** (after Agents 3 + 6): Agent 7  
**Wave 5** (after Agents 6 + 7 + 8): Agent 9

---

## Agent 2 — `korean-data-prep`

### Task
Generate 5,000 synthetic Korean ecommerce product records and write them to
`data/products_ko.json`. Fields mirror the Day 1 schema but with Korean-language
`name` and `description` fields and Korean brand names where appropriate.

### Reads
- Nothing. All data is generated programmatically.
- Reference Day 1 schema: `data/products.json` (read-only, for field structure only).

### Produces
- `data/products_ko.json` — JSON array of 5,000 objects.

### Record Schema
```json
{
  "id":           "string   — unique, e.g. ko_00001",
  "name":         "string   — Korean product title, 4–12 words (한국어)",
  "description":  "string   — 2–4 Korean sentences of searchable text",
  "category":     "string   — one of: electronics | fashion | home_goods | sports | beauty",
  "subcategory":  "string   — Korean subcategory, e.g. 스마트폰, 러닝화, 소파",
  "brand":        "string   — mix of Korean brands (삼성, LG, 아모레퍼시픽, 코오롱 …) and international brands",
  "price":        "number   — KRW (Korean Won), integer",
  "tags":         "string[] — 3–8 relevant Korean keywords",
  "rating":       "number   — 1.0–5.0, one decimal place",
  "review_count": "integer  — 0–50000",
  "in_stock":     "boolean"
}
```

### Distribution Requirements
| Category     | Count | Price range (KRW) |
|---|---|---|
| electronics  | 1,000 | 9,900 – 1,999,000 |
| fashion      | 1,000 | 4,900 – 499,000   |
| home_goods   | 1,000 | 9,900 – 899,000   |
| sports       | 1,000 | 7,900 – 599,000   |
| beauty       | 1,000 | 3,900 – 249,000   |

### Acceptance Criteria
1. `data/products_ko.json` exists and is valid JSON.
2. `len(products_ko) == 5000`.
3. Each of the five categories contains exactly 1,000 records.
4. Every record has all required fields; no null values.
5. `id` values are unique and follow the `ko_NNNNN` pattern.
6. `name` and `description` fields contain Korean text (Unicode range U+AC00–U+D7A3 present).
7. Price, rating, and review_count are within stated ranges.
8. `tags` array overlaps semantically with words in `name` and `description`.

### Parallelism
Can start immediately. Run **in parallel with Agent 8**.

---

## Agent 3 — `dense-backend`

### Task
Extend `backend/server.py` to support **bi-encoder dense retrieval** over the Korean
dataset alongside the existing BM25 path. Build a FAISS index from
`data/products_ko.json` using `sentence-transformers`. The BM25 path must remain
intact for comparison purposes.

### Reads
- `data/products_ko.json` — the Korean corpus to index.
- `data/products.json` — kept loaded for backward-compatible English BM25 queries.
- `backend/server.py` — existing BM25 implementation (modify in place).
- `backend/requirements.txt` — existing dependencies (extend, do not replace).

### Produces
- `backend/dense_index.py` — new module: builds and queries the FAISS index.
- `backend/server.py` — modified to add `?mode=` parameter and Korean dataset endpoints.
- `backend/requirements.txt` — add `sentence-transformers>=2.7`, `faiss-cpu>=1.8`.

### Model
Use `paraphrase-multilingual-MiniLM-L12-v2` from `sentence-transformers`.
This model supports Korean out of the box, is ~120 MB, and produces 384-dim embeddings.
Embed at startup; store the FAISS `IndexFlatIP` index in memory (L2-normalise all
vectors before indexing so inner product equals cosine similarity).

### API Changes to `backend/server.py`

#### `GET /search` — add `mode` parameter
| New param | Type   | Default | Description |
|---|---|---|---|
| `mode`    | string | `bm25`  | `bm25` or `dense` |
| `dataset` | string | `en`    | `en` (English) or `ko` (Korean) |

Response shape extended — the result objects gain an `embedding_score` field:
```json
{
  "query": "string",
  "mode": "dense",
  "dataset": "ko",
  "total": 42,
  "page": 1,
  "limit": 20,
  "results": [
    {
      "id": "ko_00042",
      "name": "...",
      "category": "electronics",
      "price": 199000,
      "rating": 4.3,
      "brand": "...",
      "bm25_score": 7.42,
      "embedding_score": 0.871,
      "tags": ["..."]
    }
  ]
}
```
- In `mode=bm25`: `embedding_score` is `null`; `bm25_score` is populated.
- In `mode=dense`: `bm25_score` is `null`; `embedding_score` is the cosine similarity (0–1).

#### `GET /health` — updated response
```json
{ "status": "ok", "product_count_en": 5000, "product_count_ko": 5000, "dense_index": "loaded" }
```

All existing Day 1 endpoints (`/categories`, `/products/{id}`) continue to work unchanged
when using `dataset=en` (default).

### Acceptance Criteria
1. Server starts: `uvicorn backend.server:app --port 8000`.
2. `GET /health` returns `dense_index: "loaded"` and both product counts.
3. `GET /search?q=무선+이어폰&dataset=ko&mode=dense` returns results with `embedding_score > 0`.
4. `GET /search?q=wireless+headphones&dataset=en&mode=bm25` returns Day 1-compatible results with `bm25_score > 0`.
5. `GET /search?q=립스틱&dataset=ko&mode=bm25` and `mode=dense` return different rank orderings (they use different retrieval methods).
6. Pagination works on both modes.
7. FAISS index is built once at startup; query latency ≤ 200 ms for top-20 results.

### Parallelism
Must wait for **Agent 2** to complete (`data/products_ko.json` must exist).

---

## Agent 4 — `search-ui-scores`

### Task
Update the Search UI to: (1) add a **BM25 / Dense toggle** in the search controls,
(2) display `embedding_score` on result cards when in dense mode, (3) point to the
Korean dataset by default.

### Reads
- `backend/server.py` — understand the updated `?mode=` and `?dataset=` API (read only).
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
| Mode toggle | Add a two-option toggle: "BM25" / "Dense" (default: Dense). Sends `mode=bm25` or `mode=dense` to backend. |
| Dataset selector | Add a dropdown: "Korean (Day 2)" / "English (Day 1)" — sends `dataset=ko` or `dataset=en`. Default: Korean. |
| Result card | In dense mode, show `embedding_score` as a percentage similarity badge (e.g. "87% match"). In BM25 mode, show the existing `bm25_score`. |
| Score badge colour | Cosine ≥ 0.75 → green; 0.50–0.75 → amber; < 0.50 → grey. |
| Page title / header | Update to reflect "Day 2 — Dense Retrieval". |
| API_BASE constant | Keep at top of `app.js`; add `DEFAULT_MODE = 'dense'` and `DEFAULT_DATASET = 'ko'` constants alongside it. |

### Acceptance Criteria
1. Opening `frontend/search-ui/index.html` (backend running) loads without console errors.
2. Searching "무선 이어폰" in Dense mode returns Korean products with similarity badges.
3. Switching to BM25 mode and re-searching returns the same query with `bm25_score` badges.
4. Switching dataset to "English" and searching "wireless headphones" returns English products.
5. Score badge colour changes at 0.75 and 0.50 thresholds.
6. With backend stopped, the error-state message renders instead of crashing.

### Parallelism
Must wait for **Agent 3**. Can run **in parallel with Agents 5 and 6**.

---

## Agent 5 — `intelligent-search-ko`

### Task
Build a Korean-aware intelligent search sidecar service that parses natural-language
Korean queries into structured parameters, then proxies to the bi-encoder backend.
Must be startable with `uvicorn intelligent_search.server:app --port 8001`.

### Reads
- `backend/server.py` — understand the updated `/search` API shape (read only).
- `data/products_ko.json` — derive valid category names, price ranges, and representative
  subcategories for prompt context (read only).

### Produces
- `intelligent_search/__init__.py`
- `intelligent_search/parser.py`
- `intelligent_search/server.py`
- `intelligent_search/requirements.txt` — must include `fastapi`, `uvicorn`, `anthropic`.

### Parser Logic (`parser.py`)
Use Claude API (`claude-haiku-4-5-20251001`) to extract structure from Korean free-text queries.

Input: raw Korean query string  
Output:
```json
{
  "q":         "cleaned keyword query (price/budget words removed)",
  "category":  "one of the five valid categories or null",
  "min_price": "number (KRW) or null",
  "max_price": "number (KRW) or null",
  "mode":      "dense"
}
```

Example mappings the parser must handle:
| Korean input | Expected output |
|---|---|
| `5만원 이하 런닝화` | `{q:"런닝화", category:"sports", max_price:50000}` |
| `10만원에서 20만원 사이 스킨케어` | `{q:"스킨케어", category:"beauty", min_price:100000, max_price:200000}` |
| `4K TV` | `{q:"4K TV", category:"electronics"}` |
| `저렴한 요가매트` | `{q:"요가매트", category:"sports", max_price:30000}` |
| `블루 데님 자켓` | `{q:"블루 데님 자켓", category:"fashion"}` |

### API Contract (`server.py`)

#### `GET /parse?q=<raw_query>`
Returns the parsed parameter object (does not call backend).

#### `GET /smart-search?q=<raw_query>&page=1&limit=20`
1. Calls `/parse` internally.
2. Forwards parsed params (including `mode=dense&dataset=ko`) to `http://localhost:8000/search`.
3. Returns backend response augmented with `parsed_query` field.

### Acceptance Criteria
1. Server starts: `uvicorn intelligent_search.server:app --port 8001`.
2. `GET /parse?q=5만원+이하+블루투스+이어폰` returns `category: "electronics"` and `max_price: 50000`.
3. `GET /parse?q=요가매트` returns `category: "sports"`.
4. `GET /smart-search?q=저렴한+마스카라` returns only beauty products with relevant items.
5. If the Claude API call fails, service falls back to passing the raw query unchanged (no 500 error).
6. `ANTHROPIC_API_KEY` is read from environment; never hardcoded.
7. Parser prompt is written in both Korean and English so Claude understands the instruction regardless of input language.

### Parallelism
Must wait for **Agent 3**. Can run **in parallel with Agents 4 and 6**.

---

## Agent 6 — `eval-comparison`

### Task
Create a Korean golden eval dataset and extend `evals/grade.py` to run NDCG@10
against **both** BM25 and dense backends simultaneously, producing a side-by-side
comparison report.

### Reads
- `data/products_ko.json` — select realistic Korean queries and identify ground-truth
  relevant products.
- `evals/queries.json` + `evals/judgments.json` — Day 1 English eval for reference
  structure (read only; do not modify).
- `evals/ndcg_results.json` — Day 1 BM25 baseline score `0.9456` (read only).
- `evals/grade.py` — existing scorer to extend (modify in place).

### Produces
- `evals/queries_ko.json` — 60 Korean queries with tier labels (head/torso/tail).
- `evals/judgments_ko.json` — relevance judgements for the Korean queries.
- `evals/grade.py` — updated to support `--mode bm25|dense|both`.
- `evals/comparison_results.json` — final output with both scores.

### Korean Query Dataset (`queries_ko.json` + `judgments_ko.json`)

Exactly 60 queries (12 per category, 4 head / 4 torso / 4 tail each), matching the
structure of Day 1's English eval:

```json
// queries_ko.json
[
  { "id": "e01", "query": "헤드폰",        "category": "Electronics", "tier": "head" },
  { "id": "e02", "query": "노트북",        "category": "Electronics", "tier": "head" },
  ...
]

// judgments_ko.json
[
  { "id": "e01", "grades": { "ko_00012": 3, "ko_00034": 3, ... } },
  ...
]
```

Relevance scale: 3 = highly relevant, 2 = relevant, 1 = marginal.  
Each query must have ≥ 5 and ≤ 15 graded product IDs.  
All product IDs must exist in `data/products_ko.json`.

### Updated Scoring Script (`grade.py`)

New usage:
```
python evals/grade.py --backend http://localhost:8000 --mode bm25
python evals/grade.py --backend http://localhost:8000 --mode dense
python evals/grade.py --backend http://localhost:8000 --mode both
```

`--mode both` calls the backend twice per query (once each mode) and writes a combined report.

### Output Schema (`comparison_results.json`)
```json
{
  "evaluated_at": "2026-06-03T...",
  "backend": "http://localhost:8000",
  "dataset": "ko",
  "day1_bm25_en_baseline": 0.9456,
  "bm25_ko": {
    "mean_ndcg_at_10": 0.XX,
    "by_category": { "Electronics": 0.XX, ... },
    "by_tier": { "head": 0.XX, "torso": 0.XX, "tail": 0.XX }
  },
  "dense_ko": {
    "mean_ndcg_at_10": 0.XX,
    "by_category": { "Electronics": 0.XX, ... },
    "by_tier": { "head": 0.XX, "torso": 0.XX, "tail": 0.XX }
  },
  "delta": {
    "mean_ndcg_at_10": 0.XX,
    "comment": "dense improved over bm25 by X.X pp"
  },
  "per_query": [
    {
      "id": "e01",
      "query": "헤드폰",
      "bm25_ndcg": 0.XX,
      "dense_ndcg": 0.XX
    }
  ]
}
```

### Acceptance Criteria
1. `evals/queries_ko.json` contains exactly 60 queries; all product IDs in judgements exist in `data/products_ko.json`.
2. Distribution: exactly 12 queries per category, 4 per tier.
3. `python evals/grade.py --backend http://localhost:8000 --mode both` completes without error (backend must be running with Korean data indexed).
4. `evals/comparison_results.json` is written with both `bm25_ko.mean_ndcg_at_10` and `dense_ko.mean_ndcg_at_10` as floats between 0 and 1.
5. Per-query scores included for all 60 queries.
6. `delta.mean_ndcg_at_10` equals `dense_ko.mean_ndcg_at_10 − bm25_ko.mean_ndcg_at_10`.
7. Dense NDCG@10 on Korean data ≥ 0.40 (bi-encoder produces a meaningful signal on Korean text).

### Parallelism
Must wait for **Agent 3** (backend must be running for scoring).  
Can run **in parallel with Agents 4 and 5**.

---

## Agent 7 — `inspector-ui-update`

### Task
Upgrade the Inspector UI to: (1) show Korean dataset distribution statistics on Tab 1,
(2) replace the BM25-only Tab 2 with a three-column bi-encoder vs BM25 comparison view,
(3) add a new Tab 3 showing the comparison eval chart from `evals/comparison_results.json`.

### Reads
- `backend/server.py` — understand the updated API (read only).
- `data/products_ko.json` — loaded via `fetch` at runtime for Tab 1 charts.
- `evals/comparison_results.json` — loaded via `fetch` at runtime for Tab 3.
- `frontend/inspector-ui/index.html` — existing UI (modify in place).
- `frontend/inspector-ui/app.js` — existing JS (modify in place).
- `frontend/inspector-ui/styles.css` — existing styles (modify in place).

### Produces
- `frontend/inspector-ui/index.html` — updated.
- `frontend/inspector-ui/app.js` — updated.
- `frontend/inspector-ui/styles.css` — updated.

### UI Changes

#### Tab 1 — Dataset Distribution (updated)
Add a dataset toggle: "English (Day 1)" / "Korean (Day 2)". Switching rerenders all
five charts from the selected dataset file. Korean tab loads `data/products_ko.json`.

#### Tab 2 — Retrieval Comparison (replaces BM25 Inspector)
- Query input, category filter, Run button.
- **Three** result columns side by side:
  - Left: top 10 BM25 results (`mode=bm25&dataset=ko`) with `bm25_score`.
  - Centre: top 10 Dense results (`mode=dense&dataset=ko`) with `embedding_score`.
  - Right: top 10 by `rating` descending (same filter set, no retrieval scoring).
- Each row: rank, product name, category, price (₩ formatted), score, rating.
- Diff highlight: rows where BM25 rank and Dense rank differ by > 3 positions are
  highlighted in amber. Rows that appear in one column but not the other are highlighted
  in red.

#### Tab 3 — Eval Comparison (new)
- Loads `evals/comparison_results.json` via `fetch('../evals/comparison_results.json')`.
- Top banner: "Day 1 BM25 (EN): X.XX | BM25 (KO): X.XX | Dense (KO): X.XX | Δ: ±X.XX pp".
- Bar chart: per-category NDCG comparison (BM25 vs Dense, side-by-side bars).
- Scatter plot: per-query BM25 score (x-axis) vs Dense score (y-axis); dots above the
  diagonal line benefited from dense retrieval.
- If `comparison_results.json` is not yet present, show "Eval pending" placeholder.

### Acceptance Criteria
1. Opens in browser without console errors.
2. Tab 1: dataset toggle switches charts from English to Korean data; category totals still sum to 5,000.
3. Tab 2: three-column comparison renders with results when backend is running; amber highlights appear when rank difference > 3.
4. Tab 2: with backend stopped, shows a warning banner rather than crashing.
5. Tab 3: banner, bar chart, and scatter plot render when `comparison_results.json` is present.
6. Tab 3: "Eval pending" renders gracefully when `comparison_results.json` is absent.

### Parallelism
Must wait for **Agents 3 and 6** (needs updated backend and `comparison_results.json`).

---

## Agent 8 — `biencoder-research`

### Task
Research and document best practices for deploying bi-encoder dense retrieval in a
Korean-language ecommerce context. Produce a concise reference document.

### Reads
- Web sources only (no local file dependencies).

### Produces
- `research/biencoder_best_practices.md`

### Document Sections Required
1. **Model selection** — comparison of multilingual vs Korean-specific models
   (`paraphrase-multilingual-MiniLM-L12-v2`, `jhgan/ko-sroberta-multitask`,
   `snunlp/KR-ELECTRA-discriminator`, `BAAI/bge-m3`); trade-offs on size, speed, and
   Korean ecommerce quality.
2. **FAISS index types** — when to use `IndexFlatIP` vs `IndexHNSWFlat` vs `IndexIVFFlat`;
   thresholds where each makes sense for corpus size.
3. **Hybrid retrieval** — how to combine BM25 and dense scores (RRF, linear interpolation,
   learned weights); when hybrid beats either alone.
4. **Korean-specific preprocessing** — whether tokenisation (MeCab, Kiwi, Kkma) helps
   before encoding; common pitfalls (spacing errors, jamo decomposition).
5. **Fine-tuning** — how to create training pairs from ecommerce click/purchase logs;
   contrastive vs knowledge-distillation approaches; data requirements.
6. **Production considerations** — index size estimates for 1M / 10M products;
   update strategy for new products; approximate vs exact search latency benchmarks.

### Acceptance Criteria
1. `research/biencoder_best_practices.md` exists and is valid Markdown.
2. All six sections are present.
3. At least one concrete model recommendation is made with rationale.
4. At least one source URL is cited per section.
5. Document is ≥ 800 words and ≤ 3,000 words.

### Parallelism
**No local dependencies.** Can start immediately and run in parallel with **all other agents**.

---

## Agent 9 — `landing-page-day2`

### Task
Update the landing page to reflect the Day 2 architecture: add a Day 2 section,
show the bi-encoder vs BM25 score comparison, link to the new intelligent search
sidecar, and embed the key findings from the research document.

### Reads
- `frontend/search-ui/index.html` — confirm path to link to (read only).
- `frontend/inspector-ui/index.html` — confirm path to link to (read only).
- `evals/comparison_results.json` — loaded via `fetch` at runtime for the score callout.
- `research/biencoder_best_practices.md` — extract the model recommendation (read only).
- `frontend/landing/index.html` — existing landing page (modify in place).

### Produces
- `frontend/landing/index.html` — updated.

### Page Changes Required

| Section | Change |
|---|---|
| Day 1 section | Keep existing Day 1 content unchanged in a clearly labelled "Day 1" section. |
| Day 2 header | Add new "Day 2 — Dense Retrieval" section below Day 1. |
| Architecture diagram | Update text/SVG diagram to show: Korean Dataset → Bi-Encoder (sentence-transformers) → FAISS → FastAPI → UIs. |
| Score comparison callout | Fetch `../evals/comparison_results.json`. Display three scores side by side: "Day 1 BM25 (EN): 0.9456 | BM25 (KO): X.XX | Dense (KO): X.XX". |
| Model card | Short callout box: model name `paraphrase-multilingual-MiniLM-L12-v2`, embedding dim 384, index type `IndexFlatIP`. |
| Research highlight | One-paragraph summary of the key finding from `research/biencoder_best_practices.md` with a link to the file. |
| Tech stack | Add to existing list: `sentence-transformers`, `faiss-cpu`. |
| Footer | Keep "Built with Claude Code"; optionally add "Day 2 complete". |

### Link Targets (all must work as relative paths)
| Element | Links to |
|---|---|
| Search UI card | `../search-ui/index.html` |
| Inspector UI card | `../inspector-ui/index.html` |
| Eval Results card | `../evals/comparison_results.json` |
| Research document | `../../research/biencoder_best_practices.md` |

### Acceptance Criteria
1. `frontend/landing/index.html` opens in a browser without console errors.
2. Day 1 content is preserved below the new Day 2 section.
3. Score comparison callout shows all three scores when `comparison_results.json` exists.
4. Score comparison callout shows "Score pending" gracefully when the file is absent.
5. Architecture diagram mentions "bi-encoder" and "FAISS".
6. All four link targets are present and use the correct relative paths.
7. Page is responsive at 375 px (mobile) and 1280 px (desktop).

### Parallelism
Must wait for **Agents 6, 7, and 8** (needs eval results and research document).

---

## Summary Table

| Agent | Task | Reads | Writes | Waits For | Parallel With |
|---|---|---|---|---|---|
| 2 | Korean data | — | `data/products_ko.json` | — | Agent 8 |
| 3 | Bi-encoder backend | `products_ko.json`, `server.py` | `dense_index.py`, updated `server.py`, `requirements.txt` | Agent 2 | — |
| 4 | Search UI scores | updated `server.py`, `search-ui/*` | updated `search-ui/*` | Agent 3 | Agents 5, 6 |
| 5 | Korean i-search | updated `server.py`, `products_ko.json` | `intelligent_search/` package | Agent 3 | Agents 4, 6 |
| 6 | Eval comparison | `products_ko.json`, existing evals | `queries_ko.json`, `judgments_ko.json`, `comparison_results.json`, updated `grade.py` | Agent 3 | Agents 4, 5 |
| 7 | Inspector UI update | updated `server.py`, `products_ko.json`, `comparison_results.json`, `inspector-ui/*` | updated `inspector-ui/*` | Agents 3, 6 | — |
| 8 | Research | web only | `research/biencoder_best_practices.md` | — | Agents 2–7 |
| 9 | Landing page | `comparison_results.json`, `biencoder_best_practices.md`, `landing/index.html` | updated `landing/index.html` | Agents 6, 7, 8 | — |

---

## Key Design Decisions

### Why `paraphrase-multilingual-MiniLM-L12-v2`?
It is the default recommendation for new Korean ecommerce deployments because: (a) it
ships in `sentence-transformers` with no additional install steps, (b) 384-dim vectors
keep FAISS memory under 8 MB for 5,000 products, (c) it has broad coverage of Korean
ecommerce vocabulary without needing domain fine-tuning for a demo corpus.

### Why keep BM25 alongside dense?
The Day 1 BM25 baseline on **English** data scored 0.9456 NDCG@10. BM25's effectiveness
drops significantly on Korean because its tokeniser splits on non-alphanumeric characters,
which misses Korean morphology. Keeping both lets the eval comparison directly demonstrate
where and why dense retrieval wins on the Korean corpus.

### Why `IndexFlatIP` (not HNSW or IVF)?
At 5,000 products the entire FAISS index fits in < 10 MB and exact search completes in
< 1 ms. Approximate methods (HNSW, IVF) trade recall for speed — unnecessary at this
scale. Agent 8's research section covers when to switch.

### Currency Change
Day 2 uses KRW (Korean Won) throughout because the dataset represents a Korean market
(Coupang is a Korean company). The UI should format prices as `₩XX,XXX` rather than `$XX.XX`.
