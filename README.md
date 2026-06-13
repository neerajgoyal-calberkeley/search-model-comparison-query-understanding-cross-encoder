# Bi-Encoder Dense Retrieval — NDCG Delta Over BM25

Day 2 of a 7-day search architecture series. Upgrades the Day 1 
BM25 baseline to a multilingual bi-encoder using 
sentence-transformers and FAISS vector search.

## What This Is

A semantic search system over 5,000 Korean ecommerce products,
built using 9 AI agents running in parallel. Demonstrates where
bi-encoder dense retrieval beats BM25 — and where it doesn't.

## The Core Upgrade — Bi-Encoder Dense Retrieval

BM25 matches exact keywords. The bi-encoder understands meaning.

How it works:
- Two neural networks share the same architecture
- Product encoder: runs offline, encodes all 5,000 products
  into 768-dimensional vectors, stored in FAISS index
- Query encoder: runs at search time, encodes the query
- FAISS finds nearest product vectors by cosine similarity
- Similar meanings land near each other regardless of words or language

Model: paraphrase-multilingual-MiniLM-L12-v2
- Supports 50+ languages including Korean, Mandarin, English
- Products encoded offline in ~3 minutes
- Query encoded at search time in ~5ms

## Why Korean — The Real Test

BM25 was designed for English keyword matching. On Korean:
- Hangul characters don't exist in an English-trained index
- BM25 scores near zero on Korean queries
- Bi-encoder handles Korean natively through multilingual training

Results:
| Algorithm | NDCG@10 on Korean |
|-----------|-------------------|
| BM25 | 0.0932 |
| Bi-encoder | 0.4291 |
| Delta | +0.3359 |

## The Fair English Comparison

Same dataset, same queries, only the algorithm changes:

| Algorithm | Overall | Head | Torso | Tail |
|-----------|---------|------|-------|------|
| BM25 | 0.9414 | 1.000 | 0.935 | 0.911 |
| Bi-encoder | 0.8846 | 0.863 | 0.914 | 0.874 |

BM25 wins on English — exact matching is hard to beat when
language and vocabulary align. Bi-encoder wins on:
- Semantic tail queries: "road cycling helmet lightweight" +0.33
- Cross-language queries: Korean queries against Korean products

## Key Finding — The Dumbbell Case

"Dumbbells" query: BM25 scored 1.0, bi-encoder scored 0.0.
Investigation revealed the synthetic dataset had products like
"CamelBak Dumbbells" — wrong brand, coherent name. BM25 matched
the keyword blindly. Bi-encoder correctly identified the product
wasn't semantically a dumbbell. Data quality problem, not algorithm.

## Eval Improvements — Batch Grading

First eval run: 1,200 API calls, 40% failure rate from rate limits.
Fixed with batch grading: one API call grades all 10 results
simultaneously. 120 total calls, near-zero failure rate.

## How To Run

Install dependencies:
pip3 install -r backend/requirements.txt
pip3 install -r backend/requirements_day2.txt
