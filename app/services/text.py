import re
import unicodedata


_NON_WORD = re.compile(r"[^\w]+", re.UNICODE)


def normalize_keyword(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    value = _NON_WORD.sub(" ", value)
    return " ".join(value.split())


def topic_hint(keyword: str) -> str:
    modifiers = {
        "best",
        "top",
        "cheap",
        "free",
        "buy",
        "pricing",
        "price",
        "review",
        "reviews",
        "compare",
        "comparison",
        "vs",
        "how",
        "what",
        "why",
        "guide",
    }
    tokens = [
        token
        for token in normalize_keyword(keyword).split()
        if token not in modifiers
    ]
    return " ".join(tokens) or normalize_keyword(keyword)
