from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class SerpCollectRequest(BaseModel):
    keyword: str = Field(min_length=1, max_length=512)
    country_code: str = Field(default="US", min_length=2, max_length=2)
    language_code: str = Field(default="en", max_length=12)
    device: str = Field(default="desktop", pattern="^(desktop|mobile)$")
    max_results: int = Field(default=20, ge=5, le=100)


class SerpBatchRequest(BaseModel):
    keywords: list[str] = Field(min_length=1, max_length=100)
    country_code: str = Field(default="US", min_length=2, max_length=2)
    language_code: str = Field(default="en", max_length=12)
    device: str = Field(default="desktop", pattern="^(desktop|mobile)$")
    max_results: int = Field(default=20, ge=5, le=100)

    @field_validator("keywords")
    @classmethod
    def clean_keywords(cls, values: list[str]) -> list[str]:
        cleaned = list(dict.fromkeys(value.strip() for value in values if value.strip()))
        if not cleaned:
            raise ValueError("At least one keyword is required.")
        return cleaned


class SerpBatchItem(BaseModel):
    keyword: str
    snapshot_id: str
    result_count: int
    feature_counts: dict[str, int]


class SerpBatchResponse(BaseModel):
    total: int
    completed: int
    items: list[SerpBatchItem]
    is_demo_data: bool


class SerpResultResponse(BaseModel):
    id: str
    position: int | None
    result_type: str
    title: str | None
    url: str | None
    domain: str | None
    snippet: str | None
    metadata: dict


class SerpSnapshotResponse(BaseModel):
    id: str
    project_id: str
    keyword: str
    country_code: str
    language_code: str
    device: str
    provider: str
    captured_at: datetime
    is_demo_data: bool
    results: list[SerpResultResponse]


class SerpHistoryResponse(BaseModel):
    keyword: str
    snapshots: list[SerpSnapshotResponse]


class SerpReportResponse(BaseModel):
    keyword: str
    snapshot_id: str
    result_count: int
    feature_counts: dict[str, int]
    domains: list[str]
    has_ai_overview: bool
    has_featured_snippet: bool
    has_people_also_ask: bool
    has_local_pack: bool
    has_shopping: bool
    has_videos: bool
    has_images: bool
    has_news: bool
    has_knowledge_panel: bool
    has_ads: bool = False
    has_related_searches: bool = False
    has_weather: bool = False
    has_top_stories: bool = False
    has_sitelinks: bool = False
    has_social_profiles: bool = False
