# Ecommerce Search System — Agent Build Plan

## Project Layout

```
coupang-search/
├── data/
│   ├── products.json          # 5,000 product records (data-prep output)
│   └── golden_dataset.json    # eval queries + relevance judgements (eval input)
├── backend/
│   ├── main.py                # FastAPI app (search-backend output)
│   ├── bm25_index.py          # BM25 index builder/searcher
│   └── requirements.txt
├── search-ui/
│   ├── index.html
│   ├── app.js
│   └── styles.css
├── intelligent-search/
│   ├── parser.py              # NL query parser
│   ├── server.py              # FastAPI sidecar at :8001
│   └── requirements.txt
├── eval/
│   ├── golden_dataset.json    # 50 queries with graded relevance
│   ├── run_eval.py            # NDCG@10 scoring script
│   └── results.json           # eval output
├── inspector-ui/
│   ├── index.html
│   ├── app.js
│   └── styles.css
└── landing-page/
    └── index.html
```

---

## Agent 1 — `data-prep`

### Task
Generate 5,000 synthetic English product records spread across five categories and write them to `data/products.json`.

### Reads
- Nothing. All data is generated programmatically.

### Produces
`data/products.json` — a JSON array of 5,000 objects.

### Record Schema
```json
{
  "id":           "string   — unique, e.g. prod_00001",
  "name":         "string   — product title, 4–12 words",
  "description":  "string   — 2–4 sentences of searchable text",
  "category":     "string   — one of: electronics | fashion | home_goods | sports | beauty",
  "subcategory":  "string   — e.g. smartphones, running_shoes, sofas",
  "brand":        "string   — realistic brand name",
  "price":        "number   — USD, two decimal places",
  "tags":         "string[] — 3–8 relevant keywords",
  "rating":       "number   — 1.0–5.0, one decimal place",
  "review_count": "integer  — 0–5000",
  "in_stock":     "boolean"
}
```

### Distribution Requirements
| Category     | Count | Price range (USD) |
|--------------|-------|-------------------|
| electronics  | 1,000 | 9.99 – 1,999.99   |
| fashion      | 1,000 | 4.99 – 499.99     |
| home_goods   | 1,000 | 9.99 – 899.99     |
| sports       | 1,000 | 7.99 – 599.99     |
| beauty       | 1,000 | 3.99 – 249.99     |

### Acceptance Criteria
1. `data/products.json` exists and is valid JSON.
2. `len(products) == 5000`.
3. Each of the five categories contains exactly 1,000 records.
4. Every record has all required fields; no null values.
5. `id` values are unique across the full dataset.
6. Price, rating, and review_count are within the stated ranges.
7. `name` and `description` fields contain varied, natural English (no repeated template strings across more than 5 records).
8. `tags` overlap meaningfully with words in `name` and `description`.

---

## Agent 2 — `search-backend`

### Task
Build a FastAPI REST API that indexes `data/products.json` with BM25 and exposes search + filter endpoints. The server must be startable with `uvicorn backend.main:app`.

### Reads
- `data/products.json`

### Produces
- `backend/main.py`
- `backend/bm25_index.py`
- `backend/requirements.txt` (must include `fastapi`, `uvicorn`, `rank-bm25`)

### API Contract

#### `GET /health`
```json
{ "status": "ok", "product_count": 5000 }
```

#### `GET /categories`
```json
["electronics", "fashion", "home_goods", "sports", "beauty"]
```

#### `GET /search`
Query parameters:
| Param       | Type   | Required | Description                          |
|-------------|--------|----------|--------------------------------------|
| `q`         | string | no       | Free-text query                      |
| `category`  | string | no       | Exact match on `category` field      |
| `min_price` | float  | no       | Inclusive lower bound on `price`     |
| `max_price` | float  | no       | Inclusive upper bound on `price`     |
| `page`      | int    | no       | 1-indexed, default 1                 |
| `limit`     | int    | no       | Results per page, default 20, max 100|

Response:
```json
{
  "query": "string",
  "total": 42,
  "page": 1,
  "limit": 20,
  "results": [
    {
      "id": "prod_00042",
      "name": "...",
      "category": "electronics",
      "price": 199.99,
      "rating": 4.3,
      "brand": "...",
      "bm25_score": 7.42,
      "tags": ["..."]
    }
  ]
}
```

BM25 corpus field: concatenate `name + " " + description + " " + tags.join(" ")` per product. Results must be sorted by `bm25_score` descending after filters are applied. If `q` is empty or absent, return all products matching filters sorted by `rating` descending.

#### `GET /products/{id}`
Return the full product record or `404`.

### Acceptance Criteria
1. Server starts without error: `uvicorn backend.main:app --port 8000`.
2. `GET /health` returns 200 with `product_count: 5000`.
3. `GET /search?q=wireless+headphones` returns results with `bm25_score > 0`, all containing headphone-related text.
4. `GET /search?category=fashion&max_price=50` returns only fashion records with `price <= 50`.
5. Pagination: `page=2&limit=5` returns the second page of 5 results (different from page 1).
6. `GET /products/prod_00001` returns the full record.
7. `GET /products/nonexistent` returns 404.
8. CORS headers allow `*` so browser UIs can call the API.

---

## Agent 3 — `search-ui`

### Task
Build a static single-page search UI that queries the BM25 backend and renders results. No build step required — must work by opening `search-ui/index.html` directly in a browser (or via a static file server).

### Reads
- `backend/main.py` — to understand the `/search` and `/categories` API shape (read only; do not modify).

### Produces
- `search-ui/index.html`
- `search-ui/app.js`
- `search-ui/styles.css`

### UI Requirements
| Element             | Behaviour                                                                 |
|---------------------|---------------------------------------------------------------------------|
| Search box          | Triggers search on Enter or button click; debounce 300 ms on keyup       |
| Category dropdown   | Populated from `GET /categories`; "All Categories" default               |
| Price range inputs  | Two number inputs: Min Price / Max Price; blank = no filter              |
| Search button       | Explicit trigger; also clears filters to defaults                        |
| Results grid        | Card per product: name, brand, category badge, price, star rating (★)   |
| Result count        | "Showing X–Y of Z results"                                               |
| Pagination          | Previous / Next buttons; disabled when at bounds                        |
| Loading state       | Spinner or "Loading…" text while fetch is in-flight                     |
| Empty state         | "No results found for '…'" message                                      |
| Error state         | "Search unavailable — is the backend running?" if fetch fails           |

Backend base URL must be configurable via a `const API_BASE` variable at the top of `app.js` (default `http://localhost:8000`).

### Acceptance Criteria
1. Opening `search-ui/index.html` in a browser (with backend running) loads without console errors.
2. Typing "bluetooth speaker" and pressing Enter returns relevant results.
3. Selecting "fashion" from the dropdown and clicking Search returns only fashion products.
4. Setting Max Price to 30 and searching returns only products with price ≤ 30.
5. Pagination controls work: clicking Next shows the next 20 results.
6. Each result card displays name, brand, category, price formatted as `$XX.XX`, and rating as filled stars.
7. With backend stopped, the UI shows the error state message instead of crashing.

---

## Agent 4 — `intelligent-search`

### Task
Build a sidecar FastAPI service that parses natural-language queries into structured search parameters, then proxies the call to the BM25 backend. It must be startable with `uvicorn intelligent_search.server:app --port 8001`.

### Reads
- `backend/main.py` — to understand the `/search` API shape (read only).
- `data/products.json` — to derive valid category names and representative price ranges for prompt context.

### Produces
- `intelligent_search/__init__.py`
- `intelligent_search/parser.py`
- `intelligent_search/server.py`
- `intelligent_search/requirements.txt` (must include `fastapi`, `uvicorn`, `anthropic`)

### Parser Logic (`parser.py`)
Use the Claude API (model: `claude-haiku-4-5-20251001`) to extract a structured object from a free-text query.

Input: raw query string  
Output:
```json
{
  "q":         "cleaned keyword query string (price/budget words removed)",
  "category":  "one of the five valid categories or null",
  "min_price": "number or null",
  "max_price": "number or null"
}
```

Example mappings the parser must handle:
| Natural language input                              | Expected output                                                  |
|-----------------------------------------------------|------------------------------------------------------------------|
| `cheap running shoes under $50`                     | `{q:"running shoes", category:"sports", max_price:50}`          |
| `luxury skincare products between $100 and $200`    | `{q:"skincare", category:"beauty", min_price:100, max_price:200}`|
| `4K TV`                                             | `{q:"4K TV", category:"electronics"}`                           |
| `affordable yoga mat`                               | `{q:"yoga mat", category:"sports", max_price:40}`               |
| `blue denim jacket`                                 | `{q:"blue denim jacket", category:"fashion"}`                   |

### API Contract (`server.py`)

#### `GET /parse?q=<raw_query>`
Returns the parsed parameter object (does not call backend).
```json
{ "q": "running shoes", "category": "sports", "min_price": null, "max_price": 50 }
```

#### `GET /smart-search?q=<raw_query>&page=1&limit=20`
1. Calls `/parse` internally.
2. Forwards parsed params to `http://localhost:8000/search`.
3. Returns the backend response augmented with a `parsed_query` field:
```json
{
  "parsed_query": { "q": "running shoes", "category": "sports", "max_price": 50 },
  "query": "running shoes",
  "total": 18,
  "page": 1,
  "limit": 20,
  "results": [...]
}
```

### Acceptance Criteria
1. Server starts: `uvicorn intelligent_search.server:app --port 8001`.
2. `GET /parse?q=cheap+bluetooth+headphones+under+$80` returns `category: "electronics"` and `max_price: 80`.
3. `GET /parse?q=yoga+mat` returns `category: "sports"`.
4. `GET /smart-search?q=luxury+face+cream+under+$150` returns only beauty products with `price <= 150`.
5. If the Claude API call fails, the service falls back to passing the raw query unchanged (no 500 error).
6. `ANTHROPIC_API_KEY` is read from environment; never hardcoded.

---

## Agent 5 — `eval`

### Task
Create a golden evaluation dataset and a scoring script that measures BM25 retrieval quality using NDCG@10.

### Reads
- `data/products.json` — to select realistic queries and identify ground-truth relevant products.

### Produces
- `eval/golden_dataset.json` — 50 queries with graded relevance judgements.
- `eval/run_eval.py` — scoring script.
- `eval/results.json` — output written by `run_eval.py` after execution against the live backend.

### Golden Dataset Schema (`golden_dataset.json`)
```json
[
  {
    "query_id": "q001",
    "query":    "wireless noise cancelling headphones",
    "category_filter": null,
    "max_price_filter": null,
    "judgements": [
      { "product_id": "prod_00123", "relevance": 3 },
      { "product_id": "prod_00456", "relevance": 2 },
      { "product_id": "prod_00789", "relevance": 1 }
    ]
  }
]
```

Relevance scale: `3` = highly relevant, `2` = relevant, `1` = marginally relevant, `0` = not relevant (omit grade-0 entries).

Dataset requirements:
- Exactly 50 queries.
- At least 10 queries per category.
- At least 15 queries must include a `max_price_filter`.
- Each query must have ≥ 3 and ≤ 10 graded judgements.
- Judgements must reference `product_id` values that exist in `data/products.json`.

### Scoring Script (`run_eval.py`)
Usage: `python eval/run_eval.py --backend http://localhost:8000`

For each query in `golden_dataset.json`:
1. Call `GET /search` with `q`, `category_filter`, and `max_price_filter` params; retrieve top 10 results.
2. Build a relevance vector aligned to the returned ranking.
3. Compute NDCG@10 using the standard formula with graded relevance.
4. Aggregate mean NDCG@10 across all 50 queries.

Output written to `eval/results.json`:
```json
{
  "mean_ndcg_at_10": 0.68,
  "backend": "http://localhost:8000",
  "evaluated_at": "2026-06-01T10:00:00Z",
  "per_query": [
    {
      "query_id": "q001",
      "query": "wireless noise cancelling headphones",
      "ndcg_at_10": 0.74,
      "retrieved_ids": ["prod_00123", "prod_00456", "..."]
    }
  ]
}
```

### Acceptance Criteria
1. `eval/golden_dataset.json` is valid JSON matching the schema above.
2. All `product_id` values in judgements exist in `data/products.json`.
3. Distribution: ≥ 10 queries per category, ≥ 15 with price filters.
4. `python eval/run_eval.py --backend http://localhost:8000` completes without error (backend must be running).
5. `eval/results.json` is written with `mean_ndcg_at_10` as a float between 0 and 1.
6. Per-query NDCG scores are included for all 50 queries.
7. Mean NDCG@10 ≥ 0.30 (a meaningful signal that BM25 retrieval is working).

---

## Agent 6 — `inspector-ui`

### Task
Build a static inspector UI that visualises dataset statistics and allows side-by-side comparison of BM25 search results. No build step — must work by opening `inspector-ui/index.html` in a browser.

### Reads
- `data/products.json` — loaded directly via `fetch` at runtime.
- `backend/main.py` — to understand the `/search` API shape (read only).

### Produces
- `inspector-ui/index.html`
- `inspector-ui/app.js`
- `inspector-ui/styles.css`

### UI Requirements

#### Tab 1 — Dataset Distribution
| Chart                | Type         | Details                                                 |
|----------------------|--------------|---------------------------------------------------------|
| Category breakdown   | Bar or donut | Count per category                                      |
| Price distribution   | Histogram    | 10 equal-width buckets across full price range          |
| Rating distribution  | Bar          | Buckets: 1–2, 2–3, 3–4, 4–5                            |
| Top brands           | Horizontal bar | Top 10 brands by product count                       |
| In-stock ratio       | Donut        | In-stock vs out-of-stock                               |

All charts must include axis labels and a title.

#### Tab 2 — BM25 Inspector
- Query input box and a "Run" button.
- Optional category filter dropdown (same as search-ui).
- Two result columns rendered side by side:
  - **Left**: top 10 results with BM25 scores.
  - **Right**: top 10 results re-ranked by rating descending (same filtered set, no BM25).
- Each result row shows: rank, name, category, price, rating, bm25_score (left column only).
- A "Diff" highlight: rows where the rank differs by more than 3 positions between the two columns are highlighted.

Both tabs must be accessible without a backend (Tab 1 loads from `data/products.json` via fetch; Tab 2 shows a warning if backend is unreachable but does not crash).

Backend base URL and data file path must be configurable via `const` declarations at the top of `app.js`.

### Acceptance Criteria
1. Opening `inspector-ui/index.html` renders without console errors.
2. Tab 1 displays all five charts populated with real data from `data/products.json`.
3. Category chart totals to 5,000.
4. Tab 2: searching "running shoes" with backend running returns two ranked lists side by side.
5. Diff highlight appears on at least one row when rank difference > 3.
6. With backend stopped, Tab 1 still renders; Tab 2 shows a warning banner rather than crashing.

---

## Agent 7 — `landing-page`

### Task
Build a single static HTML landing page that introduces the project and links to all three UIs and the eval results.

### Reads
- `search-ui/index.html` — confirms the filename/path to link to.
- `inspector-ui/index.html` — confirms the filename/path to link to.
- `eval/results.json` — reads `mean_ndcg_at_10` to display inline on the page.

### Produces
- `landing-page/index.html` (self-contained; no external JS/CSS dependencies beyond a CDN font or icon set if desired)

### Page Requirements
| Section          | Content                                                                                     |
|------------------|---------------------------------------------------------------------------------------------|
| Header           | Project name "Coupang Search Demo", tagline, nav links                                     |
| Architecture     | One-paragraph description of the system; a text-based or SVG architecture diagram          |
| Cards row        | Three cards: Search UI, Inspector UI, Eval Results — each with title, 1-sentence description, and a prominent CTA button |
| Eval callout     | Banner displaying: "BM25 Mean NDCG@10: X.XX" loaded from `eval/results.json` via `fetch`  |
| Tech stack       | Bulleted list: Python / FastAPI, rank-bm25, Claude API (haiku), Vanilla JS, HTML/CSS       |
| Footer           | "Built with Claude Code"                                                                    |

### Link Targets
| Card           | Links to                      |
|----------------|-------------------------------|
| Search UI      | `../search-ui/index.html`     |
| Inspector UI   | `../inspector-ui/index.html`  |
| Eval Results   | `../eval/results.json`        |

The Eval callout must fetch `../eval/results.json` on page load and inject `mean_ndcg_at_10` into the DOM. If the file is not yet present, display "Score pending" instead of erroring.

### Acceptance Criteria
1. `landing-page/index.html` opens in a browser without console errors.
2. All three CTA buttons link to the correct relative paths.
3. The NDCG banner loads and displays the score when `eval/results.json` exists.
4. The NDCG banner displays "Score pending" gracefully when `eval/results.json` is absent.
5. The page is responsive: usable at 375 px (mobile) and 1280 px (desktop) widths.
6. No external network dependencies required for the page to render (CDN fonts/icons are acceptable but optional).

---

## Dependency Order

Agents must be run in this sequence (later agents depend on earlier ones):

```
data-prep
    └── search-backend
            ├── search-ui
            ├── intelligent-search
            ├── eval
            └── inspector-ui
                        └── landing-page  (reads eval/results.json last)
```

`intelligent-search` depends on `search-backend` being reachable at `:8000`.  
`eval` depends on `search-backend` being reachable at `:8000` to produce `results.json`.  
`landing-page` should be built after `eval` has written `results.json`.
