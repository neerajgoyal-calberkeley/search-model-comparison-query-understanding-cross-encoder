# Hybrid RRF Search — Mandarin Dataset

Day 3 of a 7-day search architecture series. Combines BM25 and 
bi-encoder dense retrieval using Reciprocal Rank Fusion (RRF),
tested on a Mandarin Chinese product dataset.

## What This Is

A hybrid search system over 5,000 Mandarin ecommerce products,
built using 9 AI agents running in parallel. Demonstrates that
neither BM25 nor bi-encoder alone is optimal — combining them
with RRF outperforms both on tail queries.

## The Core Upgrade — Hybrid Retrieval with RRF

Day 1 BM25 wins on exact keyword matches.
Day 2 bi-encoder wins on semantic and cross-language queries.
Day 3 asks: can we get the best of both?

Answer: yes, with Reciprocal Rank Fusion.

How RRF works:
- Run BM25 → get top 100 products ranked by keyword score
- Run bi-encoder → get top 100 products ranked by cosine similarity
- For each product compute: 1/(60+rank_bm25) + 1/(60+rank_dense)
- Re-sort by RRF score — products strong in both rise to the top
- Return top 20

Why RRF works:
- Scale-independent: BM25 scores are unbounded, cosine is 0-1
  Adding them directly means BM25 always dominates
  RRF uses only ranks — scale doesn't matter
- Zero training data required
- Backed by Cormack et al. 2009, adopted by OpenSearch 2024

Why top 100 from each before fusion:
A product might be rank 85 in BM25 but rank 2 in bi-encoder.
Taking only top 20 from each would miss it entirely.
Taking 100 gives RRF enough to work with.

## Why Mandarin — The Hardest Case for BM25

Mandarin has no spaces between words. Without jieba tokenization:
  "无线耳机" → one giant unsearchable token
With jieba:
  "无线耳机" → ["无线", "耳机"] — two matchable tokens

jieba is a Chinese word segmentation library that inserts the
word boundaries BM25 needs. Without it, BM25 is essentially
broken on Mandarin. With it, BM25 becomes competitive again.

## Three-Way Eval Results — NDCG@10

| Algorithm | Overall | Head | Torso | Tail |
|-----------|---------|------|-------|------|
| BM25 + jieba | 0.9239 | 0.999 | 0.896 | 0.876 |
| Bi-encoder | 0.8094 | 0.777 | 0.862 | 0.790 |
| Hybrid RRF | 0.9139 | 0.920 | 0.859 | 0.963 |

Key finding: Hybrid wins decisively on tail queries (0.963 vs 0.876).
BM25 wins on head queries (0.999) — exact matching near perfect
on simple one-word queries. The real value of hybrid is tail.

## The Surprising Finding — RRF Rescues Zero-Score Queries

Query: "进口牛皮软底舒适平跟女士工作鞋"
(imported leather soft-sole comfortable flat women's work shoes)
BM25: 0.000 — complete failure
Dense: 0.000 — complete failure
Hybrid: 0.855 — rescued through combination effect

Both algorithms individually failed. But they failed on different
products. RRF promoted the products both found to some degree,
which happened to be partially relevant. Two unreliable signals
combined into one useful signal.

## Why Hybrid Does Not Always Beat BM25

With jieba tokenization BM25 is already near-perfect on head
queries (0.999). Adding dense signal via RRF slightly dilutes
this — dense introduces noise on simple queries where BM25 is
already optimal. The hybrid advantage is concentrated on tail.

This directly motivates Day 5's query routing: send head queries
to BM25/hybrid at 50ms, send tail queries to the full reranker
pipeline at 255ms.

## How To Run

Install dependencies:
pip3 install -r backend/requirements.txt
pip3 install -r backend/requirements_day2.txt
pip3 install jieba

Start hybrid backend (Mandarin):
python3 -m uvicorn backend.hybrid_server:app --reload --port 8003

Open UIs:
open frontend/search-ui/index_hybrid.html
open frontend/inspector-ui/index_day3.html

Run three-way eval:
python3 evals/grade_hybrid.py

## Research Basis

RRF: Cormack, Clarke, Buettcher. SIGIR 2009.
     "Reciprocal Rank Fusion outperforms Condorcet and
      individual rank learning methods"
Hybrid retrieval: arXiv 2401.04055 — 5.8x Recall@10 over
     dense-only on MS MARCO benchmark
Chinese tokenization: jieba — standard Chinese NLP library
BGE-M3: arXiv 2402.03216 — unified dense+sparse+multi-vector
     for 100+ languages (production upgrade path)

## What Day 4 Fixes

Hybrid RRF gets the right products into the top 50. But the
ranking order within those 50 is still imperfect. A product
at hybrid rank 22 might be more relevant than hybrid rank 1.
Day 4 adds a cross-encoder reranker that sees query and product
together — correcting the ranking order with high accuracy.
