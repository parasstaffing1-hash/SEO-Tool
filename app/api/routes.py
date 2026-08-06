from __future__ import annotations

import csv
import io
import math
from collections import Counter, defaultdict
from datetime import UTC, datetime

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import (
    AlertRule,
    CompetitorKeyword,
    KeywordMetricSnapshot,
    KeywordScope,
    Project,
    ResearchRun,
    RunKeyword,
    TopicCluster,
)
from app.db.session import get_db
from app.core.logging import get_logger
from app.core.config import get_settings
from app.schemas import (
    AlertRuleCreate,
    AlertRuleResponse,
    KeywordListResponse,
    KeywordResponse,
    ProjectCreate,
    ProjectResponse,
    ResearchRunCreate,
    ResearchRunResponse,
    TopicResponse,
)
from app.services.research import KeywordResearchService
from app.services.text import normalize_keyword, topic_hint


router = APIRouter(prefix="/api/v1")
logger = get_logger(__name__)


def get_project_or_404(db: Session, project_id: str) -> Project:
    project = db.get(Project, project_id)

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project was not found.",
        )

    return project


def get_run_or_404(
    db: Session,
    project_id: str,
    run_id: str,
) -> ResearchRun:
    run = db.scalar(
        select(ResearchRun).where(
            ResearchRun.id == run_id,
            ResearchRun.project_id == project_id,
        )
    )

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Research run was not found.",
        )

    return run


def keyword_response(record: RunKeyword) -> KeywordResponse:
    metric = record.metric_snapshot

    return KeywordResponse(
        id=record.id,
        keyword=record.scope.keyword,
        source=record.source,
        search_volume=metric.search_volume,
        cpc=metric.cpc,
        currency=metric.currency,
        competition=metric.competition,
        difficulty=record.difficulty,
        intent=record.intent,
        trend=record.trend,
        seasonality=record.seasonality,
        opportunity_score=record.opportunity_score,
        score_confidence=record.score_confidence,
        score_components=record.score_components,
        monthly_volumes=metric.monthly_volumes,
        parent_topic=record.parent_topic,
        cluster_id=record.cluster_id,
        is_demo_data=metric.is_demo_data,
    )


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "seo-intelligence",
        "version": get_settings().app_version,
    }


@router.post(
    "/projects",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
) -> Project:
    project = Project(**payload.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/projects", response_model=list[ProjectResponse])
def list_projects(
    db: Session = Depends(get_db),
) -> list[Project]:
    return list(
        db.scalars(
            select(Project).order_by(Project.created_at.desc())
        ).all()
    )


@router.post(
    "/projects/{project_id}/research-runs",
    response_model=ResearchRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_research_run(
    project_id: str,
    payload: ResearchRunCreate,
    db: Session = Depends(get_db),
) -> ResearchRun:
    get_project_or_404(db, project_id)

    try:
        return KeywordResearchService(db).execute(
            project_id,
            payload,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        logger.exception("keyword_research_failed", exc_info=True)
        raise HTTPException(
            status_code=502,
            detail="Keyword provider unavailable. Please retry later.",
        ) from error


@router.get(
    "/projects/{project_id}/research-runs",
    response_model=list[ResearchRunResponse],
)
def list_research_runs(
    project_id: str,
    db: Session = Depends(get_db),
) -> list[ResearchRun]:
    get_project_or_404(db, project_id)

    return list(
        db.scalars(
            select(ResearchRun)
            .where(ResearchRun.project_id == project_id)
            .order_by(ResearchRun.created_at.desc())
        ).all()
    )


@router.get(
    "/projects/{project_id}/research-runs/{run_id}/keywords",
    response_model=KeywordListResponse,
)
def list_keywords(
    project_id: str,
    run_id: str,
    query: str | None = Query(default=None),
    intent: str | None = Query(default=None),
    sort: str = Query(default="-opportunity"),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
) -> KeywordListResponse:
    get_run_or_404(db, project_id, run_id)

    statement = (
        select(RunKeyword)
        .join(RunKeyword.scope)
        .join(RunKeyword.metric_snapshot)
        .options(
            joinedload(RunKeyword.scope),
            joinedload(RunKeyword.metric_snapshot),
        )
        .where(RunKeyword.research_run_id == run_id)
    )

    if query:
        statement = statement.where(
            KeywordScope.normalized_keyword.contains(
                normalize_keyword(query)
            )
        )

    if intent:
        statement = statement.where(RunKeyword.intent == intent)

    sort_columns = {
        "opportunity": RunKeyword.opportunity_score,
        "difficulty": RunKeyword.difficulty,
        "volume": KeywordMetricSnapshot.search_volume,
        "cpc": KeywordMetricSnapshot.cpc,
        "keyword": KeywordScope.keyword,
    }

    descending = sort.startswith("-")
    sort_name = sort[1:] if descending else sort
    sort_column = sort_columns.get(
        sort_name,
        RunKeyword.opportunity_score,
    )

    statement = statement.order_by(
        sort_column.desc() if descending else sort_column.asc()
    ).limit(limit)

    records = db.scalars(statement).unique().all()
    items = [keyword_response(record) for record in records]

    return KeywordListResponse(
        items=items,
        total=len(items),
        is_demo_data=any(item.is_demo_data for item in items),
    )


@router.get(
    "/projects/{project_id}/research-runs/{run_id}/topics",
    response_model=list[TopicResponse],
)
def list_topics(
    project_id: str,
    run_id: str,
    db: Session = Depends(get_db),
) -> list[TopicResponse]:
    get_run_or_404(db, project_id, run_id)

    clusters = db.scalars(
        select(TopicCluster)
        .options(
            joinedload(TopicCluster.members).joinedload(
                RunKeyword.scope
            ),
            joinedload(TopicCluster.parent_keyword).joinedload(
                RunKeyword.scope
            ),
        )
        .where(TopicCluster.research_run_id == run_id)
        .order_by(TopicCluster.keyword_count.desc())
    ).unique().all()

    return [
        TopicResponse(
            id=cluster.id,
            label=cluster.label,
            parent_keyword=(
                cluster.parent_keyword.scope.keyword
                if cluster.parent_keyword
                else None
            ),
            primary_intent=cluster.primary_intent,
            keyword_count=cluster.keyword_count,
            keywords=[
                member.scope.keyword
                for member in cluster.members
            ],
        )
        for cluster in clusters
    ]


@router.get(
    "/projects/{project_id}/research-runs/{run_id}/export.csv"
)
def export_keywords(
    project_id: str,
    run_id: str,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    get_run_or_404(db, project_id, run_id)

    records = db.scalars(
        select(RunKeyword)
        .options(
            joinedload(RunKeyword.scope),
            joinedload(RunKeyword.metric_snapshot),
        )
        .where(RunKeyword.research_run_id == run_id)
        .order_by(RunKeyword.opportunity_score.desc())
    ).all()

    output = io.StringIO()
    fields = [
        "keyword",
        "volume",
        "cpc",
        "competition",
        "difficulty",
        "intent",
        "trend",
        "seasonality",
        "opportunity_score",
        "parent_topic",
    ]

    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()

    for record in records:
        metric = record.metric_snapshot
        writer.writerow(
            {
                "keyword": record.scope.keyword,
                "volume": metric.search_volume,
                "cpc": metric.cpc,
                "competition": metric.competition,
                "difficulty": record.difficulty,
                "intent": record.intent,
                "trend": record.trend,
                "seasonality": record.seasonality,
                "opportunity_score": record.opportunity_score,
                "parent_topic": record.parent_topic,
            }
        )

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                f'attachment; filename="keyword-research-{run_id}.csv"'
            )
        },
    )


@router.post(
    "/projects/{project_id}/alert-rules",
    response_model=AlertRuleResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_alert_rule(
    project_id: str,
    payload: AlertRuleCreate,
    db: Session = Depends(get_db),
) -> AlertRule:
    get_project_or_404(db, project_id)

    rule = AlertRule(
        project_id=project_id,
        **payload.model_dump(),
    )

    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.post(
    "/projects/{project_id}/alert-rules/{rule_id}/evaluate"
)
def evaluate_alert_rule(
    project_id: str,
    rule_id: str,
    run_id: str | None = None,
    db: Session = Depends(get_db),
) -> dict:
    rule = db.scalar(
        select(AlertRule).where(
            AlertRule.id == rule_id,
            AlertRule.project_id == project_id,
        )
    )

    if rule is None:
        raise HTTPException(status_code=404, detail="Alert not found.")

    if not rule.is_active:
        return {"active": False, "matches": []}

    if run_id:
        run = get_run_or_404(db, project_id, run_id)
    else:
        run = db.scalar(
            select(ResearchRun)
            .where(
                ResearchRun.project_id == project_id,
                ResearchRun.status == "completed",
            )
            .order_by(ResearchRun.completed_at.desc())
        )

    if run is None:
        return {"active": True, "matches": []}

    statement = (
        select(RunKeyword)
        .options(
            joinedload(RunKeyword.scope),
            joinedload(RunKeyword.metric_snapshot),
        )
        .where(
            RunKeyword.research_run_id == run.id,
            RunKeyword.opportunity_score >= rule.minimum_opportunity,
        )
    )

    if rule.intent:
        statement = statement.where(RunKeyword.intent == rule.intent)

    matches = db.scalars(statement).all()

    return {
        "active": True,
        "run_id": run.id,
        "matches": [
            keyword_response(match).model_dump()
            for match in matches
        ],
    }
