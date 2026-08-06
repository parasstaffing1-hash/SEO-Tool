from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    KeywordMetricSnapshot,
    KeywordScope,
    Project,
    ResearchRun,
    RunKeyword,
    TopicCluster,
)
from app.schemas import ResearchRunCreate
from app.services.clustering import ClusterCandidate, cluster_keywords
from app.services.intent import classify_intent
from app.services.providers import get_keyword_provider
from app.services.scoring import ScoreInput, score_keywords
from app.services.text import normalize_keyword


class KeywordResearchService:
    def __init__(self, db: Session):
        self.db = db

    def execute(
        self,
        project_id: str,
        request: ResearchRunCreate,
    ) -> ResearchRun:
        project = self.db.get(Project, project_id)

        if project is None:
            raise ValueError("Project was not found.")

        provider = get_keyword_provider()

        run = ResearchRun(
            project_id=project_id,
            status="running",
            provider=provider.name,
            seed_keywords=request.seeds,
            configuration={
                "limit": request.limit,
                "device": request.device,
                "include_questions": request.include_questions,
            },
            started_at=datetime.now(UTC),
        )

        self.db.add(run)
        self.db.flush()

        try:
            discovered = provider.discover(
                seeds=request.seeds,
                country_code=project.country_code,
                limit=request.limit,
                include_questions=request.include_questions,
                language_code=project.language_code,
            )

            unique_items = {
                normalize_keyword(item.keyword): item
                for item in discovered
            }

            analyses: list[RunKeyword] = []

            for item in unique_items.values():
                scope = self._get_or_create_scope(
                    keyword=item.keyword,
                    project=project,
                    device=request.device,
                )

                metric = KeywordMetricSnapshot(
                    research_run_id=run.id,
                    scope_id=scope.id,
                    provider=provider.name,
                    search_volume=item.search_volume,
                    cpc=item.cpc,
                    competition=item.competition,
                    provider_difficulty=item.difficulty,
                    monthly_volumes=item.monthly_volumes,
                    is_demo_data=item.is_demo_data,
                )

                intent = classify_intent(item.keyword)

                analysis = RunKeyword(
                    research_run_id=run.id,
                    scope_id=scope.id,
                    metric_snapshot=metric,
                    source=item.source,
                    provider_rank=item.provider_rank,
                    intent=intent.label,
                    intent_confidence=intent.confidence,
                )

                self.db.add(analysis)
                analyses.append(analysis)

            self.db.flush()

            scores = score_keywords(
                [
                    ScoreInput(
                        id=analysis.id,
                        volume=analysis.metric_snapshot.search_volume or 0,
                        cpc=analysis.metric_snapshot.cpc or 0,
                        difficulty=analysis.metric_snapshot.provider_difficulty or 50,
                        intent=analysis.intent,
                        monthly_volumes=analysis.metric_snapshot.monthly_volumes,
                    )
                    for analysis in analyses
                ]
            )

            for analysis in analyses:
                result = scores[analysis.id]
                analysis.difficulty = result.difficulty
                analysis.opportunity_score = result.opportunity_score
                analysis.score_confidence = result.confidence
                analysis.trend = result.trend
                analysis.seasonality = result.seasonality
                analysis.score_components = result.components

            self.db.flush()
            self._create_clusters(run.id, analyses)

            run.status = "completed"
            run.completed_at = datetime.now(UTC)
            self.db.commit()
            self.db.refresh(run)
            return run

        except Exception as error:
            self.db.rollback()
            run.status = "failed"
            run.error_message = str(error)
            run.completed_at = datetime.now(UTC)
            self.db.add(run)
            self.db.commit()
            raise

    def _get_or_create_scope(
        self,
        keyword: str,
        project: Project,
        device: str,
    ) -> KeywordScope:
        normalized = normalize_keyword(keyword)

        scope = self.db.scalar(
            select(KeywordScope).where(
                KeywordScope.normalized_keyword == normalized,
                KeywordScope.country_code == project.country_code,
                KeywordScope.language_code == project.language_code,
                KeywordScope.device == device,
                KeywordScope.search_engine == "google",
            )
        )

        if scope is not None:
            return scope

        scope = KeywordScope(
            keyword=keyword,
            normalized_keyword=normalized,
            country_code=project.country_code,
            language_code=project.language_code,
            device=device,
            search_engine="google",
        )

        self.db.add(scope)
        self.db.flush()
        return scope

    def _create_clusters(
        self,
        run_id: str,
        analyses: list[RunKeyword],
    ) -> None:
        candidates = [
            ClusterCandidate(
                id=analysis.id,
                keyword=analysis.scope.keyword,
                volume=analysis.metric_snapshot.search_volume or 0,
                opportunity=analysis.opportunity_score or 0,
                intent=analysis.intent,
            )
            for analysis in analyses
        ]

        analysis_by_id = {
            analysis.id: analysis
            for analysis in analyses
        }

        for plan in cluster_keywords(candidates):
            cluster = TopicCluster(
                research_run_id=run_id,
                label=plan.label,
                parent_run_keyword_id=plan.parent_id,
                primary_intent=plan.primary_intent,
                keyword_count=len(plan.member_ids),
            )

            self.db.add(cluster)
            self.db.flush()

            for member_id in plan.member_ids:
                member = analysis_by_id[member_id]
                member.cluster = cluster
                member.parent_topic = plan.label
