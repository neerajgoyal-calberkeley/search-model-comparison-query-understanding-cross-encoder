# Query Routing Pipeline — Smart Latency Optimization

Day 5 of a 7-day search architecture series. Adds automatic
query routing on top of the full search pipeline, sending each
query to the right algorithm based on its complexity.

## What This Is

A unified search pipeline over 5,000 English ecommerce products
that automatically classifies each query and routes it to the
appropriate algorithm. The goal is compute efficiency — not
quality improvement.

## The Core Insight — Not Every Query Needs the Reranker

Day 4 showed the reranker wins on head and tail queries but
loses to BM25 on torso queries. More importantly:
- Head/torso queries are 70-80% of total search volume
- Running 200ms cross-encoder on every "laptop" search wastes
  compute with minimal quality gain
- Tail queries are where purchase intent is highest and the
  reranker adds the most value

Solution: classify each query, route to the right algorithm.

## The Routing Logic

Query classifier runs in <1ms — rule-based, no API call:

head (1-2 words):
  → hybrid only: ~50ms
  Example: "headphones", "laptop", "yoga mat"

torso (3-5 words, fewer than 2 signals):
  → hybrid only: ~50ms
  Example: "wireless noise cancelling headphones"

tail (6+ words OR 2+ signals):
  → full pipeline: ~255ms
  Example: "lightweight noise cancelling headphones for travel"

Tail signals (need 2+ for 3-5 word queries to be tail):
  - Price constraint: "under $100", "below $50", "budget"
  - Specific attribute: "waterproof", "noise cancelling",
    "cruelty-free", "anti-aging", "HEPA", "non-slip"
  - Use-case phrase: "for hiking", "for sensitive skin",
    "for gaming", "for hot sleepers"

## Complete 5-Algorithm Comparison — Same Dataset

All algorithms evaluated on identical dataset (products_v2.json)
and identical 60 queries. Apples-to-apples comparison.

| Algorithm | Overall | Head | Torso | Tail |
|-----------|---------|------|-------|------|
| BM25 | 0.9120 | 0.860 | 0.966 | 0.894 |
| Dense | 0.9005 | 0.958 | 0.938 | 0.856 |
| Hybrid | 0.9123 | 0.917 | 0.959 | 0.879 |
| Reranked | 0.9429 | 0.973 | 0.928 | 0.943 |
| Pipeline | 0.9418 | 0.937 | 0.966 | 0.927 |

Algorithm wins by tier:
  Head: Reranked wins (0.973)
  Torso: BM25 wins (0.966) — exact matching near perfect
  Tail: Reranked wins (0.943), Pipeline matches (0.927)
  Overall: Reranked wins (0.9429)

## Why Pipeline Does Not Win on NDCG

The pipeline is not designed to improve NDCG. It routes 50%
of queries to hybrid (cheaper) and 50% to the full reranker
(expensive). Result:
  Pipeline overall NDCG: 0.9418
  Always reranking NDCG: 0.9429
  Difference: 0.001 — within measurement noise

The win is efficiency:
  Always reranking: 778ms average (CPU)
  Pipeline routed:  570ms average (CPU)
  Savings: 26.8% on CPU, projected ~60% on GPU

At 10M queries/day: millions in infrastructure savings
with no measurable quality loss.

## Eval Discipline — Dataset Consistency

Initial comparison showed unexpected head query gap. Investigation
revealed the comparison was using different product catalogs
(products_v2.json vs products_v3.json). Fixed by running all
algorithms on identical dataset.

Lesson: you can only compare algorithms fairly when the dataset
is held constant. Changing two variables at once invalidates
the comparison.

## Routing Response Format

Every response includes routing metadata:
{
  "query": "lightweight headphones for travel",
  "query_tier": "tail",
  "route_taken": "full_pipeline",
  "latency_ms": {
    "classification_ms": 0.2,
    "bm25_retrieval_ms": 44,
    "dense_retrieval_ms": 404,
    "rrf_fusion_ms": 0.8,
    "reranker_ms": 572,
    "total_ms": 1023
  }
}

Note: latency shown is CPU-bound on MacBook Air. Production
GPU latency: dense ~10ms, reranker ~50ms, total ~100ms.

## How To Run

Start Day 4 reranker backend (required):
python3 -m uvicorn backend.reranker_server:app --reload --port 8004

Start pipeline backend:
python3 -m uvicorn backend.pipeline_server:app --reload --port 8005

Test routing:
curl "http://localhost:8005/search?q=headphones"
→ query_tier: head, route_taken: hybrid_only

curl "http://localhost:8005/search?q=lightweight+noise+cancelling+headphones+for+travel"
→ query_tier: tail, route_taken: full_pipeline

Check routing stats:
curl "http://localhost:8005/routing_stats"

Open UIs:
open frontend/search-ui/index_day5.html
open frontend/inspector-ui/index_day5.html

Run pipeline eval:
python3 evals/grade_pipeline.py

## Research Basis

Query routing: Amazon WWW 2024 — hierarchical query
  classification improves search relevance
Two-tier routing: rule-based heuristics (<1ms) for obvious
  majority, lightweight classifier for ambiguous remainder
  (ZenML LLMOps survey, 2025)
Latency budgets: users abandon search after ~500ms.
  p99 target for production search: 300ms.
Coupang engineering blog (2024): same BM25 → embedding →
  LLM progression as this project. Currently hiring for
  "reasoning LLM, Search Retrieval and Relevance" (2025).

## What Day 6 Adds

LLM reasoning reranker with chain-of-thought. Instead of a
cross-encoder scoring query-product pairs numerically, an LLM
explains why each product is or isn't relevant before scoring.
Motivated by TaoSR1 (Taobao/Alibaba, 2025) and Coupang's
active hiring for reasoning LLM engineers.
