"""
Coupang Search — English Head/Tail Query Classifier (Day 4)

Pure rule-based classification, no API calls. Runs in < 1ms and is used by
intelligent_search/server_en.py to decide whether a query should be routed
to mode=hybrid (head) or mode=reranked (tail) on the reranker backend (:8004).
"""

# "$" is checked separately since it's not a whitespace-delimited word.
_PRICE_WORDS = [
    "under",
    "below",
    "less than",
    "between",
    "cheap",
    "budget",
    "affordable",
    "premium",
    "luxury",
]

_ATTRIBUTE_WORDS = [
    "waterproof",
    "wireless",
    "battery",
    "lightweight",
    "durable",
    "eco-friendly",
    "organic",
    "cruelty-free",
    "noise cancelling",
    "bluetooth",
    "rechargeable",
]

_USE_CASE_PHRASES = [
    "for gym",
    "for travel",
    "for work",
    "for beginners",
    "for sensitive skin",
    "for oily skin",
    "for running",
    "for hiking",
    "for office",
    "for gaming",
]


def classify_query(query: str) -> str:
    """Return 'head' or 'tail' for the given English search query."""
    q = query.lower().strip()

    if len(q.split()) >= 5:
        return "tail"

    if "$" in q or any(word in q for word in _PRICE_WORDS):
        return "tail"

    if any(word in q for word in _ATTRIBUTE_WORDS):
        return "tail"

    if any(phrase in q for phrase in _USE_CASE_PHRASES):
        return "tail"

    return "head"
