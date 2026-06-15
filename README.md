# LLM vs. Cross-Encoder Rerankers with Multi-Agent Search Stack

A production-grade ecommerce search system built using 9 AI agents 
running in parallel. Compares LLM reasoning rerankers against 
cross-encoder rerankers across a full search stack: BM25 → 
bi-encoder → hybrid RRF → cross-encoder → LLM chain-of-thought.

## What This Is

A complete search stack that progressively adds retrieval and 
reranking layers, culminating in a head-to-head comparison between 
a cross-encoder reranker (ms-marco-MiniLM-L-6-v2) and an LLM 
reasoning reranker (claude-haiku) using chain-of-thought prompting.

Built using 9 specialized AI agents running in parallel — each 
owning one slice of the system: data preparation, backend server, 
search UI, intelligent search, evals, inspector UI, research, 
landing page, and orchestration.

## The Search Stack

### Layer 1 — BM25 Keyword Search
- Algorithm: BM25 with whitespace tokenization
- Dataset: 5,000 English products
- NDCG@10: 0.9414 overall, 0.9995 head, 0.9117 tail
- Failure mode: semantic queries score near zero.
  "Cozy winter footwear" scores 0 against "warm insulated boots"

### Layer 2 — Bi-Encoder Dense Retrieval
- Model: paraphrase-multilingual-MiniLM-L12-v2 + FAISS
- Dataset: 5,000 Korean products
- BM25 on Korean: 0.0932 (broken without Korean tokenizer)
- Bi-encoder on Korean: 0.4291
- Fix: multilingual transformer handles 50+ languages natively

### Layer 3 — Hybrid RRF Retrieval
- Algorithm: BM25 + bi-encoder fused with Reciprocal Rank Fusion
- Dataset: 5,000 Mandarin products with jieba tokenization
- RRF formula: score = 1/(60+rank_bm25) + 1/(60+rank_dense)
- Tail query improvement: 0.876 → 0.963 NDCG
- Research: arXiv 2401.04055 — 5.8x Recall@10 over dense-only

### Layer 4 — Cross-Encoder Reranker (Cross-Encoder Baseline)
- Model: cross-encoder/ms-marco-MiniLM-L-6-v2
- Two-stage: hybrid top 50 → cross-encoder rerank → top 20
- Latency: ~50ms hybrid + ~200ms reranker = ~250ms total
- Four-way NDCG@10:
  BM25: 0.9120 | Dense: 0.9005 | Hybrid: 0.9123 | Reranked: 0.9429
- Key finding: reranker inferred Apple brand relationship from
  "iPhone charger" query — promoted Apple charging pad from
  hybrid rank 8 to rank 1 through joint query-product encoding

### Layer 5 — Query Routing Pipeline
- Routes head/torso queries to hybrid (~50ms)
- Routes tail queries to full reranker pipeline (~255ms)
- Pipeline NDCG: 0.9418 vs always-reranking 0.9429 (-0.001)
- Latency savings: 26.8% on CPU, projected ~60% on GPU
- Key finding: routing doesn't hurt quality —
  pipeline matches reranked within measurement noise

### Layer 6 — LLM Reasoning Reranker (this repo's focus)
- Model: claude-haiku-4-5-20251001
- Chain-of-thought: decompose query → check each criterion →
  use world knowledge for brand attributes → score 0-3
- Latency: ~50ms hybrid + ~8,000ms LLM = ~8,000ms total (CPU)
- Eval: 30 tail queries, cross-encoder vs LLM head-to-head

## Head-to-Head Eval Results — 30 Tail Queries, NDCG@10

| Algorithm | NDCG@10 | Avg Latency |
|-----------|---------|-------------|
| Cross-Encoder | 0.9402 | ~250ms |
| LLM Reasoning | 0.9271 | ~8,000ms |
| Delta | -0.013 | +7,750ms |

Cross-encoder wins on both quality and latency.

### Where LLM Reranker wins (+0.1 to +0.2 NDCG):
- "slim laptop under 1.5kg for programming 10 hour battery" +0.197
- "adjustable dumbbells for small home gym space saving" +0.128
- "true wireless earbuds with active noise cancellation 8 hour battery" +0.127
- "men's leather boots for hiking waterproof durable" +0.116
- "slim fit chinos for office wear breathable cotton" +0.116

These are multi-attribute queries with 4+ specific criteria where
LLM criteria decomposition correctly identifies and checks each
requirement independently.

### Where Cross-Encoder wins:
- "espresso machine for home with milk frother" -0.191
- "organic cruelty-free vitamin C serum for hyperpigmentation" -0.153
- "waterproof trail running shoes wide feet under $120" -0.127

## Why LLM Reranker Needs Further Investment to Outperform Cross-Encoder

**1. Zero-shot LLM without fine-tuning doesn't beat a domain-trained cross-encoder.**
The cross-encoder was trained on MS MARCO — millions of query-document 
relevance pairs. It has learned what ecommerce relevance looks like 
at scale. Zero-shot Claude has general intelligence but no domain 
adaptation to ecommerce search patterns.

**2. The cross-encoder trained on MS MARCO already captures most relevant signals.**
Attributes like waterproof, lightweight, battery life, and use cases 
are well-represented in MS MARCO training data. The cross-encoder 
already handles these without needing explicit reasoning steps.

**3. LLM world knowledge adds reasoning transparency but not necessarily accuracy.**
The LLM correctly reasons about criteria but on a synthetic product 
catalog with fictional brands, its world knowledge cannot activate. 
"TruSkin Vitamin C Serum" has no real-world brand history for the 
LLM to draw on. On a real catalog with brands like Sony, The Ordinary, 
and Patagonia, world knowledge would provide genuine signal.

**4. The production case for LLM reranking is training data generation, not live reranking.**
LLM grades with visible reasoning replace expensive human raters. 
These grades train the cross-encoder to be better — this is exactly 
what Amazon's DISKCO paper (WWW 2024) demonstrates. The LLM 
teaches the cross-encoder to be better — this is exactly 
what Amazon's DISKCO paper (WWW 2024) demonstrates. The LLM 
teaches, the cross-encoder deploys. TaoSR1 (Taobao/Alibaba, 
arXiv 2508.12365, 2025) shows the production path: fine-tune 
an LLM with chain-of-thought reasoning on domain-specific 
ecommerce data, then deploy with RL alignment (DPO + GRPO).

## The 9 Agents

| Agent | Role | Output |
|-------|------|--------|
| Agent 1 | Orchestrator | Architecture plan, task decomposition |
| Agent 2 | Data prep | 5,000 English products with rich attributes |
| Agent 3 | Search backend | Full stack backend — BM25 through LLM reranker |
| Agent 4 | Search UI | Shopper-facing interface with algorithm toggle |
| Agent 5 | Intelligent search | Query routing classifier |
| Agent 6 | Evals | Golden dataset, NDCG@10, CE vs LLM comparison |
| Agent 7 | Inspector UI | Engineer analytics, reasoning viewer |
| Agent 8 | Research | arXiv papers, Coupang engineering blog |
| Agent 9 | Landing page | Architecture narrative |

## Three UI Surfaces

Search UI: Two-column comparison — cross-encoder results left,
LLM reasoning results right. Criteria chips show query 
decomposition. Full reasoning text visible per result.

Inspector UI: NDCG comparison charts, latency tradeoff 
visualization, live reasoning viewer, per-query winner table.

Landing page: Full architecture narrative from BM25 baseline
through LLM reranker with eval results.

## How To Run

Install dependencies:
pip3 install -r backend/requirements_day4.txt
pip3 install -r backend/requirements_day6.txt

Start cross-encoder backend:
python3 -m uvicorn backend.reranker_server:app --reload --port 8004

Start LLM reranker backend:
python3 -m uvicorn backend.llm_reranker_server:app --reload --port 8006

Open search UI:
open frontend/search-ui/index_day6.html

Open inspector UI:
open frontend/inspector-ui/index_day6.html

Run CE vs LLM eval (30 tail queries, ~15 minutes):
python3 evals/grade_llm_rerank.py

## Research Basis

TaoSR1: Dong et al., Taobao/Alibaba, arXiv 2508.12365, 2025
  — reasoning LLM for ecommerce relevance with SFT+DPO+GRPO
DISKCO: Amazon, WWW 2024
  — cross-encoder distillation, LLM grades as training labels
LLM vs cross-encoder: arXiv 2403.10407
  — cross-encoders match GPT-4 quality in-domain at lower cost
Synthetic evals: arXiv 2405.07767
  — LLM-as-judge within 5% of human labels
Coupang engineering blog, 2024
  — embedding retrieval augmenting term matching,
    experimenting with fine-tuned LLMs for search quality
Coupang job posting, 2025
  — "reasoning LLM, Search Retrieval and Relevance"
RRF: Cormack et al. 2009, OpenSearch 2024
Hybrid retrieval: arXiv 2401.04055 — 5.8x Recall@10
BM25: Robertson and Zaragoza, 2009
MS MARCO: Bajaj et al. 2016 — benchmark for cross-encoder training
