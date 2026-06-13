# BM25 Ecommerce Search — 8-Agent AI System

Day 1 of a 7-day search architecture series. Builds a complete 
ecommerce search stack from scratch using 8 AI agents running 
in parallel.

## What This Is

A working keyword search system over 5,000 English ecommerce 
products, built in 2.5 hours using 8 specialized AI agents. 
This is the baseline — every subsequent day's algorithm is 
measured against it.

## The 8 Agents

| Agent | Role | Output |
|-------|------|--------|
| Agent 1 | Orchestrator | PLAN.md — task decomposition |
| Agent 2 | Data prep | data/products.json — 5,000 English products |
| Agent 3 | Search backend | BM25 REST API on port 8000 |
| Agent 4 | Search UI | frontend/search-ui/index.html |
| Agent 5 | Intelligent search | Query parsing, filter extraction |
| Agent 6 | Evals | Golden dataset, NDCG@10 scorer |
| Agent 7 | Inspector UI | Dataset distribution, algo comparison |
| Agent 8 | Research | Best practices from arXiv |
| Agent 9 | Landing page | frontend/landing/index.html |

## The Algorithm — BM25

BM25 (Best Match 25) is a ranking function that scores documents
by term frequency and inverse document frequency. It is the 
industry baseline — every search system is benchmarked against it.

Key properties:
- Pure math — no neural network, no training, no GPU needed
- Splits text into tokens, matches exact keywords
- Penalizes long documents, rewards rare terms
- Fast: indexes 5,000 products in ~120ms

Failure modes:
- "Cozy winter footwear" scores zero on "warm insulated boots"
  — no token overlap despite identical meaning
- Breaks completely on Korean and Mandarin without
  language-specific tokenizers

## Three UI Surfaces

Search UI: shoppers search 5,000 products using keyword search
Inspector UI: engineers analyze dataset distribution and NDCG results
Landing page: entry point linking all surfaces

## Eval Results — NDCG@10

| Tier | NDCG@10 | Notes |
|------|---------|-------|
| Overall | 0.9414 | Strong baseline |
| Head | 0.9995 | Near perfect on single-word queries |
| Torso | 0.9476 | Good on 3-5 word queries |
| Tail | 0.9117 | Degrades on complex semantic queries |

Best category: Sports (0.9582)
Worst category: Fashion (0.9286)

Worst individual query: "lightweight waterproof jacket for hiking 
and travel" — NDCG 0.63. BM25 matched "lightweight" and 
"waterproof" but missed the jacket intent entirely. This failure 
directly motivates Day 2's semantic search upgrade.

## Eval Methodology

- 60 fixed test queries (12 per category)
- Queries sampled BEFORE running any algorithm
- LLM-as-judge grading: 0=not relevant, 1=partial,
  2=relevant, 3=perfect
- Metric: NDCG@10 — position-weighted ranking quality
- Honest limitation: LLM grades are synthetic, not human labels.
  Valid for relative comparison, not absolute quality claims.

## How To Run

Install dependencies:
pip3 install -r backend/requirements.txt

Start backend:
python3 -m uvicorn backend.server:app --reload --port 8000

Open search UI:
open frontend/search-ui/index.html

Run evals:
python3 evals/grade.py

## Key Architectural Decision — Why BM25 First

BM25 is the baseline every production search system is measured 
against. Starting here forces honest measurement: any upgrade 
must beat 0.9414 NDCG on English to be worth the complexity cost.

## What Day 2 Fixes

BM25 scores near-zero on Korean because Hangul tokens don't 
exist in an English-trained index. Day 2 replaces BM25 with a 
multilingual bi-encoder that handles Korean, Mandarin, and 
English natively.

## Research Basis

BM25: Robertson & Zaragoza, Foundations and Trends in 
Information Retrieval, 2009
