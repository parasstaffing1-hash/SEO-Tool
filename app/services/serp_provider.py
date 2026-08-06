from __future__ import annotations

import re
from typing import Protocol

from app.core.config import get_settings
from app.services.text import normalize_keyword


class SerpProvider(Protocol):
    name: str
    is_demo: bool

    def collect(
        self,
        keyword: str,
        country_code: str,
        language_code: str,
        device: str,
        max_results: int,
    ) -> list[dict]:
        ...


class DemoSerpProvider:
    """A deterministic fixture provider for local development and QA.

    It deliberately mirrors the shape of a rich SERP response without scraping
    search engines. Live deployments must replace this adapter with an authorized
    data provider.
    """

    name = "demo"
    is_demo = True

    def collect(
        self,
        keyword: str,
        country_code: str,
        language_code: str,
        device: str,
        max_results: int,
    ) -> list[dict]:
        normalized = normalize_keyword(keyword)
        slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-") or "query"
        is_local = any(
            token in normalized
            for token in ("near me", "dentist", "coffee shop", "restaurant", "hotel")
        )
        is_commercial = any(
            token in normalized
            for token in ("best", "buy", "price", "pricing", "laptop", "iphone", "software")
        )
        is_product = any(
            token in normalized
            for token in ("iphone", "laptop", "amazon", "tesla", "camera", "phone")
        )
        is_brand = normalized in {"openai", "semrush", "amazon"} or "openai" in normalized
        is_news = any(token in normalized for token in ("news", "latest", "current", "breaking"))
        is_video = any(token in normalized for token in ("tutorial", "video", "course"))
        is_weather = "weather" in normalized or "forecast" in normalized

        results: list[dict] = []

        def add(
            result_type: str,
            title: str,
            snippet: str | None = None,
            *,
            url: str | None = None,
            domain: str | None = None,
            metadata: dict | None = None,
        ) -> None:
            results.append(
                {
                    "position": None,
                    "result_type": result_type,
                    "title": title,
                    "url": url,
                    "domain": domain,
                    "snippet": snippet,
                    "metadata": metadata or {},
                }
            )

        if is_weather:
            add(
                "weather",
                f"Weather for {keyword}",
                f"Current conditions and forecast for {keyword}.",
                metadata={"temperature": "22°C", "condition": "Clear", "forecast_days": 7},
            )
        if is_news:
            add(
                "top_stories",
                f"Top stories for {keyword}",
                f"The latest headlines and reporting about {keyword}.",
                metadata={"publisher": "Atlas News", "freshness": "2 hours ago"},
            )
        if not is_weather:
            add(
                "ai_overview",
                f"AI overview for {keyword}",
                f"AI-generated overview for {keyword}.",
                metadata={"source_count": 3},
            )
        add(
            "featured_snippet",
            f"Complete guide to {keyword}",
            f"A concise answer and practical overview of {keyword}.",
            url=f"https://example.com/{slug}",
            domain="example.com",
            metadata={"format": "paragraph", "word_count": 54},
        )
        add(
            "people_also_ask",
            f"Questions about {keyword}",
            f"Frequently asked questions about {keyword}.",
            metadata={"question_count": 4, "questions": [f"What is {keyword}?", f"How does {keyword} work?"]},
        )
        if is_local:
            add(
                "local_pack",
                f"Local results for {keyword}",
                f"Nearby businesses and locations for {keyword}.",
                metadata={
                    "business_count": 3,
                    "listings": [
                        {
                            "name": f"Central {keyword.title()}",
                            "rating": 4.7,
                            "reviews": 218,
                            "address": "12 Market Street",
                            "phone": "+1 555 010 1000",
                            "website": "https://maps.example.com/business-1",
                        },
                        {
                            "name": f"The {keyword.title()} Co.",
                            "rating": 4.5,
                            "reviews": 143,
                            "address": "88 King Road",
                            "phone": "+1 555 010 1001",
                            "website": "https://maps.example.com/business-2",
                        },
                    ],
                },
            )
        if is_commercial or is_product:
            add(
                "shopping",
                f"Shopping results for {keyword}",
                f"Products, pricing, and sellers for {keyword}.",
                metadata={
                    "product_count": 4,
                    "products": [
                        {
                            "name": f"{keyword.title()} Pro",
                            "price": "$999.00",
                            "availability": "In stock",
                            "reviews": 482,
                            "seller": "Atlas Commerce",
                        },
                        {
                            "name": f"{keyword.title()} Essentials",
                            "price": "$699.00",
                            "availability": "Ships tomorrow",
                            "reviews": 291,
                            "seller": "Market Direct",
                        },
                    ],
                },
            )
            add(
                "ads",
                f"Sponsored results for {keyword}",
                f"Paid search placements for {keyword}.",
                metadata={"ad_count": 3, "cpc_estimate": 6.42},
            )
        if is_video:
            add(
                "videos",
                f"Videos about {keyword}",
                f"Video tutorials and explainers about {keyword}.",
                metadata={
                    "video_count": 5,
                    "videos": [
                        {"platform": "YouTube", "channel": "Atlas Academy", "duration": "12:48"},
                        {"platform": "YouTube", "channel": "Practical Tech", "duration": "08:31"},
                    ],
                },
            )
        if is_news:
            add(
                "news",
                f"News about {keyword}",
                f"Recent coverage and publisher reporting about {keyword}.",
                metadata={
                    "article_count": 6,
                    "publisher": "Atlas News",
                    "publication_date": "2026-08-06",
                    "freshness": "2 hours ago",
                },
            )
        if is_brand:
            official_domain = "openai.com" if "openai" in normalized else f"{slug}.com"
            add(
                "knowledge_panel",
                keyword.title(),
                f"Knowledge information about {keyword}.",
                domain=official_domain,
                metadata={"entity_type": "brand", "official_domain": official_domain},
            )
            add(
                "sitelinks",
                f"Sitelinks for {keyword}",
                "Official pages and destinations.",
                domain=official_domain,
                metadata={"links": ["About", "Products", "Research", "Contact"]},
            )
            add(
                "social_profiles",
                f"Social profiles for {keyword}",
                "Official social profiles and channels.",
                metadata={"profiles": ["LinkedIn", "YouTube", "X"]},
            )
        add(
            "images",
            f"Images for {keyword}",
            f"Visual results for {keyword}.",
            metadata={"image_count": 20},
        )
        add(
            "related_searches",
            f"Related searches for {keyword}",
            f"Searches related to {keyword}.",
            metadata={"queries": [f"{keyword} guide", f"{keyword} examples", f"{keyword} tools"]},
        )

        domains = [
            "example.com",
            "search.example.com",
            "insights.example.org",
            "academy.example.net",
            "review.example.io",
        ]
        organic_count = max(1, max_results - len(results))
        for position in range(1, organic_count + 1):
            if is_brand and position == 1:
                domain = "openai.com" if "openai" in normalized else f"{slug}.com"
                official = True
            else:
                domain = domains[(position - 1) % len(domains)]
                official = False
            results.append(
                {
                    "position": position,
                    "result_type": "organic",
                    "title": f"{keyword.title()} — resource {position}",
                    "url": f"https://{domain}/{slug}/{position}",
                    "domain": domain,
                    "snippet": f"A useful resource about {keyword}, published by {domain}.",
                    "metadata": {
                        "meta_description": f"Learn more about {keyword} with practical guidance.",
                        "search_intent": "commercial" if is_commercial else "informational",
                        "is_official": official,
                        "domain_authority": max(18, 92 - position // 2),
                        "page_authority": max(12, 88 - position // 2),
                        "backlinks": max(24, 12_000 - position * 73),
                        "referring_domains": max(8, 1_200 - position * 11),
                        "estimated_traffic": max(80, 42_000 - position * 320),
                        "ranking_keywords": max(12, 8_100 - position * 90),
                        "https": True,
                        "indexable": True,
                    },
                }
            )

        return results[:max_results]


def get_serp_provider() -> SerpProvider:
    settings = get_settings()
    if settings.serp_provider == "dataforseo":
        from app.services.dataforseo import get_dataforseo_serp_provider

        return get_dataforseo_serp_provider()
    if settings.serp_provider != "demo" or not settings.demo_mode:
        raise RuntimeError(
            "No live SERP provider is configured. Add a credentialed provider adapter."
        )
    return DemoSerpProvider()
