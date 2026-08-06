from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.services.providers import ProviderKeyword
from app.services.text import normalize_keyword


LOCATION_NAMES = {
    "US": "United States",
    "GB": "United Kingdom",
    "UK": "United Kingdom",
    "IN": "India",
    "FR": "France",
    "DE": "Germany",
    "ES": "Spain",
    "CA": "Canada",
    "AU": "Australia",
}

QUESTION_PREFIXES = ("what ", "how ", "why ", "when ", "where ", "can ", "is ", "are ")


class DataForSeoError(RuntimeError):
    """An upstream error that is safe to expose without credentials or payloads."""


@dataclass(frozen=True)
class DataForSeoConfig:
    login: str
    password: str
    base_url: str
    timeout: float

    @classmethod
    def from_settings(cls, settings: Settings) -> "DataForSeoConfig":
        if not settings.dataforseo_login or not settings.dataforseo_password:
            raise DataForSeoError(
                "DataForSEO credentials are not configured. Set DATAFORSEO_LOGIN and DATAFORSEO_PASSWORD."
            )
        return cls(
            login=settings.dataforseo_login.get_secret_value(),
            password=settings.dataforseo_password.get_secret_value(),
            base_url=settings.dataforseo_base_url.rstrip("/"),
            timeout=settings.dataforseo_timeout_seconds,
        )


class DataForSeoClient:
    def __init__(self, config: DataForSeoConfig):
        self.config = config

    def post(self, path: str, payload: list[dict[str, Any]]) -> dict[str, Any]:
        try:
            response = httpx.post(
                f"{self.config.base_url}{path}",
                json=payload,
                auth=(self.config.login, self.config.password),
                headers={"Content-Type": "application/json"},
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            body = response.json()
        except httpx.TimeoutException as error:
            raise DataForSeoError("DataForSEO request timed out.") from error
        except httpx.HTTPStatusError as error:
            raise DataForSeoError(
                f"DataForSEO returned HTTP {error.response.status_code}."
            ) from error
        except (httpx.HTTPError, ValueError) as error:
            raise DataForSeoError("DataForSEO returned an invalid response.") from error

        if body.get("status_code") != 20000:
            raise DataForSeoError(
                f"DataForSEO request failed ({body.get('status_code', 'unknown')})."
            )

        tasks = body.get("tasks") or []
        if not tasks:
            raise DataForSeoError("DataForSEO returned no task result.")
        task = tasks[0]
        if task.get("status_code") != 20000:
            raise DataForSeoError(
                f"DataForSEO task failed ({task.get('status_code', 'unknown')})."
            )
        return task


class DataForSeoKeywordProvider:
    name = "dataforseo"

    def __init__(self, client: DataForSeoClient):
        self.client = client

    def discover(
        self,
        seeds: list[str],
        country_code: str,
        limit: int,
        include_questions: bool,
        language_code: str = "en",
    ) -> list[ProviderKeyword]:
        task = self.client.post(
            "/v3/dataforseo_labs/google/keyword_ideas/live",
            [
                {
                    "keywords": seeds[:200],
                    "location_name": LOCATION_NAMES.get(country_code.upper(), country_code.upper()),
                    "language_code": language_code,
                    "include_serp_info": False,
                    "limit": min(max(limit, 1), 1000),
                    "order_by": ["keyword_info.search_volume,desc"],
                }
            ],
        )
        result = (task.get("result") or [{}])[0]
        items = result.get("items") or []
        output: list[ProviderKeyword] = []
        for rank, item in enumerate(items, start=1):
            keyword = str(item.get("keyword") or "").strip()
            if not keyword:
                continue
            if not include_questions and normalize_keyword(keyword).startswith(QUESTION_PREFIXES):
                continue
            info = item.get("keyword_info") or {}
            properties = item.get("keyword_properties") or {}
            monthly = [
                {
                    "month": f"{entry.get('year', 0):04d}-{entry.get('month', 0):02d}",
                    "volume": int(entry.get("search_volume") or 0),
                }
                for entry in (info.get("monthly_searches") or [])
                if entry.get("year") and entry.get("month")
            ]
            yield_value = ProviderKeyword(
                keyword=keyword,
                source="provider",
                provider_rank=rank,
                search_volume=int(info.get("search_volume") or 0),
                cpc=float(info.get("cpc") or 0),
                competition=float(info.get("competition") or 0),
                difficulty=float(properties.get("keyword_difficulty") or 0),
                monthly_volumes=monthly,
                is_demo_data=False,
            )
            output.append(yield_value)
        return output


SERP_TYPE_MAP = {
    "organic": "organic",
    "answer_box": "featured_snippet",
    "featured_snippet": "featured_snippet",
    "people_also_ask": "people_also_ask",
    "related_searches": "related_searches",
    "local_pack": "local_pack",
    "map": "local_pack",
    "local_services": "local_pack",
    "shopping": "shopping",
    "popular_products": "shopping",
    "product_considerations": "shopping",
    "paid": "ads",
    "commercial_units": "ads",
    "video": "videos",
    "short_videos": "videos",
    "images": "images",
    "news": "news",
    "top_stories": "top_stories",
    "knowledge_graph": "knowledge_panel",
    "ai_overview": "ai_overview",
    "twitter": "social_profiles",
}


def _result_metadata(item: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "type",
        "rank_group",
        "rank_absolute",
        "position",
        "items",
        "item_types",
        "publisher",
        "source",
        "publication_date",
        "price",
        "rating",
        "reviews_count",
        "seller",
        "description",
        "snippet",
        "duration",
        "channel",
        "phone",
        "address",
        "links",
        "profiles",
    }
    metadata = {key: value for key, value in item.items() if key in allowed}
    if isinstance(metadata.get("items"), list):
        metadata["items"] = metadata["items"][:20]
    return metadata


class DataForSeoSerpProvider:
    name = "dataforseo"
    is_demo = False

    def __init__(self, client: DataForSeoClient):
        self.client = client

    def collect(
        self,
        keyword: str,
        country_code: str,
        language_code: str,
        device: str,
        max_results: int,
    ) -> list[dict]:
        task = self.client.post(
            "/v3/serp/google/organic/live/advanced",
            [
                {
                    "keyword": keyword,
                    "location_name": LOCATION_NAMES.get(country_code.upper(), country_code.upper()),
                    "language_code": language_code,
                    "device": device,
                    "depth": min(max(max_results, 10), 200),
                }
            ],
        )
        result = (task.get("result") or [{}])[0]
        normalized: list[dict] = []
        for item in result.get("items") or []:
            raw_type = str(item.get("type") or "organic").lower()
            result_type = SERP_TYPE_MAP.get(raw_type, "organic")
            normalized.append(
                {
                    "position": item.get("rank_absolute") if result_type == "organic" else None,
                    "result_type": result_type,
                    "title": item.get("title") or item.get("main_title"),
                    "url": item.get("url"),
                    "domain": item.get("domain"),
                    "snippet": item.get("description") or item.get("snippet") or item.get("text"),
                    "metadata": _result_metadata(item),
                }
            )
        return normalized


def get_dataforseo_keyword_provider() -> DataForSeoKeywordProvider:
    return DataForSeoKeywordProvider(DataForSeoClient(DataForSeoConfig.from_settings(get_settings())))


def get_dataforseo_serp_provider() -> DataForSeoSerpProvider:
    return DataForSeoSerpProvider(DataForSeoClient(DataForSeoConfig.from_settings(get_settings())))
