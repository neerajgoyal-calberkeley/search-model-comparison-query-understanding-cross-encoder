# Search Backend

FastAPI + BM25 search server over 5,000 product records.

## Quick start

```bash
# From the repo root (coupang-search/)
pip install -r backend/requirements.txt
uvicorn backend.server:app --reload --port 8000
```

The server must be started from the **repo root**, not from inside
`backend/`, so it can find `data/products.json`.

## Startup behaviour

On first launch the server:
1. Loads `data/products.json` (5,000 records).
2. Builds five BM25Okapi indexes — one per weighted field.
3. Prints `Indexes ready in N ms.` when ready to serve requests.

Index build takes ~1–2 s on a modern laptop.

## Endpoints

### `GET /search`

| Param | Type | Required | Description |
|---|---|---|---|
| `q` | string | **yes** | Free-text search query |
| `category` | string | no | Filter: `Electronics`, `Fashion`, `Home`, `Sports`, `Beauty` |
| `min_price` | float | no | Inclusive lower price bound |
| `max_price` | float | no | Inclusive upper price bound |
| `min_rating` | float | no | Inclusive lower rating bound (1.0–5.0) |
| `limit` | int | no | Max results to return (default 20, max 200) |

Response:
```json
{
  "query": "bluetooth headphones",
  "total": 38,
  "results": [
    {
      "id": "P-0042",
      "name": "Sony Elite Wireless Headphones",
      "brand": "Sony",
      "category": "Electronics",
      "subcategory": "Headphones",
      "price": 129.99,
      "rating": 4.5,
      "review_count": 2314,
      "in_stock": true,
      "tags": ["headphones", "wireless", "bluetooth"],
      "score": 14.382,
      "rank": 1
    }
  ],
  "took_ms": 8.4
}
```

### `GET /product/:id`

Returns the full product record for the given ID, or `404` if not found.

```bash
curl http://localhost:8000/product/P-0001
```

### `GET /stats`

Returns the contents of `data/products_summary.json` — category counts,
price ranges, and brand counts.

### `GET /categories`

Returns a sorted list of category names.

### `GET /health`

Returns `{ "status": "ok", "product_count": 5000 }`.

## BM25 scoring

Results are ranked by a **weighted multi-field BM25** score:

```
score = 3.0 × BM25(name)
      + 2.0 × BM25(tags)
      + 1.5 × BM25(description)
      + 1.5 × BM25(subcategory)
      + 1.0 × BM25(brand)
```

Each field has its own independent BM25Okapi index so that per-field IDF
and length normalisation are computed correctly. Scores are combined after
querying all five indexes with the same tokenised query.

Ties in BM25 score are broken by `rating` descending.

## Interactive docs

FastAPI auto-generates Swagger UI at:  
`http://localhost:8000/docs`
