from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass
from datetime import date

from app.core.config import get_settings
from app.services.text import normalize_keyword


@dataclass(frozen=True)
class ProviderKeyword:
    keyword: str
    source: str
    provider_rank: int
    search_volume: int
    cpc: float
    competition: float
    difficulty: float
    monthly_volumes: list[dict]
    is_demo_data: bool


class DemoKeywordProvider:
    name = "demo"

    variants = (
        ("seed", "{seed}"),
        ("related", "{seed} tools"),
        ("related", "{seed} software"),
        ("commercial", "best {seed}"),
        ("commercial", "{seed} alternatives"),
        ("commercial", "{seed} pricing"),
        ("informational", "how to choose {seed}"),
        ("informational", "{seed} guide"),
        ("question", "what is {seed}"),
        ("question", "how does {seed} work"),
        ("transactional", "{seed} free trial"),
    )

    def discover(
        self,
        seeds: list[str],
        country_code: str,
        limit: int,
        include_questions: bool,
        language_code: str = "en",
    ) -> list[ProviderKeyword]:
        phrases: dict[str, tuple[str, str]] = {}

        for seed in seeds:
            for source, template in self.variants:
                if source == "question" and not include_questions:
                    continue
                keyword = template.format(seed=seed)
                phrases.setdefault(normalize_keyword(keyword), (keyword, source))

        return [
            self._make_metric(keyword, source, index, country_code)
            for index, (keyword, source) in enumerate(
                list(phrases.values())[:limit],
                start=1,
            )
        ]

    def _make_metric(
        self,
        keyword: str,
        source: str,
        rank: int,
        country_code: str,
    ) -> ProviderKeyword:
        seed = f"{normalize_keyword(keyword)}:{country_code}"
        randomizer = random.Random(
            int.from_bytes(hashlib.sha256(seed.encode()).digest()[:8], "big")
        )

        base_volume = randomizer.choice(
            [40, 70, 100, 160, 240, 360, 540, 800, 1200, 1800]
        )
        competition = round(randomizer.uniform(0.10, 0.95), 2)
        cpc = round(randomizer.uniform(0.50, 16.0), 2)
        difficulty = round(
            min(
                98,
                max(
                    5,
                    competition * 70
                    + math.log10(base_volume + 1) * 8
                    + randomizer.uniform(-7, 7),
                ),
            ),
            1,
        )

        monthly = []
        for month_offset in range(-11, 1):
            month = _shift_month(date.today().replace(day=1), month_offset)
            seasonal = 1 + randomizer.uniform(-0.25, 0.35)
            trend = 1 + (month_offset + 11) * randomizer.uniform(0.01, 0.035)
            monthly.append(
                {
                    "month": month.strftime("%Y-%m"),
                    "volume": max(
                        10,
                        int(base_volume * seasonal * trend / 10) * 10,
                    ),
                }
            )

        return ProviderKeyword(
            keyword=keyword,
            source=source,
            provider_rank=rank,
            search_volume=monthly[-1]["volume"],
            cpc=cpc,
            competition=competition,
            difficulty=difficulty,
            monthly_volumes=monthly,
            is_demo_data=True,
        )


def _shift_month(value: date, offset: int) -> date:
    total = value.year * 12 + value.month - 1 + offset
    year, month = divmod(total, 12)
    return date(year, month + 1, 1)


def get_keyword_provider() -> DemoKeywordProvider:
    settings = get_settings()

    if settings.keyword_provider == "dataforseo":
        from app.services.dataforseo import get_dataforseo_keyword_provider

        return get_dataforseo_keyword_provider()

    if settings.keyword_provider != "demo" or not settings.demo_mode:
        raise RuntimeError(
            "No live keyword provider is configured. Add a credentialed provider adapter."
        )

    return DemoKeywordProvider()
