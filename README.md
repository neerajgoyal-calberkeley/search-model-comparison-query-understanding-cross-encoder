# BM25 Ecommerce Search — 8-Agent AI System

A working ecommerce search stack built entirely by 8 AI agents running in parallel. The system indexes a 5,000-product English dataset with BM25, ships three browser-based UIs, and scores retrieval quality with an LLM-judged NDCG@10 eval pipeline.

---

## What This Is

This project is a full-stack search system — from data generation through indexing, query understanding, evaluation, and analytics — built in a single day by coordinating specialized AI agents. Each agent owned one slice of the system and produced production-quality output with no human edits to the generated code.

**Stack:** Python / FastAPI · `rank-bm25` · Claude API (Haiku) · Vanilla JS · HTML/CSS

---

## The 3 UIs

| Surface | Path | Purpose |
|---|---|---|
| **Search UI** | `frontend/search-ui/index.html` | Shopper-facing search. Type a query, filter by category and price, paginate through results. Calls the BM25 backend at `:8000`. |
| **Inspector UI** | `frontend/inspector-ui/index.html` | Engineer-facing analytics dashboard. Tab 1 shows dataset distribution (category counts, price histogram, rating spread, top brands, in-stock ratio). Tab 2 runs BM25 side-by-side against a rating-sorted baseline so you can see exactly where BM25 wins and loses. |
| **Landing Page** | `frontend/landing/index.html` | Entry point. Links all three surfaces, shows the live NDCG@10 score fetched from `evals/ndcg_results.json`, and summarises the architecture. |

---

## How to Run Locally

**1. Install dependencies**
```bash
pip3 install -r backend/requirements.txt
```

**2. Start the backend**
```bash
python3 -m uvicorn backend.server:app --reload --port 8000
```

**3. Open the Search UI**

Open `frontend/search-ui/index.html` directly in your browser. The Inspector UI and Landing Page work the same way — no build step, no bundler.

**4. (Optional) Run the eval pipeline**

Requires `ANTHROPIC_API_KEY` in your environment:
```bash
pip3 install anthropic
python3 evals/grade.py
```
Results are written to `evals/ndcg_results.json` and `evals/judgments.json`.

---

## The 8 Agents and What Each One Did

| Agent | Role | Output |
|---|---|---|
| **Agent 1 — Orchestrator** | Planned the full build: defined agent responsibilities, API contracts, file layout, and dependency order. | `PLAN.md` |
| **Agent 2 — Data Prep** | Generated 5,000 English product records across five categories (Electronics, Fashion, Home, Sports, Beauty) with realistic names, descriptions, brands, prices, ratings, and tags. | `data/products.json` · `data/products_summary.json` |
| **Agent 3 — Search Backend** | Built a weighted multi-field BM25 index (`name` ×3, `tags` ×2, `description` ×1.5, `subcategory` ×1.5, `brand` ×1) and exposed it as a FastAPI REST API with `/search`, `/product/:id`, `/categories`, `/stats`, and `/health` endpoints. | `backend/server.py` · `backend/requirements.txt` |
| **Agent 4 — Search UI** | Built the shopper-facing single-page search interface: real-time search box, category dropdown populated from the API, price range filters, paginated result cards with star ratings, and graceful error states. | `frontend/search-ui/index.html` |
| **Agent 5 — Intelligent Search** | Added NL query understanding via the Claude Haiku API: parses raw queries like *"cheap running shoes under $50"* into structured `{q, category, min_price, max_price}` objects, then proxies them to the BM25 backend. Falls back gracefully if the API call fails. | Sidecar service (`:8001`) |
| **Agent 6 — Evals** | Built the golden query set (`evals/queries.json`, 60 queries across head/torso/tail tiers and all five categories), the LLM-as-judge grading script with NDCG@10 scoring, prompt-cached system prompt, resume support, and dry-run mode. | `evals/grade.py` · `evals/queries.json` · `evals/ndcg_results.json` |
| **Agent 7 — Inspector UI** | Built the engineer-facing analytics dashboard: five dataset charts in Tab 1 (all rendered from `data/products.json` at runtime with no backend), and a BM25 vs. rating-sort comparison with diff highlighting in Tab 2. | `frontend/inspector-ui/index.html` |
| **Agent 8 — Research** | Surveyed the information retrieval literature for BM25 best practices: field weighting strategies, stopword handling, tokenisation choices, and known failure modes on semantic and tail queries. Findings informed the field weight configuration in Agent 3. | Research notes (informed `backend/server.py`) |
| **Agent 9 — Landing Page** | Tied all three UIs together: architecture overview, live NDCG score banner (fetched from `evals/ndcg_results.json` on page load), card links to each surface, and tech stack summary. | `frontend/landing/index.html` |

---

## Eval Results

Eval was run on 60 queries using Claude Haiku as the relevance judge (0–3 graded relevance scale, NDCG@10).

### Overall

| Metric | Score |
|---|---|
| **Mean NDCG@10** | **0.9456** |

### By Query Tier

| Tier | NDCG@10 | What this means |
|---|---|---|
| Head | 0.9995 | Single-word queries (`yoga mat`, `headphones`) — near-perfect |
| Torso | 0.9476 | 2–3 word attribute queries — strong |
| Tail | 0.9117 | Long, specific, multi-attribute queries — BM25 starts to struggle |

### By Category

| Category | NDCG@10 |
|---|---|
| Sports | 0.9582 |
| Home | 0.9550 |
| Electronics | 0.9501 |
| Beauty | 0.9361 |
| Fashion | 0.9286 |

---

## Key Architectural Decisions

### Why BM25

BM25 is the standard baseline that every production search system is measured against. It is fast (milliseconds on 5K products), fully interpretable (you can read the scores), and requires no training data. Every improvement in Day 2–4 will be measured as a delta over this number.

### Why This Eval Structure

The query set was sampled and fixed *before* any algorithm was run, which prevents the common mistake of tuning queries to make your algorithm look good. Relevance is judged by Claude Haiku rather than hand-labeled — this is faster and sufficient for a daily-build cadence, but the results are synthetic labels, not human labels. The system acknowledges this and is designed so that the same eval pipeline can re-run against any retrieval algorithm.

Queries are split into head/torso/tail tiers because aggregate NDCG hides the distribution. A system that scores 0.95 overall but 0.63 on tail queries is not the same as one that scores 0.95 uniformly.

### BM25 Failure Modes Observed

- **Tail queries score 0.91 vs. head queries at 0.9995.** Multi-attribute tail queries like *"non-slip extra thick yoga mat for hot yoga and pilates"* dilute BM25 signal — IDF rewards rare tokens but those tokens may not appear in product text.
- **Semantic queries break entirely.** The query *"lightweight waterproof jacket for hiking and travel"* scored 0.63 because BM25 cannot bridge vocabulary gaps. "Hiking jacket" and "outdoor shell" describe the same product but share no tokens.

---

## What Comes Next

| Day | Goal |
|---|---|
| Day 2 | Bi-encoder dense retrieval (sentence-transformers) to fix semantic query failures |
| Day 3 | Hybrid search — BM25 + dense retrieval fused with Reciprocal Rank Fusion |
| Day 4 | Cross-encoder reranker — take the top 50 hybrid results and re-score with a fine-tuned BERT model |

Each day uses the same eval pipeline so scores are directly comparable.

---

## Project Layout

```
.
├── backend/
│   ├── server.py          # FastAPI app + weighted BM25 index
│   └── requirements.txt
├── data/
│   ├── products.json      # 5,000 product records
│   └── products_summary.json
├── evals/
│   ├── grade.py           # LLM-judged NDCG@10 scorer
│   ├── queries.json       # 60-query golden set (head/torso/tail)
│   ├── judgments.json     # Per-query grades from last run
│   └── ndcg_results.json  # Summary scores loaded by landing page
├── frontend/
│   ├── search-ui/         # Shopper search interface
│   ├── inspector-ui/      # Engineer analytics dashboard
│   └── landing/           # Entry point linking all surfaces
└── PLAN.md                # Agent orchestration plan
```
