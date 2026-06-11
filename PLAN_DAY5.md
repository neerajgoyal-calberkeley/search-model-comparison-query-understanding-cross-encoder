# Ecommerce Search System — Day 5: Unified Pipeline & Automatic Routing Plan

## What Day 4 Built

| Artifact | Path | Status |
|---|---|---|
| English v2 dataset | `data/products_v2.json` | 5,000 records, tail-query-friendly |
| Reranker backend (4-mode) | `backend/reranker_server.py` | Running at `:8004` (bm25/dense/hybrid/reranked) |
| English intelligent search | `intelligent_search/server_en.py` | Sidecar at `:8005`, head/tail routing via Claude |
| Head/tail classifier | `intelligent_search/classifier.py` | Binary `classify_query()` — rule-based |
| Search UI (4-mode) | `frontend/search-ui/index.html` | BM25 / Dense / Hybrid / Reranked toggle |
| Inspector UI (4-column) | `frontend/inspector-ui/index_day4.html` | Per-mode comparison + eval tab |
| English v2 eval | `evals/queries_v2.json`, `evals/judgments_v2.json` | 60 queries, 10 head / 20 torso / 30 tail |
| Four-way eval results | `evals/fourway_results.json` | BM25 / Dense / Hybrid / Reranked NDCG@10 |
| Reranking research | `research/reranking_best_practices.md` | Cross-encoder architecture, DISKCO, SEE, latency budgets |
| Landing page | `frontend/landing/index.html` | Day 1–4 sections |

### Key Observation from Day 4

`latency_ms` is already measured *inside* `reranker_server.py` for `mode=reranked` (`hybrid_ms`, `reranker_ms`, `total_ms` ≈ 50 + 200 = 250ms). What's missing is the **routing decision layer** that picks the right mode automatically per query, and **end-to-end latency accounting** that includes the classification step itself. Day 4's `server_en.py` sidecar does head/tail routing but calls out to Claude for tail-query parsing and forwards to a *separate* backend (`:8004`) — two network hops, no unified latency view. Day 5 collapses this into one self-contained service with its own index, its own routing, and per-stage timing on every request.

---

## Day 5 Goal

Build a **single unified pipeline backend** (`:8005`) over a new **English v3 dataset** that:

1. Classifies every incoming query as **head / torso / tail**.
2. Routes **head/torso → hybrid retrieval only** (~50ms) and **tail → hybrid + cross-encoder reranking** (~255ms).
3. Returns `route_taken`, `query_tier`, and a full `latency_ms` breakdown on every response.
4. Logs every query (timestamp, query, tier, route, latency) for analysis and visualization.

```
                         GET /search?q=...
                                │
                      ┌─────────────────┐
                      │  classify_tier   │  < 1ms, rule-based
                      │ (head/torso/tail)│
                      └────────┬─────────┘
                               │
                 ┌─────────────┴─────────────┐
                 │                            │
          head / torso                      tail
                 │                            │
        ┌────────▼────────┐         ┌─────────▼─────────┐
        │  Hybrid (RRF)    │         │  Hybrid (RRF)      │
        │  BM25 ∥ Dense    │         │  BM25 ∥ Dense      │
        │  ~50ms           │         │  top-50 ~50ms      │
        └────────┬────────┘         └─────────┬─────────┘
                 │                             │
                 │                   ┌─────────▼─────────┐
                 │                   │  Cross-Encoder      │
                 │                   │  rerank top-50      │
                 │                   │  ~200ms             │
                 │                   └─────────┬─────────┘
                 │                             │
                 ▼                             ▼
        route_taken=hybrid              route_taken=reranked
        latency ≈ 50ms                  latency ≈ 255ms
                 │                             │
                 └──────────────┬──────────────┘
                                 ▼
                    response + latency_ms + log entry
```

---

## Day 5 File Layout

```
coupang-search/
├── data/
│   ├── products.json / products_korean.json / products_zh.json / products_v2.json   # untouched
│   └── products_v3.json                # Day 5: English v3 — Agent 2
├── backend/
│   ├── server.py / server_biencoder.py / hybrid_server.py / reranker_server.py / rrf.py   # untouched
│   ├── pipeline_server.py              # Day 5: unified routed pipeline at :8005 — Agent 3
│   ├── faiss_en_v3.index               # Day 5: dense index for v3 — built by Agent 3 at startup
│   └── query_log.jsonl                 # Day 5: per-query latency/routing log — written at runtime
├── evals/
│   ├── queries.json / judgments.json / queries_v2.json / judgments_v2.json / fourway_results.json  # untouched
│   ├── grade_fourway.py                # untouched (read as reference)
│   ├── queries_v3.json                 # Day 5: 60 English v3 queries — Agent 6
│   ├── judgments_v3.json               # Day 5: relevance judgments for v3 — Agent 6
│   ├── grade_fiveway.py                # Day 5: BM25/Dense/Hybrid/Reranked/Routed + latency — Agent 6
│   ├── fiveway_results.json            # Day 5: five-way NDCG + latency report — Agent 6
│   └── routing_analysis.json           # Day 5: classifier accuracy + routing distribution — Agent 5
├── frontend/
│   ├── search-ui/
│   │   └── index_day5.html             # Day 5: new self-contained UI — Agent 4
│   ├── inspector-ui/
│   │   └── index_day5.html             # Day 5: new self-contained UI — Agent 7
│   └── landing/
│       └── index.html                  # updated with Day 5 section — Agent 9
├── intelligent_search/
│   ├── classifier.py                   # Day 5: + classify_tier(), route_for_tier() — Agent 5
│   └── server_en.py                    # untouched (Day 4 sidecar; no longer started on :8005)
└── research/
    ├── best_practices.md / reranking_best_practices.md   # untouched
    └── routing_latency_best_practices.md   # Day 5: routing + latency research — Agent 8
```

---

## Port Map (Day 5)

| Port | Service | Dataset | Day |
|---|---|---|---|
| 8000 | BM25 backend (`server.py`) | English v1 | Day 1 |
| 8001 | Bi-encoder backend (`server_biencoder.py`) | Korean | Day 2 |
| 8002 | Mandarin intelligent search (`server_zh.py`) | Mandarin | Day 3 |
| 8003 | Hybrid RRF backend (`hybrid_server.py`) | Mandarin | Day 3 |
| 8004 | Reranker backend, 4-mode (`reranker_server.py`) | English v2 | Day 4 |
| 8005 | **Unified pipeline backend, auto-routing (`pipeline_server.py`)** | **English v3** | **Day 5** |

> **Note:** Day 4's `intelligent_search/server_en.py` previously ran on `:8005`. Day 5 repurposes `:8005`
> for the new self-contained pipeline backend. `server_en.py` is left untouched in the codebase but is
> not started during Day 5 — its classify→route→forward role is now built directly into
> `pipeline_server.py`, which owns its own index over `products_v3.json` instead of calling out to a
> separate backend.

---

## Execution Order & Parallelism

```
Wave 1 (parallel, no local deps):
  Agent 2 (English v3 data)
  Agent 5 (classifier 3-tier extension + routing analysis on v2 queries)
  Agent 8 (routing/latency research)

Wave 2:
  Agent 3 (pipeline backend :8005)  ── needs Agent 2 (products_v3.json)
                                          and Agent 5 (classify_tier, route_for_tier)

Wave 3 (parallel, need Agent 3 running on :8005):
  Agent 4 (Search UI Day 5)
  Agent 6 (five-way eval + latency)  ── also needs products_v3.json from Agent 2

Wave 4:
  Agent 7 (Inspector UI Day 5)  ── needs Agent 3, Agent 5 (routing_analysis.json),
                                       Agent 6 (fiveway_results.json)

Wave 5:
  Agent 9 (landing page Day 5)  ── needs Agent 6, Agent 7, Agent 8
```

---

## Agent 2 — `english-v3-data-prep`

### Task
Generate 5,000 synthetic English ecommerce product records that are **even more
tail-query-friendly than v2**: richer `attributes`, longer/more specific
descriptions, and two new fields (`use_cases`, `target_audience`) that give the
router and reranker more multi-attribute surface area to match against. Write to
`data/products_v3.json`.

### Reads
- `data/products_v2.json` — Day 4 English v2 dataset, reference for schema, brand
  pools, and category templates (read-only; do not modify).
- `data/generate_products_v2.py` — reference generation script (read-only; copy and
  extend rather than importing).

### Produces
- `data/products_v3.json` — JSON array of 5,000 objects.
- `data/generate_products_v3.py` — generation script (new file, adapted from v2's).

### Record Schema (extends v2)
```json
{
  "id":             "string   — unique, e.g. en3_00001",
  "name":           "string   — descriptive English product title, 7–16 words",
  "description":    "string   — 4–6 sentences with specific attributes, materials, use cases",
  "category":       "string   — one of: electronics | fashion | home_goods | sports | beauty",
  "subcategory":    "string   — English subcategory",
  "brand":          "string   — realistic brand names (mix of premium and mid-tier)",
  "price":          "number   — USD, integer",
  "tags":           "string[] — 6–12 specific keywords including attributes and use cases",
  "rating":         "number   — 1.0–5.0, one decimal place",
  "review_count":   "integer  — 0–100000",
  "in_stock":       "boolean",
  "attributes":     "object   — category-specific structured attributes (same keys as v2, see below)",
  "use_cases":      "string[] — 2–4 specific use-case phrases, e.g. ['marathon training', 'wide feet']",
  "target_audience":"string   — e.g. 'professional photographers', 'beginners', 'sensitive skin'"
}
```

### `attributes` Field by Category (same keys as v2)
| Category | Required keys |
|---|---|
| electronics | `battery_life_hours`, `weight_grams`, `connectivity`, `key_feature` |
| fashion | `material`, `fit`, `occasion`, `sizes_available` |
| home_goods | `material`, `dimensions`, `room_type`, `key_feature` |
| sports | `activity`, `waterproof` (bool), `weight_grams`, `key_feature` |
| beauty | `skin_type`, `key_ingredient`, `size_ml`, `cruelty_free` (bool) |

### Distribution Requirements (same as v2)
| Category | Count | Price range (USD) |
|---|---|---|
| electronics | 1,500 | 19 – 1,999 |
| fashion | 1,500 | 15 – 499 |
| home_goods | 750 | 19 – 999 |
| sports | 750 | 19 – 499 |
| beauty | 500 | 9 – 199 |
| **Total** | **5,000** | |

### Tail-Query-Friendly Requirements (raised from v2's 30%)
For each category, **at least 50%** of products must have `name` + `description` +
`use_cases` collectively specifying **three or more** of: material/component,
specific attribute (weight, battery life, waterproof, etc.), use case/activity, and
target audience. This is a deliberate increase over v2's 30% threshold so that Day
5's tail bucket has a denser concentration of multi-attribute products for the
routing/reranking pipeline to differentiate.

### Acceptance Criteria
1. `data/products_v3.json` exists and is valid JSON; `len() == 5000`.
2. Distribution exactly matches the table above.
3. Every record has all required fields including `attributes`, `use_cases`
   (2–4 items), and `target_audience`; no null/empty values.
4. `id` values are unique, `en3_NNNNN` pattern.
5. `name` fields average ≥ 9 words; `description` fields average ≥ 4 sentences.
6. At least 20 distinct brands appear per category (consistent with v2 pools).
7. Price, rating, review_count within stated ranges.
8. At least 50% of records per category meet the 3-attribute tail-friendly bar
   (verifiable by keyword/string-pattern search across name+description+use_cases).

### Parallelism
No local dependencies. Run in **Wave 1**, parallel with Agents 5 and 8.

---

## Agent 3 — `pipeline-backend`

### Task
Build a new **self-contained, single-endpoint** search backend at
`backend/pipeline_server.py` that indexes `data/products_v3.json` (BM25 + dense +
cross-encoder, same models as Day 4) and **automatically routes** each query to
either hybrid-only retrieval or the full hybrid+reranker pipeline based on
`classify_tier()` / `route_for_tier()` from `intelligent_search/classifier.py`.
Every response carries `query_tier`, `route_taken`, and a `latency_ms` breakdown.
Every request is appended to `backend/query_log.jsonl`.

### Reads
- `data/products_v3.json` — corpus to index (written by Agent 2).
- `backend/reranker_server.py` — reference for indexing (BM25 field weights, FAISS
  build/load, cross-encoder reranking, `_serialize`) — **do not modify, do not call
  at runtime**; this backend is standalone with its own index over v3.
- `backend/rrf.py` — import `reciprocal_rank_fusion` directly.
- `intelligent_search/classifier.py` — import `classify_tier` and `route_for_tier`
  (added by Agent 5).
- `backend/requirements_day4.txt` — confirm deps cover this backend (sentence-transformers,
  faiss, rank_bm25, fastapi); add `backend/requirements_day5.txt` only if something
  new is needed.

### Produces
- `backend/pipeline_server.py` — new standalone service.
- `backend/faiss_en_v3.index` — built at startup if absent (mirrors `faiss_en_v2.index`
  pattern in `reranker_server.py`).
- `backend/query_log.jsonl` — append-only JSON-lines log, written at runtime (one
  line per `/search` request).

### Models (same as Day 4)
- Dense: `all-MiniLM-L6-v2` via `SentenceTransformer`.
- Reranker: `cross-encoder/ms-marco-MiniLM-L-6-v2` via `CrossEncoder(max_length=512)`.
- BM25: English whitespace tokenisation, field-weighted (`name` 3.0, `subcategory`
  2.0, `tags` 2.0, `description` 1.0) — same weights as `reranker_server.py`.

### Routing Logic
```python
from intelligent_search.classifier import classify_tier, route_for_tier

tier = classify_tier(query)           # "head" | "torso" | "tail"
route = route_for_tier(tier)          # "hybrid" | "reranked"
```
- `route == "hybrid"` → run BM25 ∥ Dense (top-100 each) → RRF fusion only. No
  cross-encoder call. Target latency ≈ 50ms.
- `route == "reranked"` → run BM25 ∥ Dense (top-50 each) → RRF fusion → cross-encoder
  rescoring of all 50 candidates. Target latency ≈ 255ms (50ms hybrid + 200ms
  reranker + ~5ms classify/serialize overhead).

### API — `pipeline_server.py`

Start command: `uvicorn backend.pipeline_server:app --port 8005`

#### `GET /search`
| Parameter | Type | Default | Notes |
|---|---|---|---|
| `q` | string | required | free-text query |
| `page` | int | `1` | ≥ 1 |
| `limit` | int | `20` | 1–100 |
| `force_mode` | string | `null` | **internal/eval-only**: `bm25`\|`dense`\|`hybrid`\|`reranked`. If set, bypasses routing and runs that mode directly (still timed and logged); `route_taken` is set to the forced mode. The Search UI (Agent 4) **never sends this parameter** — routing is automatic by default. |

Response:
```json
{
  "query":        "lightweight wireless headphones for travel",
  "query_tier":   "tail",
  "route_taken":  "reranked",
  "dataset":      "en_v3",
  "total":        50,
  "page":         1,
  "limit":        20,
  "latency_ms": {
    "classify_ms": 0.2,
    "hybrid_ms":   51.3,
    "reranker_ms": 198.4,
    "total_ms":    250.6
  },
  "results": [
    {
      "id": "en3_01234", "name": "...", "brand": "...", "category": "...",
      "subcategory": "...", "price": 79, "rating": 4.4, "review_count": 12000,
      "in_stock": true, "tags": ["..."],
      "bm25_score": 6.11, "embedding_score": 0.843, "rrf_score": 0.0298,
      "hybrid_rank": 3,
      "reranker_score": 8.42, "reranked_rank": 1, "rank_change": 2
    }
  ]
}
```
- When `route_taken == "hybrid"`: `reranker_ms` is `null`; `reranker_score`,
  `reranked_rank`, `rank_change` are `null` on every result (mirrors `mode=hybrid`
  in `reranker_server.py`).
- When `route_taken == "reranked"`: all score fields populated.
- `latency_ms.classify_ms` is always populated (even for `force_mode` requests, where
  it reflects the classification that *would* have been used for routing).

#### `GET /health`
```json
{
  "status": "ok",
  "product_count": 5000,
  "dataset": "en_v3",
  "bm25_index": "loaded",
  "dense_index": "loaded",
  "reranker": "loaded",
  "dense_model": "all-MiniLM-L6-v2",
  "reranker_model": "cross-encoder/ms-marco-MiniLM-L-6-v2"
}
```

#### `GET /logs`
| Parameter | Type | Default |
|---|---|---|
| `limit` | int | `50` (most recent first, max 500) |

Returns the most recent entries from `backend/query_log.jsonl` as a JSON array, each:
```json
{"timestamp": "2026-06-10T12:34:56Z", "query": "...", "query_tier": "tail",
 "route_taken": "reranked", "latency_ms": {"classify_ms": 0.2, "hybrid_ms": 51.3,
 "reranker_ms": 198.4, "total_ms": 250.6}}
```

### Acceptance Criteria
1. Server starts: `uvicorn backend.pipeline_server:app --port 8005`.
2. `GET /health` returns `bm25_index`, `dense_index`, `reranker` all `"loaded"`,
   `dataset: "en_v3"`, `product_count: 5000`.
3. `GET /search?q=laptop` (a head query) returns `route_taken: "hybrid"`,
   `query_tier: "head"`, `latency_ms.reranker_ms == null`, and
   `latency_ms.total_ms` ≤ 100ms.
4. `GET /search?q=lightweight+wireless+headphones+with+long+battery+for+travel`
   (a tail query) returns `route_taken: "reranked"`, `query_tier: "tail"`,
   non-null `latency_ms.reranker_ms`, and `latency_ms.total_ms` ≤ 600ms.
5. Reranked-route results have non-null `reranker_score`, `hybrid_rank`,
   `reranked_rank`, `rank_change`; hybrid-route results have these as `null`.
6. `backend/query_log.jsonl` gains one new line per `/search` request, with the
   schema above.
7. `GET /logs?limit=5` returns the 5 most recent log entries, newest first.
8. `force_mode=bm25` (and `dense`, `hybrid`, `reranked`) each return results scored
   only with the corresponding score field(s), matching `reranker_server.py`'s
   per-mode null conventions.
9. Pagination works for both routes.
10. `intelligent_search/classifier.py` is imported, not duplicated.

### Parallelism
Must wait for **Agent 2** (`products_v3.json`) and **Agent 5** (`classify_tier`,
`route_for_tier`). Runs in **Wave 2**.

---

## Agent 4 — `search-ui-day5`

### Task
Create a new, self-contained Search UI at `frontend/search-ui/index_day5.html` for
the unified pipeline backend (`:8005`). No mode toggle, no dataset selector — one
search box, automatic routing, with a **route badge** and a **latency breakdown
banner** on every result set.

### Reads
- `backend/pipeline_server.py` — understand the `/search` response shape (read-only).
- `frontend/search-ui/index.html` and `frontend/search-ui/styles.css` — reference for
  visual style/result-card layout (read-only; **do not modify these files** — Day 5
  output is a new file).

### Produces
- `frontend/search-ui/index_day5.html` — new, self-contained (inline `<style>` and
  `<script>`, single file).

### UI Requirements
| Element | Behaviour |
|---|---|
| Header | "Day 5 — Unified Pipeline & Automatic Routing". |
| Search box | Single input + "Search" button. Calls `GET http://localhost:8005/search?q=...&page=1&limit=20`. No mode/dataset controls. |
| Route badge | Below the search box: `route_taken` rendered as a badge — "HYBRID" (blue) or "RERANKED" (purple). |
| Tier badge | Adjacent badge showing `query_tier` — "head" / "torso" / "tail" (e.g. grey/amber/red). |
| Latency banner | Renders `latency_ms` breakdown as text:<br>– hybrid route: `"Classify 0.2ms + Hybrid 51.3ms = 51.5ms total"`<br>– reranked route: `"Classify 0.2ms + Hybrid 51.3ms + Reranker 198.4ms = 250.6ms total"` |
| Result cards | Show name, brand, category, price, rating, tags. If `route_taken == "reranked"`: show `reranker_score` (purple "CE X.XX" badge) and `rank_change` delta chip (green "+N" / red "-N" / "="). If `route_taken == "hybrid"`: show `rrf_score` (blue badge) only — no reranker fields. |
| Error state | If `:8005` is unreachable, show an inline error banner; no uncaught JS exceptions. |

### Acceptance Criteria
1. Opening `frontend/search-ui/index_day5.html` (backend running) loads with no
   console errors.
2. Searching `"laptop"` shows `route_taken: HYBRID`, `query_tier: head`, latency
   banner with two terms (classify + hybrid), and result cards with blue RRF badges
   only.
3. Searching `"lightweight wireless headphones with 40 hour battery for travel"`
   shows `route_taken: RERANKED`, `query_tier: tail`, latency banner with three terms
   (classify + hybrid + reranker), purple CE badges, and rank-change chips.
4. With backend stopped, an error banner renders; no uncaught JS exceptions.
5. `frontend/search-ui/index.html`, `app.js`, `styles.css` are unchanged.

### Parallelism
Must wait for **Agent 3**. Runs in **Wave 3**, parallel with Agent 6.

---

## Agent 5 — `routing-classifier-analysis`

### Task
Extend `intelligent_search/classifier.py` with a **three-tier classifier**
(`classify_tier` → `"head" | "torso" | "tail"`) and a routing-decision helper
(`route_for_tier` → `"hybrid" | "reranked"`), then validate the new classifier
against the **existing English v2 eval queries** (`evals/queries_v2.json`, which
already carry ground-truth `head`/`torso`/`tail` labels). Produce an analysis report
at `evals/routing_analysis.json`.

### Reads
- `intelligent_search/classifier.py` — existing binary `classify_query()` (read,
  extend in place — keep `classify_query` working for backward compatibility with
  `intelligent_search/server_en.py`).
- `evals/queries_v2.json` — 60 queries with ground-truth `tier` field (10 head, 20
  torso, 30 tail).

### Produces
- `intelligent_search/classifier.py` — updated in place: add `classify_tier(query)`
  and `route_for_tier(tier)`; `classify_query` unchanged (keep its current
  signature/behavior).
- `evals/routing_analysis.json` — accuracy + confusion matrix + routing distribution.

### Design Notes
The existing binary rule (`tail` if ≥5 tokens OR price word OR ANY attribute word OR
use-case phrase) over-classifies torso queries as tail — e.g. "wireless noise
cancelling headphones" (4 words, ground-truth `torso`) contains "wireless" and
"noise cancelling", both attribute words, so the old rule returns `tail`. Redesign
`classify_tier` to separate torso from tail, e.g.:

- **tail**: token count ≥ 6, OR a price/budget qualifier present, OR a use-case
  phrase present, OR **2 or more** distinct attribute keywords present.
- **torso**: 3–5 tokens with at most 1 attribute keyword and no price/use-case
  qualifier.
- **head**: 1–2 tokens with no attribute/price/use-case signal.

Tune thresholds against `queries_v2.json` ground truth; document the final rule set
in a module docstring.

```python
def classify_tier(query: str) -> str:
    """Return 'head', 'torso', or 'tail'."""

def route_for_tier(tier: str) -> str:
    """Return 'hybrid' for head/torso, 'reranked' for tail."""
```

### `routing_analysis.json` Schema
```json
{
  "evaluated_at": "2026-06-10T...",
  "source": "evals/queries_v2.json",
  "total_queries": 60,
  "accuracy": 0.XX,
  "confusion_matrix": {
    "head":  {"head": 9, "torso": 1, "tail": 0},
    "torso": {"head": 0, "torso": 17, "tail": 3},
    "tail":  {"head": 0, "torso": 2, "tail": 28}
  },
  "routing_distribution": {"hybrid": 38, "reranked": 22},
  "by_ground_truth_tier": {
    "head":  {"routed_hybrid": 10, "routed_reranked": 0},
    "torso": {"routed_hybrid": 19, "routed_reranked": 1},
    "tail":  {"routed_hybrid": 2,  "routed_reranked": 28}
  },
  "per_query": [
    {"id": "v01", "query": "headphones", "ground_truth_tier": "head",
     "predicted_tier": "head", "route": "hybrid", "correct": true}
  ]
}
```

### Acceptance Criteria
1. `classify_tier("laptop")` returns `"head"`; `classify_query("laptop")` still
   returns `"head"` (unchanged).
2. `classify_tier("wireless noise cancelling headphones")` returns `"torso"`.
3. `classify_tier("lightweight wireless headphones with 40 hour battery for travel")`
   returns `"tail"`.
4. `route_for_tier("head") == "hybrid"`, `route_for_tier("torso") == "hybrid"`,
   `route_for_tier("tail") == "reranked"`.
5. `evals/routing_analysis.json` is written, covers all 60 `queries_v2.json` entries,
   and `accuracy >= 0.80` against the ground-truth `tier` field.
6. `confusion_matrix` row/column sums are internally consistent (rows sum to the
   ground-truth tier counts: 10/20/30).
7. `intelligent_search/server_en.py` is not modified and continues to import
   `classify_query` successfully.

### Parallelism
No local dependencies (uses existing `queries_v2.json`). Runs in **Wave 1**, parallel
with Agents 2 and 8. Agent 3 depends on this agent's `classify_tier`/`route_for_tier`.

---

## Agent 6 — `eval-fiveway`

### Task
Create an English v3 golden eval set and extend the four-way grader into a
**five-way grader** (BM25, Dense, Hybrid, Reranked, **Routed**) that also records
**latency per mode**, producing `evals/fiveway_results.json`.

### Reads
- `data/products_v3.json` — select queries and ground-truth relevant products
  (written by Agent 2).
- `evals/queries_v2.json` + `evals/judgments_v2.json` — structure/tier/category
  reference (read-only; do not modify).
- `evals/grade_fourway.py` — existing four-way scorer, reference for NDCG@10
  computation and report structure (read-only; copy/extend into a new file).
- `backend/pipeline_server.py` — confirm `/search` params (`force_mode`, `latency_ms`)
  (read-only).

### Produces
- `evals/queries_v3.json` — 60 queries (same structure/tiers/categories as
  `queries_v2.json`: 10 head / 20 torso / 30 tail; 18 electronics / 18 fashion /
  9 home_goods / 9 sports / 6 beauty), re-targeted at `products_v3.json` content
  (queries may be reused verbatim from v2 where the underlying product still makes
  sense for v3, or rewritten where v3's richer attributes warrant it).
- `evals/judgments_v3.json` — relevance judgments using `en3_NNNNN` ids from
  `products_v3.json`. ≥5 and ≤20 graded ids per query, scale 3/2/1.
- `evals/grade_fiveway.py` — new script. Usage:
  ```
  python evals/grade_fiveway.py --backend http://localhost:8005 --mode all
  ```
  For each query, calls `:8005/search` five times:
  - `force_mode=bm25`, `force_mode=dense`, `force_mode=hybrid`, `force_mode=reranked`
    (four explicit modes), and **one call with no `force_mode`** (the "routed" mode
    — automatic).
  Records NDCG@10 and `latency_ms.total_ms` for each of the five calls.
- `evals/fiveway_results.json` — output report.

### `fiveway_results.json` Schema
```json
{
  "evaluated_at": "2026-06-10T...",
  "backend": "http://localhost:8005",
  "dataset": "en_v3",
  "query_count": 60,
  "bm25":     {"mean_ndcg_at_10": 0.XX, "mean_latency_ms": 0.XX, "by_tier": {...}, "by_category": {...}},
  "dense":    {"mean_ndcg_at_10": 0.XX, "mean_latency_ms": 0.XX, "by_tier": {...}, "by_category": {...}},
  "hybrid":   {"mean_ndcg_at_10": 0.XX, "mean_latency_ms": 0.XX, "by_tier": {...}, "by_category": {...}},
  "reranked": {"mean_ndcg_at_10": 0.XX, "mean_latency_ms": 0.XX, "by_tier": {...}, "by_category": {...}},
  "routed":   {"mean_ndcg_at_10": 0.XX, "mean_latency_ms": 0.XX, "by_tier": {...}, "by_category": {...},
                "route_distribution": {"hybrid": 0, "reranked": 0}},
  "quality_per_100ms": {
    "bm25": 0.XX, "dense": 0.XX, "hybrid": 0.XX, "reranked": 0.XX, "routed": 0.XX
  },
  "per_query": [
    {"id": "v01", "query": "headphones", "tier": "head",
     "bm25_ndcg": 0.XX, "dense_ndcg": 0.XX, "hybrid_ndcg": 0.XX,
     "reranked_ndcg": 0.XX, "routed_ndcg": 0.XX, "routed_route": "hybrid",
     "best_mode": "reranked"}
  ]
}
```
`quality_per_100ms[mode] = mean_ndcg_at_10 / (mean_latency_ms / 100)` — NDCG points
gained per 100ms spent. This is the headline "quality per millisecond" metric.

### Acceptance Criteria
1. `evals/queries_v3.json` has exactly 60 queries with the same tier/category
   distribution as `queries_v2.json`.
2. All product ids in `evals/judgments_v3.json` exist in `data/products_v3.json`.
3. `python evals/grade_fiveway.py --backend http://localhost:8005 --mode all`
   completes without error (pipeline backend running with v3 indexed).
4. `evals/fiveway_results.json` contains all five mode keys plus
   `quality_per_100ms` with all five modes, floats between 0 and 1 for NDCG.
5. `routed.route_distribution.hybrid + routed.route_distribution.reranked == 60`.
6. `routed.mean_latency_ms` is between `hybrid.mean_latency_ms` and
   `reranked.mean_latency_ms` (routed is a blend, since some queries take each path).
7. Per-query entries cover all 60 queries with `best_mode` set.

### Parallelism
Must wait for **Agent 3** (pipeline backend running) and **Agent 2**
(`products_v3.json`). Runs in **Wave 3**, parallel with Agent 4.

---

## Agent 7 — `inspector-ui-day5`

### Task
Create a new Inspector UI panel at `frontend/inspector-ui/index_day5.html`
visualizing **per-stage latency** and **routing distribution** for the Day 5
pipeline.

### Reads
- `evals/routing_analysis.json` — classifier accuracy + routing distribution
  (Agent 5).
- `evals/fiveway_results.json` — five-way NDCG + latency (Agent 6).
- `backend/pipeline_server.py` — `/logs` and `/search` response shapes (read-only).
- `frontend/inspector-ui/index_day4.html` — reference for chart patterns/styling
  (read-only; do not modify).

### Produces
- `frontend/inspector-ui/index_day5.html` — new, self-contained file.

### UI Requirements
| Panel | Content |
|---|---|
| **Routing distribution** | Loads `../../evals/routing_analysis.json`. Bar/donut chart of `routing_distribution` (hybrid vs reranked). Confusion-matrix table (predicted tier × ground-truth tier) with `accuracy` displayed prominently. If the file is absent, show "Routing analysis pending". |
| **Latency breakdown (eval)** | Loads `../../evals/fiveway_results.json`. Stacked/grouped bar chart: for each of the 5 modes, `mean_latency_ms` (and for reranked/routed, split into hybrid vs reranker portions if available from `per_query`). Secondary chart: `quality_per_100ms` per mode — this is the "quality per millisecond" view. If the file is absent, show "Eval pending". |
| **Live query tester** | Search box that calls `http://localhost:8005/search?q=...`. Displays `route_taken`, `query_tier`, and a live stacked latency bar (`classify_ms` / `hybrid_ms` / `reranker_ms`) for that single request. With backend stopped, show a warning banner; no uncaught JS exceptions. |
| **Recent queries log** | Calls `http://localhost:8005/logs?limit=20` and renders a table: timestamp, query, tier, route, total latency. Refresh button. |

### Acceptance Criteria
1. Opens in browser without console errors.
2. Routing distribution panel renders chart + confusion matrix + accuracy when
   `routing_analysis.json` exists; graceful placeholder when absent.
3. Latency breakdown panel renders both charts when `fiveway_results.json` exists;
   graceful placeholder when absent.
4. Live query tester: a tail query shows a 3-segment latency bar (classify/hybrid/
   reranker); a head/torso query shows a 2-segment bar (classify/hybrid).
5. Recent queries log table populates from `:8005/logs` and refreshes on demand.
6. With `:8005` stopped, the live tester and log panels show a warning, not a crash.

### Parallelism
Must wait for **Agent 3**, **Agent 5** (`routing_analysis.json`), and **Agent 6**
(`fiveway_results.json`). Runs in **Wave 4**.

---

## Agent 8 — `routing-latency-research`

### Task
Research and document best practices for **automatic query routing** and
**latency-budgeted multi-stage retrieval pipelines** in production search systems.
Produce `research/routing_latency_best_practices.md`. Build on, but do not modify,
`research/best_practices.md` and `research/reranking_best_practices.md`.

### Reads
- `research/best_practices.md` — Day 1–4 research (read-only).
- `research/reranking_best_practices.md` — Day 4 reranking research, especially §5
  "Head vs. Tail Query Routing" and §3 "Early Exit for Cross-Encoders" (read-only;
  cite/build on, don't repeat verbatim).
- Web sources for new content.

### Produces
- `research/routing_latency_best_practices.md`

### Document Sections Required
1. **Query routing architectures** — rule-based triage vs. learned classifiers vs.
   cascade/multi-armed-bandit routing; how a router sits upstream of retrieval arms
   and reranking.
2. **Adaptive retrieval depth / early-exit beyond reranking** — extend Day 4's SEE
   (SIGIR 2025) coverage to retrieval-time adaptivity (e.g., Matryoshka/variable-
   dimension embeddings, adaptive candidate-set sizing) — when a pipeline can shrink
   K dynamically based on query difficulty.
3. **Production latency budgets at scale** — p50/p95/p99 SLA decomposition across
   pipeline stages (classify → retrieve → fuse → rerank), and how teams allocate a
   fixed total budget (e.g., 300ms p99) across stages with headroom for tail latency.
4. **Per-request observability** — structured logging of per-stage timings
   (the pattern this Day 5 build implements: timestamp, query, tier, route,
   latency_ms breakdown), and how this data feeds back into routing-threshold tuning.
5. **Quality-per-latency tradeoff measurement** — how to define and use a
   "quality per millisecond" metric (NDCG or MRR per 100ms) to compare retrieval
   strategies, connecting to Agent 6's `quality_per_100ms` metric in
   `fiveway_results.json`.
6. **Case study: head/torso/tail routing in e-commerce** — synthesize Day 4's
   finding (reranking adds most value on tail queries) into a concrete routing
   policy recommendation, with numbers.

### Acceptance Criteria
1. `research/routing_latency_best_practices.md` exists, valid Markdown, all six
   sections present.
2. At least 2 new (not already cited in Day 1–4 research) papers/engineering posts
   cited with sources.
3. At least one concrete production latency budget table with numbers (ms per
   stage).
4. Document is ≥ 800 words and ≤ 3,000 words.
5. `research/best_practices.md` and `research/reranking_best_practices.md` are not
   modified.

### Parallelism
No local dependencies. Runs in **Wave 1**, parallel with Agents 2 and 5.

---

## Agent 9 — `landing-page-day5`

### Task
Add a Day 5 section to the landing page describing the unified, auto-routing
pipeline, with the routing/latency findings and links to the new UIs.

### Reads
- `evals/fiveway_results.json` — five-way NDCG + latency (Agent 6).
- `evals/routing_analysis.json` — classifier accuracy + routing distribution
  (Agent 5).
- `research/routing_latency_best_practices.md` — extract the key finding
  (Agent 8).
- `frontend/landing/index.html` — existing landing page with Day 1–4 sections
  (modify in place).
- `frontend/search-ui/index_day5.html`, `frontend/inspector-ui/index_day5.html` —
  confirm relative link paths (read-only).

### Produces
- `frontend/landing/index.html` — updated with Day 5 section appended.

### Page Changes Required
| Section | Change |
|---|---|
| Day 1–4 sections | Preserved, unchanged, clearly labelled. |
| Day 5 header | "Day 5 — Unified Pipeline & Automatic Routing". |
| Architecture diagram | English v3 → `classify_tier` → [head/torso → Hybrid] / [tail → Hybrid → Cross-Encoder] → FastAPI `:8005` → Search UI / Inspector UI. |
| Routing callout | From `routing_analysis.json`: classifier accuracy and `routing_distribution` (hybrid vs reranked counts). "Routing pending" if absent. |
| Latency callout | "Head/torso (hybrid only): ~50ms · Tail (full pipeline): ~255ms" plus the five-way `mean_latency_ms` table from `fiveway_results.json`. "Latency data pending" if absent. |
| Quality-per-ms callout | `quality_per_100ms` table from `fiveway_results.json`, one paragraph explaining what it means. |
| Research highlight | One paragraph summarizing the key finding from `research/routing_latency_best_practices.md`, linking to it. |
| Tech stack | Add: "automatic head/torso/tail routing", "per-stage latency logging". |
| Footer | Keep "Built with Claude Code"; add "Day 5 complete". |

### Link Targets (relative to `frontend/landing/`)
| Element | Links to |
|---|---|
| Search UI Day 5 card | `../search-ui/index_day5.html` |
| Inspector UI Day 5 card | `../inspector-ui/index_day5.html` |
| Five-way eval results | `../../evals/fiveway_results.json` |
| Routing analysis | `../../evals/routing_analysis.json` |
| Research document | `../../research/routing_latency_best_practices.md` |

### Acceptance Criteria
1. `frontend/landing/index.html` opens without console errors.
2. Day 1–4 sections preserved and clearly labelled.
3. Routing callout, latency callout, and quality-per-ms callout each render data
   when their source files exist, and a graceful "pending" message when absent.
4. All five link targets present with correct relative paths.
5. Page responsive at 375px and 1280px.

### Parallelism
Must wait for **Agents 6, 7, 8**. Runs in **Wave 5**.

---

## Summary Table

| Agent | Task | Reads | Writes | Waits For |
|---|---|---|---|---|
| 2 | English v3 data | `products_v2.json` (ref) | `data/products_v3.json`, `data/generate_products_v3.py` | — |
| 5 | 3-tier classifier + routing analysis | `classifier.py`, `queries_v2.json` | updated `classifier.py`, `evals/routing_analysis.json` | — |
| 8 | Routing/latency research | research docs (ref), web | `research/routing_latency_best_practices.md` | — |
| 3 | Pipeline backend `:8005` | `products_v3.json`, `reranker_server.py` (ref), `rrf.py`, `classifier.py` | `backend/pipeline_server.py`, `faiss_en_v3.index`, `query_log.jsonl` | Agents 2, 5 |
| 4 | Search UI Day 5 | `pipeline_server.py` (ref), `search-ui/*` (ref) | `frontend/search-ui/index_day5.html` | Agent 3 |
| 6 | Five-way eval + latency | `products_v3.json`, `queries_v2.json`/`judgments_v2.json` (ref), `grade_fourway.py` (ref) | `evals/queries_v3.json`, `evals/judgments_v3.json`, `evals/grade_fiveway.py`, `evals/fiveway_results.json` | Agents 2, 3 |
| 7 | Inspector UI Day 5 | `routing_analysis.json`, `fiveway_results.json`, `pipeline_server.py` (ref) | `frontend/inspector-ui/index_day5.html` | Agents 3, 5, 6 |
| 9 | Landing page Day 5 | `fiveway_results.json`, `routing_analysis.json`, `routing_latency_best_practices.md`, `landing/index.html` | updated `landing/index.html` | Agents 6, 7, 8 |

---

## Key Design Decisions

### Why a brand-new `pipeline_server.py` instead of extending `reranker_server.py`?
`reranker_server.py` (Day 4, `:8004`) is a **mode-selectable** four-way backend — the
caller decides bm25/dense/hybrid/reranked. Day 5's goal is the opposite: the
*backend* decides, and the caller just asks for `/search`. Rather than bolt routing
logic onto the existing four-mode service (and risk breaking Day 4's UI which still
points at `:8004`), Day 5 ships a self-contained service with its own index over the
new v3 corpus. `:8004`/v2 remains live and untouched for Day 4 artifacts; `:8005`/v3
is the new "production" entry point.

### Why repurpose `:8005` instead of picking a new port?
Day 4's `server_en.py` sidecar already occupied the conceptual "smart entry point"
role on `:8005`, calling out to `:8004` + Claude for parsing. Day 5's
`pipeline_server.py` *is* that role's successor — same port, same "intelligent
search front door" position in the architecture, but now self-contained with
built-in routing and no LLM call on the hot path. `server_en.py` stays in the repo
as a Day 4 artifact but isn't started.

### Why `force_mode` instead of no override at all?
The user-facing contract is "no mode parameter needed." But Agent 6's five-way eval
needs to isolate bm25/dense/hybrid/reranked in addition to the routed behavior to
compute `quality_per_100ms` deltas — that requires a way to force a specific mode
through the *same* indexed corpus and timing instrumentation. `force_mode` is an
internal/eval parameter the Search UI never sends, keeping the public UX
"automatic only" while giving the eval harness apples-to-apples comparisons against
the same v3 index.

### Why does Agent 5 run before Agent 3, independent of Agent 2?
`classify_tier`/`route_for_tier` are pure functions over query text — they don't
need the v3 corpus to be built or validated. Validating them against
`queries_v2.json` (which already has ground-truth head/torso/tail labels from Day 4)
gives Agent 3 a tested, stable routing function to import on day one, rather than
co-developing the classifier and the backend that depends on it.

### Why raise the v3 tail-friendly bar from 30% to 50%?
Day 4's eval showed the reranker's value concentrates in tail queries, and Day 5
adds a *routing* layer whose entire purpose is to send tail queries down the
expensive path. A denser tail-friendly corpus gives the router more queries where
the hybrid-vs-reranked decision actually matters, producing a more informative
`routing_distribution` and `quality_per_100ms` comparison.

### Why `quality_per_100ms` as the headline metric?
Day 4 established the latency cost (250ms) and quality gain (NDCG delta) of
reranking in isolation. Day 5's routing layer is justified only if it improves the
*tradeoff* — i.e., the routed pipeline should achieve close to `reranked`'s NDCG at
close to `hybrid`'s latency, by only paying the reranker cost on the ~30-40% of
queries that actually need it (per Day 4 research: "skipping cross-encoder reranking
on the top-20% of head queries reduces total reranking compute by ~30-40% with
negligible quality impact"). `quality_per_100ms` makes this tradeoff a single
comparable number across all five modes.
