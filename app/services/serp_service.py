from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import Project, SerpResult, SerpSnapshot
from app.schemas_serp import SerpCollectRequest
from app.services.serp_parser import parse_serp_results
from app.services.serp_provider import get_serp_provider
from app.services.text import normalize_keyword


def collect_serp_snapshot(
    db: Session,
    project_id: str,
    request: SerpCollectRequest,
) -> SerpSnapshot:
    project = db.get(Project, project_id)

    if project is None:
        raise ValueError("Project was not found.")

    provider = get_serp_provider()
    raw_results = provider.collect(
        keyword=request.keyword,
        country_code=request.country_code.upper(),
        language_code=request.language_code,
        device=request.device,
        max_results=request.max_results,
    )

    parsed_results = parse_serp_results(raw_results)

    snapshot = SerpSnapshot(
        project_id=project_id,
        keyword=request.keyword.strip(),
        normalized_keyword=normalize_keyword(request.keyword),
        country_code=request.country_code.upper(),
        language_code=request.language_code,
        device=request.device,
        provider=provider.name,
        is_demo_data=provider.is_demo,
        raw_payload={"result_count": len(raw_results)},
    )

    db.add(snapshot)
    db.flush()

    for result in parsed_results:
        db.add(
            SerpResult(
                snapshot_id=snapshot.id,
                position=result.position,
                result_type=result.result_type,
                title=result.title,
                url=result.url,
                domain=result.domain,
                snippet=result.snippet,
                metadata_json=result.metadata,
            )
        )

    db.commit()
    db.refresh(snapshot)
    return snapshot


def get_snapshot(
    db: Session,
    project_id: str,
    snapshot_id: str,
) -> SerpSnapshot | None:
    return db.scalar(
        select(SerpSnapshot)
        .options(joinedload(SerpSnapshot.results))
        .where(
            SerpSnapshot.id == snapshot_id,
            SerpSnapshot.project_id == project_id,
        )
    )


def get_history(
    db: Session,
    project_id: str,
    keyword: str,
    limit: int = 20,
) -> list[SerpSnapshot]:
    return list(
        db.scalars(
            select(SerpSnapshot)
            .options(joinedload(SerpSnapshot.results))
            .where(
                SerpSnapshot.project_id == project_id,
                SerpSnapshot.normalized_keyword == normalize_keyword(keyword),
            )
            .order_by(SerpSnapshot.captured_at.desc())
            .limit(limit)
        ).unique().all()
    )


def build_report(snapshot: SerpSnapshot) -> dict:
    feature_counts = Counter(
        result.result_type for result in snapshot.results
    )

    domains = sorted(
        {
            result.domain
            for result in snapshot.results
            if result.domain
        }
    )

    return {
        "keyword": snapshot.keyword,
        "snapshot_id": snapshot.id,
        "result_count": len(snapshot.results),
        "feature_counts": dict(feature_counts),
        "domains": domains,
        "has_ai_overview": feature_counts["ai_overview"] > 0,
        "has_featured_snippet": feature_counts["featured_snippet"] > 0,
        "has_people_also_ask": feature_counts["people_also_ask"] > 0,
        "has_local_pack": feature_counts["local_pack"] > 0,
        "has_shopping": feature_counts["shopping"] > 0,
        "has_videos": feature_counts["videos"] > 0,
        "has_images": feature_counts["images"] > 0,
        "has_news": feature_counts["news"] > 0,
        "has_knowledge_panel": feature_counts["knowledge_panel"] > 0,
        "has_ads": feature_counts["ads"] > 0,
        "has_related_searches": feature_counts["related_searches"] > 0,
        "has_weather": feature_counts["weather"] > 0,
        "has_top_stories": feature_counts["top_stories"] > 0,
        "has_sitelinks": feature_counts["sitelinks"] > 0,
        "has_social_profiles": feature_counts["social_profiles"] > 0,
    }
