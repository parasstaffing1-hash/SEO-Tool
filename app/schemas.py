from datetime import datetime

from pydantic import BaseModel, Field


class SerpCollectRequest(BaseModel):
    keyword: str = Field(min_length=1, max_length=512)
    country_code: str = Field(default="US", min_length=2, max_length=2)
    language_code: str = Field(default="en", max_length=12)
    device: str = Field(default="desktop", pattern="^(desktop|mobile)$")
    max_results: int = Field(default=20, ge=5, le=100)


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
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    target_domain: str = Field(min_length=3, max_length=255)
    country_code: str = Field(default="US", min_length=2, max_length=2)
    language_code: str = Field(default="en", max_length=12)

    @field_validator("target_domain")
    @classmethod
    def clean_domain(cls, value: str) -> str:
        value = value.strip().lower()
        value = value.removeprefix("https://").removeprefix("http://")
        value = value.rstrip("/")
        if not value or "/" in value or "?" in value or "#" in value:
            raise ValueError("Use a host only, such as example.com.")
        return value

    @field_validator("country_code")
    @classmethod
    def clean_country(cls, value: str) -> str:
        return value.strip().upper()


class ProjectResponse(APIModel):
    id: str
    name: str
    target_domain: str
    country_code: str
    language_code: str
    created_at: datetime


class ResearchRunCreate(BaseModel):
    seeds: list[str] = Field(min_length=1, max_length=10)
    limit: int = Field(default=40, ge=5, le=200)
    device: Literal["desktop", "mobile"] = "desktop"
    include_questions: bool = True

    @field_validator("seeds")
    @classmethod
    def clean_seeds(cls, values: list[str]) -> list[str]:
        values = [value.strip() for value in values if value.strip()]
        if not values:
            raise ValueError("At least one seed is required.")
        return list(dict.fromkeys(values))


class ResearchRunResponse(APIModel):
    id: str
    project_id: str
    status: str
    provider: str
    seed_keywords: list[str]
    configuration: dict
    started_at: datetime | None
    completed_at: datetime | None
    error_message: str | None
    created_at: datetime


class KeywordResponse(BaseModel):
    id: str
    keyword: str
    source: str
    search_volume: int | None
    cpc: float | None
    currency: str
    competition: float | None
    difficulty: float | None
    intent: str
    trend: str
    seasonality: str
    opportunity_score: float | None
    score_confidence: float
    score_components: dict
    monthly_volumes: list[dict]
    parent_topic: str | None
    cluster_id: str | None
    is_demo_data: bool


class KeywordListResponse(BaseModel):
    items: list[KeywordResponse]
    total: int
    is_demo_data: bool


class TopicResponse(BaseModel):
    id: str
    label: str
    parent_keyword: str | None
    primary_intent: str
    keyword_count: int
    keywords: list[str]


class AlertRuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    minimum_opportunity: float = Field(default=70, ge=0, le=100)
    intent: Literal[
        "informational",
        "navigational",
        "commercial",
        "transactional",
    ] | None = None


class AlertRuleResponse(APIModel):
    id: str
    project_id: str
    name: str
    minimum_opportunity: float
    intent: str | None
    is_active: bool
    created_at: datetime
