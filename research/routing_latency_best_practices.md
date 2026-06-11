# Query Routing & Latency Best Practices

> Compiled: 2026-06-10
> Purpose: Ground Day 5's automatic routing layer (head/torso/tail → hybrid vs. hybrid+rerank) in published research and production engineering numbers.
> Each section: paper/source, year, key number, and one interview-ready sentence.

---

## 1. Query Routing Strategies in Production Search

### Rule-Based Routing — The Sub-Millisecond Default

**Source:** Production routing engineering surveys (Guild.ai query routing glossary; LLM/RAG routing engineering posts, 2025–2026)
**Year:** 2025–2026

**Key Takeaway:**
Rule-based routing policies (regex/keyword match, query-length thresholds, presence of digits/SKU patterns) add **<1ms** of processing time. Production systems typically use cheap heuristics to catch obvious cases first — e.g., "any query containing a model number or brand token routes to exact-match BM25." This is the cheapest possible routing layer and the natural default for the head of the query distribution.

**Interview Quote:**
> "Rule-based routing policies add less than a millisecond of overhead — for the head of an e-commerce query distribution (brand + model, SKU lookups), a regex/keyword classifier is not just acceptable, it's the correct architectural choice because the queries are unambiguous."

---

### Learned Classifiers — Cost and Accuracy

**Source:** Production LLM/search routing benchmarks (DistilBERT latency studies, 2025–2026); "Top 5 LLM Routing Techniques" (getmaxim.ai)
**Year:** 2025–2026

**Key Number:**
- **DistilBERT classifier inference: 3.7–4.9ms** across sequence lengths of 128–512 tokens (CPU/GPU production benchmarks).
- Lightweight LLM classifiers (Haiku-class / GPT-4o-mini-class): **~10ms per query**.
- A keyword-only router vs. a DistilBERT router showed a **~23.5% increase** in time-to-first-response for the learned classifier, in exchange for measurably higher routing accuracy on ambiguous queries.

**Production pattern (the "ensemble" approach):**
1. Fast heuristics (query length, digit/keyword presence) run in **microseconds** and resolve the unambiguous majority.
2. A lightweight BERT-class classifier (~5ms) only runs on the remainder — queries the heuristics couldn't confidently classify.
3. Confidence scoring decides whether to escalate further (e.g., search multiple indexes / arms) — at the cost of additional latency.

**Interview Quote:**
> "A two-tier router — microsecond heuristics for the obvious majority, a ~5ms DistilBERT-class classifier for the ambiguous remainder — gets you most of the accuracy of a learned classifier while keeping the median routing cost near zero, because most e-commerce queries are unambiguous head queries that the heuristics resolve immediately."

---

### What Signals Matter — Hierarchical Query Classification (WWW 2024)

**Title:** Hierarchical Query Classification in E-commerce Search
**Authors:** (Amazon, ACM Web Conference 2024, Industry Track)
**Year:** 2024
**Source:** [arxiv.org/abs/2403.06021](https://arxiv.org/abs/2403.06021)

**Key Takeaway:**
E-commerce query classification faces two structural problems: **severe class imbalance** (head categories dominate) and **brevity/ambiguity** (queries average 2–4 tokens, often missing the category-defining word). The paper's framework combines (1) instance-hierarchy contrastive learning to capture fine-grained category relationships, and (2) label-hierarchy-aware classification loss, plus (3) neighborhood-aware sampling that exploits typographical similarity between labeled and unlabeled queries (useful for catching misspellings and rare brand tokens). It outperforms prior state-of-the-art on Amazon's proprietary dataset.

**Signals that matter for routing (synthesized across sources):**

| Signal | What it indicates | Routing implication |
|---|---|---|
| **Query length (tokens)** | 1–2 tokens → often navigational/brand; 5+ tokens → often descriptive/tail | Short → BM25-heavy; long → dense/semantic-heavy |
| **Term specificity** | Presence of model numbers, SKUs, brand names (high IDF, low ambiguity) | High specificity → exact-match BM25 sufficient, skip reranking |
| **Presence of attributes** | Color, size, material, price qualifiers ("under $50", "size 10") | Attribute-rich queries benefit from structured filtering + hybrid retrieval |
| **First-stage arm agreement** | BM25 and dense retrievers return similar top-K vs. divergent top-K | High agreement → no rerank needed; divergence → reranking resolves disagreement |

**Interview Quote:**
> "The classification signals that actually matter for e-commerce routing are query length, term specificity (does the query contain a brand/SKU/model number — a high-IDF anchor), and attribute presence — short, high-specificity queries are navigational and BM25-complete, while longer, attribute-light queries are where semantic retrieval and reranking earn their latency cost."

---

## 2. Latency Budgets at Production Scale

### The Canonical Numbers — Amazon and Google

**Source:** Greg Linden (former Amazon engineer), 2006 A/B test findings, still cited as the industry baseline through 2026; Google search-speed study (widely cited, e.g., AKF Partners, Conductor.com)
**Year:** 2006 (Amazon), ~2009–2012 (Google), continuously re-validated through 2025–2026

**Key Numbers:**
- **Amazon: every additional 100ms of latency costs 1% in sales.** Found via controlled A/B tests injecting artificial delay.
- **Google: every 500ms increase in search results time reduced traffic by 20%.**

**Interview Quote:**
> "Amazon's 100ms-per-1%-revenue finding and Google's 500ms-for-20%-traffic-drop finding are 15-to-20-year-old numbers that are still the industry baseline in 2026 — they establish that search latency isn't a UX nicety, it's a direct revenue lever, which is exactly why a routing layer that keeps 80% of queries on a ~50ms hybrid path instead of a ~250ms reranked path has measurable business value."

---

### p50 vs. p99 — Why the Tail Dominates

**Source:** Production SRE/latency engineering references (Redis "P99 Latency" blog; "Latency Percentile SLOs"; Trace in Time, 2025–2026)
**Year:** 2025–2026

**Key Takeaway:**
- **p50 (median)** tells you the typical experience but is blind to outliers.
- **p99** can be **100× slower than p50** on the same system — and as system complexity grows (more microservice hops, more pipeline stages), tail latency stops being a rare edge case and starts dominating *perceived* performance, because every user eventually hits the tail on some fraction of their queries.
- For a multi-stage routed pipeline (classify → retrieve → fuse → conditionally rerank), **each added stage is a new opportunity for a p99 spike** — a classifier that's usually <1ms but occasionally takes 20ms (cold cache, GC pause) can dominate the p99 of an otherwise-50ms hybrid path.

**Interview Quote:**
> "p99 can be 100x p50 on the same system — for a routed pipeline, that means the classification step itself, even if it averages under a millisecond, needs its own p99 budget, because a classifier that occasionally stalls becomes the new tail-latency bottleneck for queries that otherwise would have stayed on the fast hybrid path."

---

### The 100ms / 300ms / 1s Thresholds

**Source:** Human-computer interaction latency perception research, as applied in production latency-budget guides (2025–2026: "Memory Retrieval Latency Budgets," real-time API / chat-agent latency budget references)
**Year:** 2025–2026

**Key Numbers:**

| Threshold | User perception | Typical production target |
|---|---|---|
| **<100ms** | Feels instantaneous | Real-time API p50 target (<50ms p50, <300ms p99) |
| **100ms–1s** | Feels responsive but the delay is noticeable | Web-app API target: p50 <200ms, p99 <1s |
| **>1s** | System perceived as "slow"; users start to disengage | Voice AI requires <800ms total response (sub-100ms retrieval is the budget-critical leg) |

**Interview Quote:**
> "The 100ms / 1s thresholds aren't arbitrary — under 100ms feels instant, 100ms to 1 second feels responsive but noticeable, and past 1 second users perceive the system as slow; a routing layer that keeps the common case at ~50ms and the rerank case at ~250ms keeps every query comfortably inside the 'feels responsive' band, with headroom before the 1-second cliff."

---

### Real Production Reranking Latencies (eBay, Etsy)

**Source:** eBay Inc. Innovation/Tech Blog ("Faster E-commerce Search," "Visual Search at eBay"); Etsy Engineering ("How Etsy Uses LLMs to Improve Search Relevance")
**Year:** 2017–2026 (ongoing engineering blog series)

**Key Numbers:**
- **eBay:** aspect-based re-ranking takes **~10ms to rerank up to 1,000 results**; total end-to-end search latency is "a couple hundred milliseconds" including overhead. Visual search: deep network ~125ms for category prediction + image hashing, image ranking service 70ms for 50–1,000 items.
- **Etsy:** the semantic relevance (neural) model adds **<10ms of additional latency** on top of the base search pipeline.
- **General two-stage pattern:** fast approximate first-stage retrieval at 40–80ms, with reranking adding **50–150ms** on top — consistent with Day 4's measured ~50ms (hybrid) + ~200ms (cross-encoder) ≈ 250ms total.

**Interview Quote:**
> "eBay reranks up to 1,000 results in ~10ms and stays within a couple hundred milliseconds end-to-end; Etsy's neural relevance layer adds under 10ms — these numbers confirm that the expensive part of a routed pipeline isn't the lightweight reranking *step* itself when well-optimized, it's the decision of *whether* to invoke a heavier model at all, which is exactly the job of the routing classifier."

---

## 3. Early Exit for Cross-Encoders (SIGIR 2025)

### Paper
**Title:** Efficient Re-ranking with Cross-encoders via Early Exit (SEE)
**Authors:** Francesco Busolin, Claudio Lucchese, Franco Maria Nardini, Salvatore Orlando, Raffaele Perego, Salvatore Trani, Alberto Veneri
**Year:** 2025 (SIGIR '25, Padua, July 2025)
**Source:** [ACM SIGIR '25](https://dl.acm.org/doi/10.1145/3726302.3729962) | [GitHub veneres/SEE-SIGIR25](https://github.com/veneres/SEE-SIGIR25)

### How It Works (Implementation Detail)
SEE inserts a lightweight **confidence/early-exit filter between transformer blocks** of the cross-encoder. At each checkpoint, the filter estimates whether the current intermediate representation is already sufficient to produce a reliable relevance score for that query–document pair. If confidence exceeds a threshold, the pair exits immediately — its score is computed from the current layer's representation rather than running the full stack.

**Critical implementation finding:** placing the early-exit filter **before the very first transformer block (T0)** — i.e., making the exit/continue decision based on the *input embeddings alone*, before any transformer computation — achieves the best efficiency–effectiveness trade-off across the configurations tested. This is a stronger and more counterintuitive result than "skip middle layers": much of the signal needed to identify "easy" pairs is already present at the embedding layer.

### Confidence Thresholds & the Accuracy–Latency Curve
- **30–50% reduction in inference cost (FLOPs/latency)** with near-zero ranking-quality (nDCG@10) loss.
- The trade-off curve is **flat (near-zero NDCG loss) up to roughly 40% FLOPs reduction**, then degrades gradually beyond that — i.e., there is a wide Pareto-optimal plateau before quality starts to erode.
- The threshold is a tunable knob: lower thresholds → more pairs exit early → more savings but eventually more quality loss; the curve's "knee" is the recommended operating point.

### When NOT to Use Early Exit
- **Hard / ambiguous query–document pairs** (the long tail of borderline relevance) are exactly the pairs early exit is designed to send through the *full* network — early exit doesn't help these, and forcing an early exit on them is where quality loss originates. If your candidate pool is already pre-filtered to be "all plausible" (e.g., a tail query where hybrid retrieval returned a tightly clustered, semantically similar set), a higher fraction of pairs will be hard, early-exit savings shrink, and the latency benefit may not materialize.
- **Cold-start / out-of-domain deployments**: the confidence estimator itself needs calibration data from the target domain. A confidence threshold tuned on MS MARCO may be miscalibrated for e-commerce product text, causing either under-triggering (no savings) or over-triggering (quality loss) until recalibrated.
- **When the candidate set is already small** (e.g., reranking only top-10): the fixed overhead of the confidence-checking machinery can offset the savings from skipping layers — early exit pays off more at K=50–100 than at K=10.

**Interview Quote:**
> "The SEE paper's most interesting finding isn't the 30-50% FLOP reduction — it's that the best place to put the early-exit decision is *before the first transformer block*, meaning a lot of 'is this pair obviously relevant or obviously irrelevant' signal is recoverable from input embeddings alone; the failure mode to watch for is that early exit saves the least on exactly the queries where reranking matters most — the hard, ambiguous tail — so it's a throughput optimization for the easy majority, not a free lunch on quality-critical queries."

---

## 4. Cascaded Retrieval Systems

### General Funnel Shape

**Source:** "A Comprehensive Survey on Retrieval Methods in Recommender Systems" (ACM TOIS 2026 / arXiv 2407.21022); Meta Engineering ("Scaling the Instagram Explore Recommendations System," 2023); multi-stage recommender system design references (2024–2026)
**Year:** 2023–2026

**Key Numbers — Typical Funnel:**

| Stage | Input size | Output size | What runs |
|---|---|---|---|
| Catalog | 1M–100M items | — | Full inventory |
| **Retrieval / matching** | Full catalog | **100–1,000 candidates** | Cheap ANN / inverted index lookup, O(1) per item via precomputed embeddings |
| **Pre-ranking** | 100–1,000 | **down to ~tens–hundreds** | Lightweight model, "hundreds of times more items than ranking" |
| **Ranking** | tens–hundreds | all scored | Heavier model (cross-encoder / GBM / deep ranker) |
| **Re-ranking / business logic** | top 10–50 | final 10–50 shown | Diversity, business rules, dedup |

**Key principle:** Each stage selects the top-K it receives and passes it forward. The system is a strict funnel — narrowing monotonically from millions to tens.

**Interview Quote:**
> "The multi-stage funnel — millions of catalog items down to hundreds of retrieval candidates down to tens that get expensively scored — exists because each stage trades a 10-100x reduction in candidate count for the ability to use a 10-100x more expensive scoring function on what remains; the funnel shape is what makes cross-encoder reranking computationally affordable at all."

---

### The Recall Ceiling — Why Stage 1 Sizing Is the Critical Decision

**Source:** Multi-stage retrieval system surveys (2024–2026); two-stage retrieval taxonomy references
**Year:** 2024–2026

**Key Takeaway:**
The pipeline's ceiling is set by the **recall of the first stage**: no amount of sophisticated reranking can recover a relevant document that the first-stage retriever failed to surface at all. This is why production systems retrieve generously (100–1,000 per arm) even though only 10–50 are ultimately shown — the gap between "retrieved" and "shown" is the safety margin that lets later stages correct ordering mistakes, but **not** coverage mistakes.

**For a routed pipeline specifically:** if the router sends a query down a "cheap" path that retrieves fewer candidates (e.g., top-20 instead of top-50), it is implicitly accepting a lower recall ceiling for that query class — this is a legitimate trade-off for head/navigational queries (where the relevant item is almost certainly in the top-20 anyway) but would be a real quality risk if applied to tail/semantic queries where first-stage retrieval is less precise.

---

### Pre-Ranking as a Distinct Objective — Taobao (SIGIR 2023)

**Title:** Rethinking the Role of Pre-ranking in Large-scale E-Commerce Search System
**Authors:** (Alibaba / Taobao Search)
**Year:** 2023
**Source:** [arxiv.org/abs/2305.13647](https://arxiv.org/abs/2305.13647)

**Key Takeaway:**
Pre-ranking sits between retrieval and ranking and must score **"hundreds of times more items than the ranking [stage], under limited latency."** The paper's central argument: pre-ranking's job is to return a good **unordered set**, not a good **ordering** — because the downstream ranking stage will reorder everything anyway. Optimizing pre-ranking to mimic the ranking stage's pointwise scores (the traditional approach, evaluated via AUC) is therefore the wrong objective; AUC was found to be **inconsistent with online A/B test outcomes**. The authors propose **All-Scenario Hitrate (ASH)** — measuring whether the *eventually-shown* items survive the pre-ranking cut — as a better-aligned metric.

**Key Number:** The redesigned pre-ranking model, optimized for set recall (ASH) rather than ranking fidelity, delivered a **+1.2% GMV improvement** on Taobao Search in production A/B testing. Notably, when pre-ranking is asked to output thousands of items, it can **outperform the ranking model itself** on that task — because it was never meant to compete on ordering precision.

**Interview Quote:**
> "Taobao's pre-ranking paper makes a subtle but important point for cascade design: an intermediate stage that filters hundreds of items down to a smaller set should be evaluated on whether the *right set* survives — not on whether its internal ordering matches the final ranker — and optimizing for the wrong objective (ranking-style AUC) was actually inconsistent with the A/B test results that matter; fixing this objective mismatch was worth +1.2% GMV at Taobao's scale."

---

## 5. Coupang and Korean E-Commerce Search Specifics

### Coupang Search Architecture — Engineering Blog

**Source:** "Fueling the Coupang Search Engine" / "The Evolution of Search & Discovery Indexing Platform," Coupang Engineering Blog
**Year:** Coupang Engineering Blog (Medium), ongoing series through 2025–2026
**Source link:** [medium.com/coupang-engineering](https://medium.com/coupang-engineering/the-evolution-of-search-discovery-indexing-platform-fa43e41305f9)

**Key Takeaway:**
Coupang describes its search engine as a three-step pipeline that maps directly onto the Day 5 architecture:
1. **Query understanding** — "understand the query intention and query annotation, such as category or brand" (this *is* the routing/classification layer).
2. **Retrieval** — find candidates based on the search query and textual product information.
3. **Ranking** — apply a ranking function or ML model to order candidates.

On the indexing side, Coupang's platform evolved from ad-hoc SQL joins (v0.1, poor scalability) → a Hadoop/Hive/Spark/HBase pipeline with a Spark-based "index merger" producing Protobuf-structured indexes (v1.0) → a unified platform (v2.0) with `ProductJoiner`/`QueryJoiner` components that consolidated **70 separate pipelines** and reduced new-signal development time from "many hours" to "within a few hours." This consolidation is the infrastructure precondition for fast iteration on routing/ranking signals — a fragmented pipeline can't support a unified per-query latency breakdown like Day 5's `latency_ms` log.

**Interview Quote:**
> "Coupang's own description of their search pipeline — query understanding (intent + category/brand annotation), retrieval, then ranking — is structurally identical to the routing layer Day 5 implements: classify_tier() is the 'query understanding' step, hybrid retrieval is 'retrieval', and the conditional cross-encoder is the 'ranking' refinement; Coupang's broader lesson is that consolidating fragmented pipelines (their 70-pipelines-to-one consolidation) is what makes per-query instrumentation and fast signal iteration possible in the first place."

---

### Coupang's Multilingual Content Pipeline (Korean ↔ Chinese ↔ English)

**Source:** "Accelerating Coupang's AI Journey with LLMs," Coupang Engineering Blog
**Year:** 2024–2025

**Key Takeaway:**
Coupang has deployed LLMs for **content understanding** tasks including translating product titles from Korean to Mandarin, supporting a catalog and seller base that spans Korean, English, and Chinese. This is the production analogue of Day 3's Mandarin dataset work and Day 2's Korean dataset work — multilingual product catalogs at Korean e-commerce scale require both query-side language handling (the user searches in Korean) and catalog-side language handling (sellers list in Chinese, titles get translated/normalized).

**Interview Quote:**
> "Coupang's published use of LLMs to translate product titles Korean-to-Mandarin reflects a reality of Korean e-commerce: the catalog itself is multilingual even when the user query is monolingual Korean — so the retrieval index has to bridge languages on the document side, independent of any query-side routing."

---

### Korean Morphological Complexity and Tokenization

**Source:** Naver search architecture references (Inquivix Korean SEO guides, 2025–2026); KoNLPy/Mecab-ko tokenizer documentation and comparative studies
**Year:** 2025–2026

**Key Takeaway:**
Korean is **agglutinative**: a single surface word-form combines a noun/verb stem with multiple grammatical particles and endings (case markers, honorifics, tense), so naive whitespace or BPE tokenization over-fragments or under-segments meaningful units. **Mecab-ko** (a morphological analyzer adapted from Japanese Mecab) is the de facto standard for Korean tokenization in production NLP/search, consistently outperforming alternative analyzers (KoNLPy's other backends) on segmentation accuracy. Naver — Korea's dominant search engine (~75% market share) — is described as relying on deep morphological analysis rather than pure word-based tokenization, because Korean users compose highly specific queries by stacking word stems with different particles/endings, and failing to normalize these to a common stem causes vocabulary mismatch in BM25-style retrieval (directly analogous to the Chinese segmentation problem documented in Day 3's research, but solved with morphological analysis rather than word segmentation).

**Interview Quote:**
> "Korean's agglutinative morphology means the same product-relevant noun can appear in dozens of surface forms depending on the particles attached to it — Mecab-ko morphological analysis (stemming to the noun root before BM25 indexing) is the Korean-language equivalent of Jieba segmentation for Chinese: both are preprocessing steps that exist because the script doesn't give you clean token boundaries for free, and skipping this step causes silent recall loss in lexical retrieval that dense retrieval alone won't fully compensate for."

---

## Summary Table

| Topic | Key Number | Source / Year |
|---|---|---|
| Rule-based routing latency | <1ms | Production routing surveys, 2025–2026 |
| Learned classifier latency (DistilBERT-class) | 3.7–4.9ms | DistilBERT latency benchmarks, 2025–2026 |
| Routing signals that matter | Query length, term specificity (brand/SKU), attribute presence, arm agreement | Hierarchical Query Classification (Amazon, WWW '24) |
| Amazon latency-revenue link | 100ms → 1% sales | Greg Linden / Amazon, 2006 (still cited 2026) |
| Google latency-traffic link | 500ms → 20% traffic drop | Google search speed study |
| p99 vs p50 | p99 can be 100× p50 | SRE/latency engineering, 2025–2026 |
| Perceptual thresholds | <100ms instant; 100ms–1s responsive; >1s slow | HCI latency perception, applied 2025–2026 |
| eBay reranking latency | ~10ms to rerank 1,000 results | eBay Eng Blog |
| Etsy semantic layer latency | <10ms added | Etsy Eng Blog |
| Early exit FLOP reduction | 30–50%, near-zero loss to ~40% | SEE, SIGIR 2025 (Busolin et al.) |
| Early exit best filter placement | Before first transformer block (T0) | SEE, SIGIR 2025 |
| Cascade funnel shape | 1M–100M → 100–1,000 → tens → 10–50 shown | Recommender system surveys, 2023–2026 |
| Pre-ranking objective | Set recall (ASH), not ranking fidelity; +1.2% GMV | Taobao pre-ranking, SIGIR 2023 (arXiv 2305.13647) |
| Coupang search pipeline | Query understanding → retrieval → ranking | Coupang Engineering Blog |
| Coupang multilingual | LLM-based KO→ZH product title translation | Coupang Engineering Blog, 2024–2025 |
| Korean tokenization | Mecab-ko morphological analysis (agglutinative language) | KoNLPy/Naver references, 2025–2026 |

---

*Day 5 sources: Greg Linden / Amazon (2006), Google search-speed study, ACM SIGIR '25 (SEE / Busolin et al.), arXiv 2403.06021 (Hierarchical Query Classification, Amazon WWW '24), arXiv 2305.13647 (Taobao Pre-ranking, SIGIR '23), arXiv 2407.21022 (Recommender Retrieval Survey), Meta Engineering (Instagram Explore, 2023), eBay Inc. Engineering Blog, Etsy Engineering Blog, Coupang Engineering Blog (Medium), Inquivix Korean SEO/Naver guides, KoNLPy/Mecab-ko documentation.*
