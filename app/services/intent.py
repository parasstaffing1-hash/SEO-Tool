from dataclasses import dataclass

from app.services.text import normalize_keyword


@dataclass(frozen=True)
class IntentResult:
    label: str
    confidence: float


TRANSACTIONAL = {
    "buy",
    "price",
    "pricing",
    "coupon",
    "discount",
    "trial",
    "demo",
    "hire",
}

COMMERCIAL = {
    "best",
    "top",
    "review",
    "reviews",
    "compare",
    "comparison",
    "alternative",
    "alternatives",
    "software",
    "tool",
    "tools",
}

NAVIGATIONAL = {
    "login",
    "dashboard",
    "support",
    "documentation",
    "docs",
}


def classify_intent(keyword: str) -> IntentResult:
    tokens = set(normalize_keyword(keyword).split())

    if tokens & TRANSACTIONAL:
        return IntentResult("transactional", 0.90)

    if tokens & COMMERCIAL:
        return IntentResult("commercial", 0.82)

    if tokens & NAVIGATIONAL:
        return IntentResult("navigational", 0.76)

    return IntentResult("informational", 0.60)
