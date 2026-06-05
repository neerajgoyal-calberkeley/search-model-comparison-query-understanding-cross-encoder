# Search System Best Practices — Research Grounding

> Compiled: 2026-06-04  
> Purpose: Ground architectural decisions in current literature (2023–2025).  
> Each section: 1–2 papers or engineering posts, key takeaway, and an interview-ready quote.

---

## 1. Bi-Encoder Dense Retrieval for E-commerce Search

### Paper 1
**Title:** DISKCO: Disentangling Knowledge from Cross-Encoder to Bi-Encoder  
**Authors:** Ankith MS et al. (Amazon)  
**Year:** 2024  
**Source:** [ACM WWW '24 Companion](https://dl.acm.org/doi/10.1145/3589335.3648333) | [Amazon Science](https://www.amazon.science/publications/diskco-disentangling-knowledge-from-cross-encoder-to-bi-encoder)

**Key Takeaway:**  
Bi-encoders are fast enough for ANN retrieval at scale but suffer a quality gap versus cross-encoders because they cannot model query–document interaction. DISKCO closes this gap via knowledge distillation that transfers not just prediction scores but also the cross-attention weights from the cross-encoder into the student bi-encoder. This gives the bi-encoder richer contextual cues at training time without adding any inference latency, yielding up to 2% improvement over vanilla score-based distillation on e-commerce product search.

**Interview Quote:**  
> "DISKCO combines the benefits of independent encoding for low-latency applications with the knowledge acquired from cross-encoders, resulting in improved performance … experiments show DISKCO outperforms traditional knowledge distillation methods by up to 2%."

---

### Paper 2
**Title:** Dense Text Retrieval Based on Pretrained Language Models: A Survey  
**Authors:** Zhao et al.  
**Year:** 2024  
**Source:** [ACM Transactions on Information Systems](https://dl.acm.org/doi/full/10.1145/3637870)

**Key Takeaway:**  
This survey establishes the canonical two-tower bi-encoder as the workhorse of modern dense retrieval: queries and documents are encoded independently, similarity is computed with dot-product or cosine, and candidate lists are retrieved via ANN search (FAISS, HNSW). Fine-tuning with contrastive loss (e.g., Multiple Negatives Ranking Loss) on domain-specific pairs is the standard recipe for adapting a general-purpose model to e-commerce queries.

**Interview Quote:**  
> "Bi-encoder architectures adopt a two-tower design, learning separate semantic representations for queries and texts, with relevance scores computed via similarity functions—enabling efficient large-scale retrieval through pre-computed document embeddings."

---

## 2. Hybrid Retrieval: BM25 + Dense

### Paper 1
**Title:** Sparse Meets Dense: A Hybrid Approach to Enhance Scientific Document Retrieval  
**Authors:** (arXiv 2401.04055)  
**Year:** 2024  
**Source:** [arxiv.org/abs/2401.04055](https://arxiv.org/abs/2401.04055)

**Key Takeaway:**  
Neither BM25 (great for exact-match, rare terms, OOV) nor dense retrieval (great for semantic paraphrase, synonym) alone is optimal. Simple weighted fusion of the two achieves up to **5.8× improvement in Recall@10** on MS MARCO compared to dense-only retrieval. The complementary strengths are well-documented on the BEIR benchmark: BM25 dominates on keyword-heavy domains; dense models win on semantic-similarity tasks.

**Interview Quote:**  
> "Simple weighted fusion of dense and sparse retrieval achieves up to 580% improvement (5.8×) in Recall@10 on MS MARCO over dense-only retrieval."

---

### Engineering Post
**Title:** Hybrid Retrieval: Combining Sparse and Dense Methods for Effective Information Retrieval  
**Author:** Michael Brenndoerfer  
**Year:** 2024  
**Source:** [mbrenndoerfer.com](https://mbrenndoerfer.com/writing/hybrid-retrieval-combining-sparse-dense-methods-effective-information-retrieval)

**Key Takeaway:**  
In practice, BM25 handles brand names, model numbers, and SKU codes (exact match signals critical in e-commerce) while dense retrieval handles "comfortable running shoes" → semantically similar products. The post benchmarks several fusion strategies and recommends starting with equal weighting or RRF before investing in learned weights, because gains from simple fusion are large and easily validated.

**Interview Quote:**  
> "By 2024, sparse retrieval methods like BM25 demonstrated effectiveness for exact keyword matching and efficient first-stage retrieval, while dense neural methods showed remarkable gains on semantic similarity tasks—motivating hybrid pipelines as the production default."

---

## 3. Reciprocal Rank Fusion (RRF) for Score Fusion

### Paper (Original + Modern Context)
**Title:** Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods  
**Authors:** Cormack, Clarke, Buettcher  
**Year:** 2009 (still the canonical reference; validated repeatedly through 2024)  
**Source:** [OpenSearch blog on RRF](https://opensearch.org/blog/introducing-reciprocal-rank-fusion-hybrid-search/) | [RRF for Hybrid Search overview](https://apxml.com/courses/advanced-vector-search-llms/chapter-3-hybrid-search-approaches/rrf-fusion-algorithms)

**Key Takeaway:**  
RRF formula: `score(d) = Σ 1/(k + rank(d))` where `k=60` is the standard damping constant. It is purely rank-based (score-scale agnostic), requires zero labeled training data, and outperforms CombSUM, CombMNZ, and many learn-to-rank approaches in zero-shot settings. The 2009 paper showed it beat every individual learned ranker on LETOR 3 (p < 0.003). It is now the default fusion method in OpenSearch, Elasticsearch, and Weaviate for hybrid BM25+vector search.

**Interview Quote:**  
> "RRF outperforms many classic and complex fusion rules, including CombSUM, CombMNZ, and Condorcet voting, especially with small or medium list ensembles and in zero-shot or resource-constrained settings … [it] remains an excellent first-line fusion method, while learned strategies should be preferred when modest tuning data are available."

---

### Engineering Post
**Title:** Advanced RAG — Understanding Reciprocal Rank Fusion in Hybrid Search  
**Author:** Guillaume Laforge  
**Year:** 2026  
**Source:** [glaforge.dev](https://glaforge.dev/posts/2026/02/10/advanced-rag-understanding-reciprocal-rank-fusion-in-hybrid-search/)

**Key Takeaway:**  
Covers practical RRF implementation in RAG pipelines: RRF is applied after multiple base retrievers (BM25, vector, keyword variants) independently return ranked lists; results are merged and sorted descending by RRF score. The damping parameter `k` can be tuned—lower `k` rewards high-rank results more aggressively. The post shows RRF consistently beats single-retriever baselines in answer completeness for multi-hop questions.

---

## 4. Cross-Encoder Reranking

### Paper 1
**Title:** A Thorough Comparison of Cross-Encoders and LLMs for Reranking SPLADE  
**Authors:** Formal et al.  
**Year:** 2024  
**Source:** [arxiv.org/abs/2403.10407](https://arxiv.org/abs/2403.10407)

**Key Takeaway:**  
Evaluated on TREC Deep Learning (in-domain) and BEIR / LoTTE (out-of-domain), cross-encoder rerankers remain highly competitive with GPT-4 zero-shot reranking despite being orders of magnitude cheaper to run. GPT-4 leads on zero-shot out-of-domain tasks; open LLMs under-perform GPT-4 but beat smaller cross-encoders under some prompt constraints. The key engineering insight: use a cross-encoder as a cheap, high-quality reranker for the top-100 candidates from your retrieval stage; only upgrade to LLM-reranking when domain generalization is critical and budget allows.

**Interview Quote:**  
> "Cross-encoders remain competitive against LLM-based re-rankers – in addition to being way more efficient … while GPT-4 demonstrates impressive zero-shot performance, traditional cross-encoders remain very competitive."

---

### Paper 2
**Title:** Efficient Re-ranking with Cross-encoders via Early Exit  
**Authors:** (SIGIR 2025)  
**Year:** 2025  
**Source:** [ACM SIGIR 2025](https://dl.acm.org/doi/10.1145/3726302.3729962)

**Key Takeaway:**  
Cross-encoder reranking bottleneck is latency: every query-document pair must pass through a full forward pass. Early-exit techniques allow the model to skip remaining transformer layers when confidence is already high, cutting inference cost by 30–50% with negligible quality loss. This is the current frontier for making cross-encoder reranking practical for high-QPS production search.

**Interview Quote:**  
> "Early exit techniques allow cross-encoders to skip remaining layers when confidence is high, cutting inference cost substantially while maintaining ranking quality."

---

## 5. Multilingual Search Models

### Paper
**Title:** Multilingual E5 Text Embeddings: A Technical Report  
**Authors:** Wang et al. (Microsoft)  
**Year:** 2024  
**Source:** [arxiv.org/abs/2402.05672](https://arxiv.org/abs/2402.05672) | [HuggingFace](https://huggingface.co/papers/2402.05672)

**Key Takeaway:**  
mE5 (multilingual E5) trains embedding models in a two-stage pipeline: (1) weakly-supervised contrastive pre-training on 1 billion multilingual text pairs, then (2) supervised fine-tuning on high-quality labeled data. The resulting models (small/base/large) significantly outperform mDPR (which was directly fine-tuned on MIRACL training data) in both nDCG@10 and Recall across 16 languages. The instruction-tuned variant `mE5-large-instruct` (trained with synthetic data) even surpasses LaBSE on bitext mining for low-resource languages — directly relevant for Korean product search.

**Interview Quote:**  
> "mE5 models significantly outperform mDPR, which has been fine-tuned on the MIRACL training set, in both nDCG@10 and recall metrics … the instruction-tuned mE5-large-instruct notably surpassed LaBSE, a model tailored for bitext mining, highlighting the value of instruction tuning and synthetic data across languages including low-resource ones."

---

### Additional Reference
**Model:** `intfloat/multilingual-e5-base` on HuggingFace  
**Source:** [huggingface.co/intfloat/multilingual-e5-base](https://huggingface.co/intfloat/multilingual-e5-base)  
The production-ready checkpoint. For Korean e-commerce, prefix queries with `"query: "` and documents with `"passage: "` per the model's instruction format. Supports 100+ languages; 278M parameters; 512-token context.

---

## 6. Search Eval Methodology (NDCG, Golden Datasets)

### Paper 1
**Title:** Synthetic Test Collections for Retrieval Evaluation  
**Authors:** Rahmani et al.  
**Year:** 2024 (SIGIR '24)  
**Source:** [arxiv.org/pdf/2405.07767](https://arxiv.org/pdf/2405.07767)

**Key Takeaway:**  
Building gold-standard evaluation sets by hand is expensive; LLMs (GPT-4, T5) can generate high-quality query–passage pairs at scale. The paper compares T5-based and GPT-4-based synthetic query generation and evaluates judgment quality with NDCG@10. Synthetic collections get within ~5% of human-labeled baselines on standard benchmarks. This enables rapid evaluation harnesses for new product categories or new languages without waiting for human annotation sprints.

**Interview Quote:**  
> "Generating queries per passage using both T5 and GPT-4 approaches … synthetic collections get within ~5% of human-labeled baselines, enabling automated CI/CD evaluation pipelines for information retrieval."

---

### Paper 2
**Title:** A Synthetic Query Generation Approach for Improving Zero-Shot Relevance Prediction  
**Authors:** (arXiv 2311.07930)  
**Year:** 2023 (NAACL 2024 Findings)  
**Source:** [arxiv.org/pdf/2311.07930](https://arxiv.org/pdf/2311.07930) | [ACL Anthology](https://aclanthology.org/2024.findings-naacl.107.pdf)

**Key Takeaway:**  
Generating queries *relative to each other* (pairwise comparisons) rather than absolute relevance scores yields an average **+8.6 NDCG@10 improvement** over standard QGen baselines across 5 of 6 datasets. For e-commerce, this means: when building evaluation sets for a new product vertical or language, relative pairwise synthetic judgments can bootstrap a reliable NDCG-based eval harness faster than pointwise LLM scoring.

**Interview Quote:**  
> "Generating queries relative to each other leads to improved downstream scores with +8.6 NDCG@10 average improvement over existing QGen approaches for five out of six datasets."

---

## 7. Generative Retrieval for E-commerce

### Paper 1
**Title:** Generative Retrieval with Preference Optimization for E-commerce Search  
**Authors:** Mingming Li, Huimu Wang, Zuxu Chen et al. (JD.com / Tsinghua)  
**Year:** 2024  
**Source:** [arxiv.org/abs/2407.19829](https://arxiv.org/abs/2407.19829)

**Key Takeaway:**  
Instead of retrieving pre-indexed embeddings, generative retrieval trains an autoregressive model to *directly generate* a product identifier token-by-token given a query. This paper uses **multi-span identifiers** that encode raw item titles and aligns the autoregressive model with human click preferences via preference optimization (DPO-style). Constrained beam search limits outputs to valid product IDs. The approach is especially powerful for long-tail queries where sparse catalog coverage limits embedding-based approaches.

**Interview Quote:**  
> "Multi-span identifiers represent raw item titles and transform the task of generating titles from queries into generating multi-span identifiers from queries, while aligning with human preferences using click data and employing a constrained search method to enhance result interpretability."

---

### Paper 2
**Title:** Generative Retrieval and Alignment Model: A New Paradigm for E-commerce Retrieval  
**Authors:** (WWW '25 Companion)  
**Year:** 2025  
**Source:** [arxiv.org/abs/2504.01403](https://arxiv.org/abs/2504.01403)

**Key Takeaway:**  
Argues that generative retrieval is not yet a replacement for two-stage retrieve-then-rerank pipelines in production e-commerce, but is a strong complement for cold-start scenarios (new products with no embedding history) and query understanding (the generative decoder captures query intent implicitly). The alignment stage — bridging the gap between autoregressive generation objectives and ranking objectives — is the key unsolved challenge as of 2025.

**Interview Quote:**  
> "Generative retrieval is a strong complement for cold-start scenarios and query understanding, but the alignment gap between autoregressive generation objectives and ranking objectives remains the key challenge for production deployment."

---

## Summary Table

| Topic | Best Current Approach | Key Paper | Year |
|---|---|---|---|
| Bi-encoder dense retrieval | Two-tower + contrastive loss + cross-encoder distillation | DISKCO (Amazon) | 2024 |
| Hybrid BM25 + dense | Weighted or RRF fusion; BM25 for exact, dense for semantic | Sparse Meets Dense | 2024 |
| Score fusion | RRF (k=60) as zero-shot baseline; learned weights when labels available | Cormack et al. / OpenSearch | 2009/2024 |
| Reranking | Cross-encoder on top-100; early-exit for latency | Formal et al. | 2024 |
| Multilingual search | mE5-large-instruct (2-stage training, 100+ langs) | Wang et al. (Microsoft) | 2024 |
| Eval methodology | Synthetic NDCG datasets via LLM; pairwise > pointwise judgments | Rahmani et al. (SIGIR '24) | 2024 |
| Generative retrieval | Best for cold-start / long-tail; not yet production replacement | Li et al. (JD.com) | 2024 |
| Hybrid production pipeline | Retrieve 100–1000 per arm → RRF → rerank top-100 | Chen & Mele et al. | 2024/2025 |
| Chinese search | No spaces → segmentation required; BPE fails on character compounds | Tokenization Changes Meaning (MIT CL) | 2025 |
| SPLADE | BERT MLM head + sparsity reg → inverted-index compatible semantic expansion | Formal et al. (NAVER, SIGIR) | 2021/2022 |
| Score normalization | Any linear normalization rank-equivalent; RRF preferred zero-shot | Analysis of Fusion Functions (ACM TOIS) | 2023 |

---

*Sources compiled from arXiv, ACM Digital Library, Amazon Science, HuggingFace, and Qdrant Engineering Blog.*

---

## Day 3 — Hybrid Retrieval Research

> Added: 2026-06-04  
> Focus: production pipeline design, Chinese language search, SPLADE, and score normalization.

---

### 8. Hybrid BM25 + Dense Retrieval in Production

#### Paper
**Title:** An Analysis of Fusion Functions for Hybrid Retrieval  
**Authors:** (arXiv 2210.11934)  
**Year:** 2022 (arXiv); ACM Transactions on Information Systems, 2023  
**Source:** [arxiv.org/abs/2210.11934](https://arxiv.org/abs/2210.11934) | [ACM TOIS](https://dl.acm.org/doi/10.1145/3596512)

**Key Takeaway:**  
Directly compares convex combination (CC) score fusion against RRF on both in-domain (MS MARCO) and out-of-domain (BEIR) benchmarks. Main findings: (1) **CC outperforms RRF in both settings** when even a small amount of labeled training data is available, because CC can tune its single mixing weight α; (2) CC is sample-efficient — tens of labeled examples suffice; (3) the specific normalization function (min-max vs. z-score) is a **second-order concern**: any linear normalization produces rank-equivalent results because α absorbs the scale. RRF remains the correct zero-shot default when no labels exist.

**Interview Quote:**  
> "We find RRF to be sensitive to its parameters; that the learning of a CC fusion is generally agnostic to the choice of score normalization; that CC outperforms RRF in in-domain and out-of-domain settings; and finally, that CC is sample efficient, requiring only a small set of training examples to tune its only parameter."

---

#### Engineering Reference — Production Pipeline Numbers
**Source:** [Hybrid Search in Production (TianPan.co, 2026)](https://tianpan.co/blog/2026-04-12-hybrid-search-production-bm25-dense-embeddings) | [Digital Applied 2026](https://www.digitalapplied.com/blog/hybrid-search-bm25-vector-reranking-reference-2026)

**Key Takeaway:**  
Production pattern at companies operating e-commerce search at scale:

1. **First-stage retrieval:** BM25 arm retrieves top-100–500; dense ANN arm retrieves top-100–500. Both arms run in parallel.
2. **Fusion:** RRF (k=60 default) or learned α on normalized scores. Results merged to a single list of top-100–200.
3. **Second-stage reranking:** Cross-encoder scores top-20 to top-100 candidates; final top-10 returned to user.
4. **Tuning frontier (2025):** Per-query dynamic α — a lightweight classifier detects whether the query is keyword-heavy (e.g., SKU, brand) or semantic (e.g., "comfortable running shoes") and adjusts the BM25 vs. dense weight at inference time. Plain RRF adds ~1.3% NDCG over BM25 alone on Elasticsearch benchmarks; adding query-type-aware tiered boosting (exact-match ×100, any-term ×10) adds up to 7.5% on the same benchmark.

**Interview Quote:**  
> "Retrieve top-1000 from each arm, fuse with RRF, rerank top-100 with a cross-encoder — this two-stage funnel is well within p99 latency budgets for interactive search; applying a reranker to millions of documents at query time scales as O(n) and is architecturally incorrect."

---

### 9. Mandarin / Chinese Language Search Challenges

#### Paper 1
**Title:** Tokenization Changes Meaning in Large Language Models: Evidence from Chinese  
**Authors:** (MIT Computational Linguistics)  
**Year:** 2025  
**Source:** [MIT Press Computational Linguistics](https://direct.mit.edu/coli/article/51/3/785/128327/Tokenization-Changes-Meaning-in-Large-Language)

**Key Takeaway:**  
Unlike English (word-boundary spaces) or Korean (space-separated syllable blocks), **Chinese has no inter-word whitespace** — the string `手机配件` ("phone accessories") is four undivided characters. BPE tokenizers, trained on character frequency, routinely split Chinese morphemes at wrong boundaries, changing the semantic unit the model attends to. The paper provides empirical evidence that LLMs represent multi-character Chinese words compositionally; if BPE cuts a word mid-morpheme (e.g., splitting `手机` into `手` + `机`), downstream similarity and retrieval quality degrades measurably. For search, this means naïve BPE on Chinese leads to vocabulary mismatch that BM25 (character n-gram or Jieba-segmented tokens) cannot compensate for.

**Interview Quote:**  
> "Tokenization changes meaning for Chinese LLMs: BPE that splits morpheme boundaries degrades semantic representation quality — for e-commerce search on Chinese product text, character-aware segmentation (Jieba or character unigrams) is required before BM25 indexing, while dense models need a tokenizer that preserves Chinese word boundaries."

---

#### Paper 2
**Title:** BGE M3-Embedding: Multi-Lingual, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation  
**Authors:** Chen et al. (BAAI / Beijing Academy of Artificial Intelligence)  
**Year:** 2024  
**Source:** [arxiv.org/abs/2402.03216](https://arxiv.org/abs/2402.03216) | [HuggingFace BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3)

**Key Takeaway:**  
BGE-M3 is a single model that simultaneously supports **dense retrieval, sparse (SPLADE-style) retrieval, and multi-vector (ColBERT-style) retrieval** across 100+ languages including Chinese, Japanese, and Korean. For Chinese e-commerce it offers two concrete advantages over mE5: (1) the sparse retrieval mode produces an inverted-index-compatible sparse vector, enabling BM25-style exact match plus semantic expansion for CJK queries without a separate tokenization pipeline; (2) the 8192-token context handles long Chinese product descriptions (specs + attributes) that standard 512-token models truncate. BGE-M3 is trained with self-knowledge distillation across its three retrieval heads, which prevents the quality degradation seen when dense and sparse models are trained separately.

**Interview Quote:**  
> "BGE-M3 unifies dense, sparse, and multi-vector retrieval in one model supporting 100+ languages including Chinese — its sparse retrieval head produces inverted-index-compatible vectors, giving Chinese e-commerce search both semantic expansion and exact CJK character matching without a separate segmentation pipeline."

---

#### Engineering Note — Chinese BM25 in Practice

For BM25 on Chinese product text, the standard approach is:  
- **Jieba** (open-source Python library) for word segmentation before indexing — converts `手机配件` → `手机 / 配件`  
- **Character n-gram fallback** (bigrams/trigrams) for OOV brand names and product codes  
- **mE5 or BGE-M3** for the dense arm — both handle Chinese without external segmentation because the model's subword tokenizer was trained on large Chinese corpora  

The vocabulary mismatch between Chinese BM25 (requires correct segmentation) and dense retrieval (handles unsegmented text natively) makes hybrid retrieval **especially important** for Chinese e-commerce search — the two arms complement each other more than in English.

---

### 10. SPLADE — Sparse Learned Retrieval

#### Paper 1 (Original)
**Title:** SPLADE: Sparse Lexical and Expansion Model for First Stage Ranking  
**Authors:** Thibault Formal, Benjamin Piwowarski, Stéphane Clinchant (NAVER LABS Europe)  
**Year:** 2021  
**Source:** [SIGIR '21](https://dl.acm.org/doi/10.1145/3404835.3463098) | [NAVER Labs Blog](https://europe.naverlabs.com/blog/splade-a-sparse-bi-encoder-bert-based-model-achieves-effective-and-efficient-first-stage-ranking/) | [GitHub naver/splade](https://github.com/naver/splade)

**Key Takeaway:**  
SPLADE uses BERT's Masked Language Model head (the same head used to predict masked tokens during pre-training) to produce a **sparse, high-dimensional weight vector over the vocabulary** for each query and document. Unlike BM25 which counts exact token occurrences, SPLADE learns to **expand** terms: a document about "learning" will also have nonzero weights on "education", "study", "training", "research" — inferred from the MLM head's contextual predictions. A sparsity regularization (FLOPS penalty) forces most vocabulary dimensions to zero, keeping vectors compatible with standard inverted indexes. The result: SPLADE achieves dense-retrieval quality at sparse-retrieval speeds.

**SPLADE++ Paper:**  
**Title:** From Distillation to Hard Negative Sampling: Making Sparse Neural IR Models More Effective (SPLADE++)  
**Year:** 2022 (SIGIR '22)  
**Source:** [arxiv.org/abs/2205.04733](https://arxiv.org/abs/2205.04733)

**Key Takeaway (SPLADE++):**  
Adds knowledge distillation from a cross-encoder teacher and hard negative mining. SPLADE++ achieves MRR@10 of **0.401** on MS MARCO passage (BM25 baseline: ~0.184), a 2.2× improvement, while remaining inverted-index-retrievable. This closed most of the gap between sparse and dense retrieval.

**Interview Quote:**  
> "SPLADE learns query and document sparse expansion via the BERT MLM head plus sparsity regularization — unlike BM25 which requires exact token match, SPLADE assigns nonzero vocabulary weights to semantically related terms, achieving dense-retrieval quality with inverted-index speed; SPLADE++ with distillation achieves MRR@10 of 0.401 on MS MARCO vs BM25's 0.184."

---

#### Engineering Case Study — SPLADE in E-Commerce (Qdrant, 2026)
**Source:** [Fine-Tuning Sparse Embeddings for E-Commerce Search (Qdrant)](https://qdrant.tech/articles/sparse-embeddings-ecommerce-part-1/)

**Key Numbers:**  
| Model | nDCG@10 on Amazon ESCI |
|---|---|
| BM25 | 0.301 |
| Off-the-shelf SPLADE | 0.324 |
| Fine-tuned SPLADE | **0.388** |

Fine-tuned SPLADE outperforms BM25 by **+29%** and generic SPLADE by **+19%** on Amazon ESCI (E-commerce Search Challenge dataset). Cross-domain (Wayfair, Home Depot): +8–10% over BM25. Production latency: 10–20ms end-to-end, with BERT encoding being the bottleneck (not inverted-index lookup). The FLOPS regularization variant (DF-FLOPS) reduces retrieval latency ~10× at comparable effectiveness. **In production e-commerce, a strong domain-fine-tuned sparse SPLADE model can outperform sparse+dense hybrid fusion when the dense component is a generic off-the-shelf model** — fine-tuning the sparse model is higher-ROI than adding a generic dense arm.

---

### 11. Score Normalization Alternatives to RRF

#### Paper (Canonical Reference)
**Title:** An Analysis of Fusion Functions for Hybrid Retrieval  
**Authors:** (arXiv 2210.11934)  
**Year:** 2022 (arXiv); ACM TOIS 2023  
**Source:** [arxiv.org/abs/2210.11934](https://arxiv.org/abs/2210.11934) | [ACM TOIS](https://dl.acm.org/doi/10.1145/3596512)

**Key Takeaway:**  
The paper performs the most rigorous comparison of fusion strategies to date. Three normalization + fusion families compared:

| Method | How it works | Key weakness |
|---|---|---|
| **Min-max normalization** | Scale each retriever's scores to [0, 1] using min/max of the result set | Outliers compress the majority of scores into a narrow band; distribution shifts across queries |
| **Z-score normalization** | Center on mean, divide by std; unit normal distribution | Unbounded output (can produce large negatives); unstable when score distribution changes at query time |
| **RRF** | `1/(k + rank)`, purely rank-based | Loses absolute score signal (rank 1 at sim=0.51 equals rank 1 at sim=0.99); sensitive to k hyperparameter |
| **Convex combination (CC)** | α·score_A + (1−α)·score_B after any linear normalization | Requires labeled data to tune α |

**Critical finding:** For CC fusion, **the choice between min-max and z-score normalization is rank-equivalent** — there always exists an α for any linear normalization that produces the same final ranking. Normalization is essential (scores must be comparable scale), but which linear normalization you pick is immaterial. The more important decision is RRF (zero-shot, no labels, robust) vs. CC (needs ~50 labeled pairs, but consistently beats RRF once you have them).

**Interview Quote:**  
> "The choice of score normalization — min-max, z-score, or any other linear transformation — is a second-order concern for hybrid fusion: they are rank-equivalent and any of them works equally well as the input to a convex combination; the real decision is whether you have labeled data to tune α, because if you do, CC beats RRF; if you don't, RRF is the correct default."

---

#### Why RRF Is Preferred in Practice (OpenSearch/Elasticsearch)

**Source:** [OpenSearch RRF Blog](https://opensearch.org/blog/introducing-reciprocal-rank-fusion-hybrid-search/) | [RRF for Hybrid Search](https://apxml.com/courses/advanced-vector-search-llms/chapter-3-hybrid-search-approaches/rrf-fusion-algorithms)

Three practical reasons RRF ships as the **default** in every major vector database (Elasticsearch 8.x, OpenSearch 2.12+, Weaviate, Qdrant):

1. **Score-scale agnostic:** BM25 scores are unbounded positive reals; cosine similarities are in [−1, 1]. These scales are architecturally incompatible. Score normalization requires knowing the min/max or mean/std of each result set at query time — extra computation and potentially unstable for rare queries. RRF needs only ranks.
2. **No labeled data required:** Min-max + CC or z-score + CC both require labeled query–document pairs to set α. RRF's k=60 is a universal default from the original 2009 paper that transfers across domains without tuning.
3. **Robust to distribution shift:** Score distributions vary by query type (navigational vs. informational) and product category. Rank-based fusion is inherently invariant to these shifts; score-based normalization can break silently.

**RRF's known limitation:** It discards absolute quality signal — a result ranked #1 with similarity 0.99 gets the same contribution as one ranked #1 with similarity 0.51. Learned score-based methods (CC) can exploit this signal, but only after paying the label-collection cost.

---

*Day 3 sources: arXiv 2210.11934, ACM TOIS 2023, SIGIR 2021/2022 (SPLADE), NAVER Labs Europe, Qdrant Engineering Blog (2026), MIT Computational Linguistics (2025), arXiv 2402.03216 (BGE-M3), OpenSearch Blog, TianPan.co.*
