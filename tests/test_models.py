from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import app.db.models
from app.db.base import Base
from app.db.models import (
    KeywordMetricSnapshot,
    KeywordScope,
    Project,
    ResearchRun,
    RunKeyword,
    TopicCluster,
)


def test_project_model_can_be_created():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    with Session(engine) as db:
        project = Project(
            name="Test Project",
            target_domain="example.com",
        )
        db.add(project)
        db.commit()

        assert project.id
        assert project.target_domain == "example.com"


def test_project_delete_with_topic_parent_does_not_cycle():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    with Session(engine) as db:
        project = Project(name="Delete Project", target_domain="delete.example")
        run = ResearchRun(project=project, provider="demo", seed_keywords=["seo"])
        scope = KeywordScope(
            keyword="seo",
            normalized_keyword="seo",
            country_code="US",
            language_code="en",
            device="desktop",
            search_engine="google",
        )
        metric = KeywordMetricSnapshot(
            research_run=run,
            scope=scope,
            provider="demo",
            search_volume=100,
            monthly_volumes=[],
            is_demo_data=True,
        )
        keyword = RunKeyword(
            research_run=run,
            scope=scope,
            metric_snapshot=metric,
            intent="informational",
            score_components={},
        )
        db.add_all([project, run, scope, metric, keyword])
        db.flush()
        cluster = TopicCluster(
            research_run=run,
            label="seo",
            parent_keyword=keyword,
            primary_intent="informational",
            keyword_count=1,
        )
        keyword.cluster = cluster
        db.add(cluster)
        db.commit()

        db.delete(project)
        db.commit()

        assert db.get(Project, project.id) is None
