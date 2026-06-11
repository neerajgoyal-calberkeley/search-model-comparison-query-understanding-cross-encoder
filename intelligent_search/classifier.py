"""
Coupang Search — English Head/Tail Query Classifier (Day 5)

Pure rule-based classification, no API calls. Runs in < 1ms and is used by
intelligent_search/server_en.py and backend/pipeline_server.py to decide
whether a query should be routed to mode=hybrid (head / head_or_torso) or
mode=reranked (tail).
"""

# Strong signal: an explicit price ceiling (worth 2 points on its own).
_PRICE_WORDS = [
    "under $", "below $", "less than $", "budget", "cheap", "affordable",
    "under 1", "under 2", "under 3", "under 4", "under 5",
]

# Specific technical attribute — only the first match counts (max 1 point).
_ATTRIBUTE_WORDS = [
    "waterproof", "noise cancelling", "noise-cancelling",
    "battery life", "cruelty-free", "cruelty free",
    "organic", "hypoallergenic", "lightweight",
    "anti-aging", "anti aging", "spf", "hepa",
    "non-slip", "non slip", "adjustable", "rechargeable",
    "wide fit", "extra wide", "hot-swap", "rgb backlit",
]

# Specific use-case phrase (must be a phrase, not just the bare word "for").
_USE_CASE_PHRASES = [
    "for hiking", "for running", "for travel",
    "for gym", "for office", "for sensitive skin",
    "for beginners", "for swimming", "for cycling",
    "for gaming", "for hot sleepers", "for pet hair",
    "for oily skin", "for dry skin", "for college",
    "for programming", "for work", "for outdoor",
]

# Skin/hair/fit specificity.
_SPECIFIC_PHRASES = [
    "sensitive skin", "oily skin", "dry skin",
    "combination skin", "damaged hair", "color treated",
    "wide feet", "narrow feet", "overpronation",
]


def _classify_with_signals(query: str) -> tuple[str, int]:
    """Return (tier, tail_signals). tier is 'head', 'tail', or 'head_or_torso'."""
    tokens = query.lower().split()
    q = query.lower()

    # Head: 1-2 words
    if len(tokens) <= 2:
        return "head", 0

    # Tail: 6+ words always
    if len(tokens) >= 6:
        return "tail", 0

    # 3-5 words: count signals
    tail_signals = 0

    # Price constraint = strong signal (2 points)
    if any(w in q for w in _PRICE_WORDS):
        tail_signals += 2

    # Specific technical attribute = 1 point (max 1 point from attributes)
    for attr in _ATTRIBUTE_WORDS:
        if attr in q:
            tail_signals += 1
            break

    # Specific use case phrase = 1 point
    if any(uc in q for uc in _USE_CASE_PHRASES):
        tail_signals += 1

    # Skin/hair type specificity = 1 point
    if any(s in q for s in _SPECIFIC_PHRASES):
        tail_signals += 1

    # Need 2+ signals for a 3-5 word query to be tail
    if tail_signals >= 2:
        return "tail", tail_signals

    return "head_or_torso", tail_signals


def classify_query(query: str) -> str:
    """Return 'head', 'tail', or 'head_or_torso' for the given English search query."""
    return _classify_with_signals(query)[0]
