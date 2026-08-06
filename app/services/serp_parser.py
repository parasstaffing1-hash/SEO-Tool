from dataclasses import dataclass


SUPPORTED_RESULT_TYPES = {
    "organic",
    "ai_overview",
    "featured_snippet",
    "people_also_ask",
    "local_pack",
    "shopping",
    "videos",
    "images",
    "news",
    "knowledge_panel",
    "ads",
    "related_searches",
    "weather",
    "top_stories",
    "sitelinks",
    "social_profiles",
}


@dataclass
class ParsedSerpResult:
    position: int | None
    result_type: str
    title: str | None
    url: str | None
    domain: str | None
    snippet: str | None
    metadata: dict


def parse_serp_results(payload: list[dict]) -> list[ParsedSerpResult]:
    parsed = []

    for item in payload:
        result_type = str(
            item.get("result_type", "organic")
        ).lower()

        if result_type not in SUPPORTED_RESULT_TYPES:
            result_type = "organic"

        parsed.append(
            ParsedSerpResult(
                position=item.get("position"),
                result_type=result_type,
                title=item.get("title"),
                url=item.get("url"),
                domain=item.get("domain"),
                snippet=item.get("snippet"),
                metadata=item.get("metadata", {}),
            )
        )

    return parsed
