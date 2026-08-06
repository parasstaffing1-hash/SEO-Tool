from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def new_id() -> str:
    return str(uuid4())


def utc_now() -> datetime:
    return datetime.now(UTC)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    target_domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, default="US")
    language_code: Mapped[str] = mapped_column(String(12), nullable=False, default="en")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    research_runs: Mapped[list[ResearchRun]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    competitor_keywords: Mapped[list[CompetitorKeyword]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    alert_rules: Mapped[list[AlertRule]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )


class ResearchRun(Base):
    __tablename__ = "research_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued", index=True)
    provider: Mapped[str] = mapped_column(String(64), nullable=False, default="demo")
    seed_keywords: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    configuration: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    project: Mapped[Project] = relationship(back_populates="research_runs")
    keywords: Mapped[list[RunKeyword]] = relationship(
        back_populates="research_run",
        cascade="all, delete-orphan",
    )
    metric_snapshots: Mapped[list[KeywordMetricSnapshot]] = relationship(
        back_populates="research_run",
        cascade="all, delete-orphan",
    )
    topic_clusters: Mapped[list[TopicCluster]] = relationship(
        back_populates="research_run",
        cascade="all, delete-orphan",
    )


class KeywordScope(Base):
    __tablename__ = "keyword_scopes"
    __table_args__ = (
        UniqueConstraint(
            "normalized_keyword",
            "country_code",
            "language_code",
            "device",
            "search_engine",
            name="uq_keyword_scope",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    keyword: Mapped[str] = mapped_column(String(512), nullable=False)
    normalized_keyword: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, default="US")
    language_code: Mapped[str] = mapped_column(String(12), nullable=False, default="en")
    device: Mapped[str] = mapped_column(String(16), nullable=False, default="desktop")
    search_engine: Mapped[str] = mapped_column(String(16), nullable=False, default="google")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    metric_snapshots: Mapped[list[KeywordMetricSnapshot]] = relationship(
        back_populates="scope",
    )
    run_keywords: Mapped[list[RunKeyword]] = relationship(
        back_populates="scope",
    )


class KeywordMetricSnapshot(Base):
    __tablename__ = "keyword_metric_snapshots"
    __table_args__ = (
        UniqueConstraint("research_run_id", "scope_id", name="uq_metric_snapshot"),
        Index("ix_metric_scope_observed", "scope_id", "observed_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    research_run_id: Mapped[str] = mapped_column(
        ForeignKey("research_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scope_id: Mapped[str] = mapped_column(
        ForeignKey("keyword_scopes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    search_volume: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cpc: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    competition: Mapped[float | None] = mapped_column(Float, nullable=True)
    provider_difficulty: Mapped[float | None] = mapped_column(Float, nullable=True)
    monthly_volumes: Mapped[list[dict]] = mapped_column(JSON, nullable=False, default=list)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    research_run: Mapped[ResearchRun] = relationship(back_populates="metric_snapshots")
    scope: Mapped[KeywordScope] = relationship(back_populates="metric_snapshots")
    run_keyword: Mapped[RunKeyword | None] = relationship(
        back_populates="metric_snapshot",
        uselist=False,
    )


class RunKeyword(Base):
    __tablename__ = "run_keywords"
    __table_args__ = (
        UniqueConstraint("research_run_id", "scope_id", name="uq_run_keyword"),
        Index("ix_run_keyword_opportunity", "research_run_id", "opportunity_score"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    research_run_id: Mapped[str] = mapped_column(
        ForeignKey("research_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scope_id: Mapped[str] = mapped_column(
        ForeignKey("keyword_scopes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    metric_snapshot_id: Mapped[str] = mapped_column(
        ForeignKey("keyword_metric_snapshots.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="related")
    provider_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    intent: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="informational",
        index=True,
    )
    intent_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    trend: Mapped[str] = mapped_column(String(16), nullable=False, default="stable")
    seasonality: Mapped[str] = mapped_column(String(16), nullable=False, default="low")
    difficulty: Mapped[float | None] = mapped_column(Float, nullable=True)
    opportunity_score: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    score_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    score_components: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    cluster_id: Mapped[str | None] = mapped_column(
        ForeignKey("topic_clusters.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    parent_topic: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    research_run: Mapped[ResearchRun] = relationship(back_populates="keywords")
    scope: Mapped[KeywordScope] = relationship(back_populates="run_keywords")
    metric_snapshot: Mapped[KeywordMetricSnapshot] = relationship(
        back_populates="run_keyword",
    )
    cluster: Mapped[TopicCluster | None] = relationship(
        back_populates="members",
        foreign_keys=[cluster_id],
    )


class TopicCluster(Base):
    __tablename__ = "topic_clusters"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    research_run_id: Mapped[str] = mapped_column(
        ForeignKey("research_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    label: Mapped[str] = mapped_column(String(512), nullable=False)
    parent_run_keyword_id: Mapped[str | None] = mapped_column(
        ForeignKey("run_keywords.id", ondelete="SET NULL"),
        nullable=True,
    )
    primary_intent: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="informational",
    )
    keyword_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    research_run: Mapped[ResearchRun] = relationship(back_populates="topic_clusters")
    parent_keyword: Mapped[RunKeyword | None] = relationship(
        foreign_keys=[parent_run_keyword_id],
        post_update=True,
    )
    members: Mapped[list[RunKeyword]] = relationship(
        back_populates="cluster",
        foreign_keys=[RunKeyword.cluster_id],
    )


class CompetitorKeyword(Base):
    __tablename__ = "competitor_keywords"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "domain",
            "normalized_keyword",
            name="uq_competitor_keyword",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    domain: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    keyword: Mapped[str] = mapped_column(String(512), nullable=False)
    normalized_keyword: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    volume: Mapped[int | None] = mapped_column(Integer, nullable=True)
    url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    difficulty: Mapped[float | None] = mapped_column(Float, nullable=True)
    intent: Mapped[str | None] = mapped_column(String(24), nullable=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    project: Mapped[Project] = relationship(back_populates="competitor_keywords")


class AlertRule(Base):
    __tablename__ = "alert_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    minimum_opportunity: Mapped[float] = mapped_column(Float, nullable=False, default=70)
    intent: Mapped[str | None] = mapped_column(String(24), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    project: Mapped[Project] = relationship(back_populates="alert_rules")


class SerpSnapshot(Base):
    __tablename__ = "serp_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    keyword: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    normalized_keyword: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
        index=True,
    )
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, default="US")
    language_code: Mapped[str] = mapped_column(String(12), nullable=False, default="en")
    device: Mapped[str] = mapped_column(String(16), nullable=False, default="desktop")
    provider: Mapped[str] = mapped_column(String(64), nullable=False, default="demo")
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    raw_payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    results: Mapped[list[SerpResult]] = relationship(
        back_populates="snapshot",
        cascade="all, delete-orphan",
    )


class SerpResult(Base):
    __tablename__ = "serp_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    snapshot_id: Mapped[str] = mapped_column(
        ForeignKey("serp_snapshots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    result_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    snapshot: Mapped[SerpSnapshot] = relationship(back_populates="results")
