# Search Evaluation — NDCG@10

Offline evaluation of the BM25 search backend using LLM-judged relevance.

---

## Quick start

```bash
# From repo root:
export ANTHROPIC_API_KEY=sk-ant-...
python evals/grade.py
```

Make sure the backend is running first:

```bash
uvicorn backend.server:app --port 8000
```

---

## Files

| File | Description |
|------|-------------|
| `queries.json` | 60 fixed test queries (12 per category, head/torso/tail) |
| `rubric.md` | Grading rubric used in the LLM prompt |
| `grade.py` | Evaluation script — fetches results, grades them, computes NDCG@10 |
| `judgments.json` | **Output** — per-query results with per-result grades |
| `ndcg_results.json` | **Output** — NDCG@10 scores (mean + per-query + by category/tier) |

---

## How it works

```
queries.json
    │
    ▼
GET /search?q=<query>&limit=10          ← backend running on :8000
    │
    ▼
GET /product/<id>  (×10 per query)      ← fetch description for richer context
    │
    ▼
Claude (claude-haiku-4-5-20251001)      ← one API call per query (all 10 results)
    │   grades each result 0–3
    ▼
NDCG@10 computed per query
    │
    ▼
judgments.json  +  ndcg_results.json
```

**Prompt caching** is enabled on the system-prompt / rubric block (same across all 60 queries). This reduces token costs for the repeated rubric text.

---

## NDCG@10 formula

```
DCG@k  = Σ_{i=1}^{k}  grade_i / log₂(i + 1)

IDCG@k = DCG of the ideal ranking
         (grades sorted descending)

NDCG@k = DCG@k / IDCG@k
         (defined as 0 when IDCG = 0, i.e. all results are grade 0)
```

Relevance grades:

| Grade | Meaning |
|-------|---------|
| 0 | Irrelevant — wrong product type |
| 1 | Partial — related but not what was asked for |
| 2 | Relevant — satisfies the query intent |
| 3 | Perfect — exact match |

---

## CLI options

```
python evals/grade.py [OPTIONS]

Options:
  --backend URL      Search backend URL (default: http://localhost:8000)
  --model  ID        Claude model ID   (default: claude-haiku-4-5-20251001)
  --limit  N         Results to fetch and grade per query (default: 10)
  --dry-run          Skip API calls; use seeded random grades (for CI / smoke testing)
  --resume           Read existing judgments.json and skip already-graded queries
  --no-enrich        Don't fetch /product/:id; use only search-result fields
```

### Dry-run smoke test (no API key required)

```bash
python evals/grade.py --dry-run
```

Produces realistic-shaped output files with seeded random grades so you can
validate the pipeline without spending API credits.

---

## Rerunning / updating

To re-grade a subset of queries, delete those entries from `judgments.json`
and run with `--resume`. Only queries missing from `judgments.json` will be
re-graded.

To grade a completely fresh run, delete `judgments.json` and `ndcg_results.json`
and run `grade.py` without `--resume`.

---

## Known limitations

### LLM-generated judgments, not human-labeled

Relevance grades are assigned by `claude-haiku-4-5-20251001`, not by human
assessors. This has several consequences:

1. **Inconsistency at the margin.** The model may grade identical or very
   similar products differently across queries. Grade 1 vs 2 distinctions
   are especially noisy.

2. **Rubric hallucination.** The model occasionally ignores parts of the
   rubric (e.g., grading on price when instructed not to). The temperature=0
   setting and explicit instructions mitigate this but don't eliminate it.

3. **Description dependence.** Grading quality is limited by the quality of
   the synthetic product descriptions. Descriptions with repetitive or
   templated text may confuse the judge.

4. **No pooling.** Unlike human TREC-style evaluations, there is no pooling
   of results across retrieval systems. Grades are only assigned for the top
   10 BM25 results, so highly relevant documents ranked below position 10
   are never graded (and thus never contribute to NDCG).

5. **Self-referential bias.** Claude generates the product data (via the
   `data-prep` agent) and also grades the results. It may over-grade
   products whose descriptions it recognises as well-formed.

### What these scores are good for

- **Relative comparisons**: Comparing NDCG@10 before and after a retrieval
  change is meaningful even if the absolute number is noisy.
- **Category-level signals**: Systematic low scores in one category reliably
  indicate a retrieval problem there.
- **Development iteration**: Fast feedback during BM25 weight tuning or
  tokeniser changes.

### What they are not

- Human-quality relevance judgments suitable for publication.
- A substitute for A/B testing on real user traffic.

---

## Interpreting scores

| Mean NDCG@10 | Interpretation |
|---|---|
| < 0.30 | Poor — retrieval is largely returning irrelevant results |
| 0.30–0.50 | Weak — some relevant results but ranking is off |
| 0.50–0.70 | Moderate — working retrieval, room for improvement |
| 0.70–0.85 | Good — solid BM25 performance for keyword search |
| > 0.85 | Excellent — approaching semantic-search quality |

BM25 on short, specific queries ("yoga mat", "mascara") typically scores well.
Long tail queries with implicit attributes ("cooling sheets for hot sleepers")
are harder for BM25 and will pull the mean down.
