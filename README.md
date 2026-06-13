# Cross-Encoder Reranker — Two-Stage Search Pipeline

Day 4 of a 7-day search architecture series. Adds a cross-encoder
reranker as a second stage on top of hybrid RRF retrieval,
tested on a richer English v2 product dataset.

## What This Is

A two-stage search system over 5,000 English ecommerce products,
built using 9 AI agents running in parallel. The cross-encoder
reranker corrects the ranking order that hybrid retrieval gets
approximately right but not perfectly right.

## The Core Upgrade — Cross-Encoder Reranking

Bi-encoder (Days 2-3): encodes query and product SEPARATELY
  query → vector A
  product → vector B
  score = cosine(A, B)
  Products pre-computed offline — fast at query time
  Query and product never interact directly

Cross-encoder (Day 4): encodes query and product TOGETHER
  [query] [SEP] [product description] → relevance score
  Every query token attends to every product token
  Much richer signal — but cannot be pre-computed

Why you cannot pre-compute cross-encoder scores:
The cross-encoder needs the query, which only exists at search
time. Bi-encoder products can be pre-computed because they
don't depend on the query. Cross-encoder query-product pairs
are unique every search — nothing can be computed in advance.

## Two-Stage Architecture

Stage 1 — Hybrid RRF retrieval (~50ms):
  BM25 top 100 + Dense top 100 → RRF fusion → top 50 candidates

Stage 2 — Cross-encoder reranking (~200ms):
  Score each of 50 candidates against query
  4ms per pair x 50 pairs = ~200ms on CPU
  Re-sort by reranker score → top 20 final results

Total: ~250ms end to end

Why 50 candidates:
  Search abandoned after ~500ms total
  Minus network, rendering, business rules: ~400ms for search
  Minus hybrid 50ms: ~350ms for reranker
  350ms / 4ms per pair = ~87 pairs max
  50 is conservative with safety margin

Model: cross-encoder/ms-marco-MiniLM-L-6-v2
- Trained on MS MARCO passage ranking dataset
- English-only — correct for English v2 dataset
- ~4ms per query-product pair on CPU
- ~30ms on GPU in production

## Four-Way Eval Results — NDCG@10

| Algorithm | Overall | Head | Torso | Tail |
|-----------|---------|------|-------|------|
| BM25 | 0.9120 | 0.860 | 0.966 | 0.894 |
| Dense | 0.9005 | 0.958 | 0.938 | 0.856 |
| Hybrid | 0.9123 | 0.917 | 0.959 | 0.879 |
| Reranked | 0.9429 | 0.973 | 0.928 | 0.943 |

Reranker wins: head (+0.056 over hybrid) and tail (+0.064)
BM25 wins: torso (0.966) — exact matching still best on
           medium-length queries with clear keywords

## The iPhone Charger Finding

Query: "iphone charger"
BM25: returned body lotion — complete token mismatch
Dense: returned Sennheiser charging pad — semantically close
Reranked: returned Apple Wireless Charging Pad — rank 1

The cross-encoder saw "iPhone" and "Apple" in the same sequence
and inferred brand relationship. Impossible for BM25 (no token
overlap) or bi-encoder (encoded separately). Only the cross-encoder
reading both together could make this inference.

## Why Reranker Loses on Torso

Torso queries like "waterproof rain jacket men" are well-served
by BM25 exact matching (0.966). The cross-encoder adds semantic
signal that introduces noise on queries where keyword matching
is already near-perfect. The reranker's value is concentrated
on complex tail queries and head queries where brand/semantic
inference matters.

## How To Run

Install dependencies:
pip3 install -r backend/requirements_day4.txt

Start reranker backend:
python3 -m uvicorn backend.reranker_server:app --reload --port 8004

Open UIs:
open frontend/search-ui/index.html
open frontend/inspector-ui/index_day4.html

Run four-way eval:
python3 evals/grade_fourway.py

## Research Basis

Cross-encoder reranking: arXiv 2403.10407 — cross-encoders
  match GPT-4 reranking quality at fraction of cost
DISKCO (Amazon, WWW 2024): cross-encoder and bi-encoder
  architecturally connected through distillation.
  Best bi-encoders trained by distilling cross-encoder signals.
SIGIR 2025 early exit: layer-skipping cuts cross-encoder
  latency 30-50% with minimal accuracy loss
MS MARCO benchmark: standard passage ranking dataset used
  to train cross-encoder/ms-marco-MiniLM-L-6-v2

## What Day 5 Fixes

The reranker improves quality but adds 200ms to every query.
70-80% of queries are head/torso queries where the reranker
adds little value. Day 5 adds automatic query routing —
sending head/torso queries to hybrid at 50ms and only sending
tail queries through the full reranker pipeline at 250ms.
Same quality where it matters, 26.8% lower average latency.
