# Search Relevance Grading Rubric

Used by `grade.py` when prompting Claude to evaluate each (query, product) pair.

---

## Grades

| Grade | Label    | Meaning |
|-------|----------|---------|
| **3** | Perfect  | The product is an exact or near-exact match for the query. It is precisely what the searcher intended. A user searching for this would be fully satisfied. |
| **2** | Relevant | The product clearly satisfies the query intent. It is the right product type with the right attributes. The user would likely be happy, though it may not be the single best result. |
| **1** | Partial  | The product is loosely related to the query — correct broad category but wrong type, or matching one attribute while missing the key intent. A user *might* consider it, but it is not what they were looking for. |
| **0** | Irrelevant | The product is the wrong product type entirely and would not satisfy the query. The searcher would immediately scroll past it. |

---

## Worked examples

### Query: "wireless noise cancelling headphones"

| Product | Grade | Reason |
|---------|-------|--------|
| Sony WH-1000XM5 Over-Ear Wireless Headphones (Headphones, Electronics) | 3 | Exact match: wireless, noise-cancelling, headphones |
| JBL Tune 510BT Wireless On-Ear Headphones (Headphones, Electronics) | 2 | Wireless headphones but no explicit noise cancellation |
| Bose SoundLink Revolve Bluetooth Speaker (Speakers, Electronics) | 1 | Same category (Electronics/audio) but wrong product type |
| Ninja Professional Blender (Small Appliances, Home) | 0 | Completely unrelated product |

---

### Query: "yoga mat"

| Product | Grade | Reason |
|---------|-------|--------|
| Manduka PRO Yoga Mat Extra Thick (Yoga, Sports) | 3 | Perfect match |
| Gaiam Yoga Block Set (Yoga, Sports) | 1 | Related yoga accessory, but not a mat |
| Adidas Running Shorts (Running Gear, Sports) | 0 | Same category (Sports) but irrelevant to yoga |

---

## Edge-case guidance

- **Brand mismatch**: Does not reduce grade. A query for "headphones" is satisfied by any good headphone.
- **Price mismatch**: Does not reduce grade unless the query specifies a price constraint (e.g. "headphones under $50").
- **Subcategory specificity**: A query for "mascara" is grade 3 for any mascara, grade 2 for a makeup kit that includes mascara, grade 1 for lipstick (same makeup category), grade 0 for a moisturizer.
- **Compound queries**: For "waterproof running shoes", both attributes must be present for grade 3. Missing one drops to grade 2; missing both but being shoes drops to grade 1.
- **Out of stock**: Does not affect relevance grade. Grade on product type match only.

---

## How grades map to NDCG

Grades are used directly as relevance values in the NDCG@10 formula:

```
DCG@k  = Σ_{i=1}^{k}  grade_i / log₂(i + 1)
IDCG@k = DCG of ideal ranking (grades sorted descending)
NDCG@k = DCG@k / IDCG@k        (0 if IDCG = 0)
```

A mean NDCG@10 ≥ 0.50 across all queries indicates a functioning retrieval system.
A mean ≥ 0.70 indicates good relevance.
