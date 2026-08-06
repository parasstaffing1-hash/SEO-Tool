from collections import Counter, defaultdict
from dataclasses import dataclass

from app.services.text import normalize_keyword, topic_hint

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
except ImportError:
    TfidfVectorizer = None
    cosine_similarity = None


@dataclass(frozen=True)
class ClusterCandidate:
    id: str
    keyword: str
    volume: int
    opportunity: float
    intent: str


@dataclass(frozen=True)
class ClusterPlan:
    label: str
    parent_id: str
    primary_intent: str
    member_ids: list[str]


def cluster_keywords(
    candidates: list[ClusterCandidate],
    threshold: float = 0.28,
) -> list[ClusterPlan]:
    if not candidates:
        return []

    if len(candidates) == 1:
        item = candidates[0]
        return [
            ClusterPlan(
                label=topic_hint(item.keyword),
                parent_id=item.id,
                primary_intent=item.intent,
                member_ids=[item.id],
            )
        ]

    texts = [candidate.keyword for candidate in candidates]

    if TfidfVectorizer is not None:
        matrix = TfidfVectorizer(
            ngram_range=(1, 2),
            token_pattern=r"(?u)\b\w+\b",
        ).fit_transform(texts)
        similarities = cosine_similarity(matrix)
    else:
        similarities = _lexical_similarity(texts)

    groups = _DisjointSet(len(candidates))

    for left in range(len(candidates)):
        for right in range(left + 1, len(candidates)):
            same_intent = candidates[left].intent == candidates[right].intent
            similarity = similarities[left][right]

            if similarity >= threshold and (
                same_intent or similarity >= 0.70
            ):
                groups.union(left, right)

    grouped: dict[int, list[ClusterCandidate]] = defaultdict(list)

    for index, candidate in enumerate(candidates):
        grouped[groups.find(index)].append(candidate)

    plans = []

    for members in grouped.values():
        parent = max(
            members,
            key=lambda item: (
                item.volume,
                item.opportunity,
                -len(item.keyword.split()),
            ),
        )

        primary_intent = Counter(
            member.intent for member in members
        ).most_common(1)[0][0]

        plans.append(
            ClusterPlan(
                label=topic_hint(parent.keyword),
                parent_id=parent.id,
                primary_intent=primary_intent,
                member_ids=[member.id for member in members],
            )
        )

    return plans


def _lexical_similarity(texts: list[str]) -> list[list[float]]:
    sets = [
        set(normalize_keyword(text).split())
        for text in texts
    ]

    matrix = []

    for left in sets:
        row = []

        for right in sets:
            union = left | right
            score = len(left & right) / len(union) if union else 0
            row.append(score)

        matrix.append(row)

    return matrix


class _DisjointSet:
    def __init__(self, size: int):
        self.parent = list(range(size))

    def find(self, value: int) -> int:
        while self.parent[value] != value:
            self.parent[value] = self.parent[self.parent[value]]
            value = self.parent[value]
        return value

    def union(self, left: int, right: int) -> None:
        left_root = self.find(left)
        right_root = self.find(right)

        if left_root != right_root:
            self.parent[right_root] = left_root
