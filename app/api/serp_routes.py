from __future__ import annotations

import csv
import io
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.logging import get_logger
from app.schemas_serp import (
    SerpBatchItem,
    SerpBatchRequest,
    SerpBatchResponse,
    SerpCollectRequest,
    SerpHistoryResponse,
    SerpReportResponse,
    SerpResultResponse,
    SerpSnapshotResponse,
)
from app.services.serp_parser import SUPPORTED_RESULT_TYPES
from app.services.serp_service import (
    build_report,
    collect_serp_snapshot,
    get_history,
    get_snapshot,
)


router = APIRouter(prefix="/api/v1")
logger = get_logger(__name__)


def snapshot_response(snapshot, result_type: str | None = None) -> SerpSnapshotResponse:
    results = snapshot.results
    if result_type:
        results = [result for result in results if result.result_type == result_type]
    return SerpSnapshotResponse(
        id=snapshot.id,
        project_id=snapshot.project_id,
        keyword=snapshot.keyword,
        country_code=snapshot.country_code,
        language_code=snapshot.language_code,
        device=snapshot.device,
        provider=snapshot.provider,
        captured_at=snapshot.captured_at,
        is_demo_data=snapshot.is_demo_data,
        results=[
            SerpResultResponse(
                id=result.id,
                position=result.position,
                result_type=result.result_type,
                title=result.title,
                url=result.url,
                domain=result.domain,
                snippet=result.snippet,
                metadata=result.metadata_json,
            )
            for result in results
        ],
    )


@router.post(
    "/projects/{project_id}/serp-snapshots",
    response_model=SerpSnapshotResponse,
)
def create_serp_snapshot(
    project_id: str,
    payload: SerpCollectRequest,
    db: Session = Depends(get_db),
) -> SerpSnapshotResponse:
    try:
        snapshot = collect_serp_snapshot(
            db,
            project_id,
            payload,
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except Exception as error:
        logger.exception("serp_collection_failed", exc_info=True)
        raise HTTPException(
            status_code=502,
            detail="SERP provider unavailable. Please retry later.",
        ) from error

    return snapshot_response(snapshot)


@router.post(
    "/projects/{project_id}/serp-batch",
    response_model=SerpBatchResponse,
)
def create_serp_batch(
    project_id: str,
    payload: SerpBatchRequest,
    db: Session = Depends(get_db),
) -> SerpBatchResponse:
    items: list[SerpBatchItem] = []
    is_demo_data = True
    for keyword in payload.keywords:
        try:
            snapshot = collect_serp_snapshot(
                db,
                project_id,
                SerpCollectRequest(
                    keyword=keyword,
                    country_code=payload.country_code,
                    language_code=payload.language_code,
                    device=payload.device,
                    max_results=payload.max_results,
                ),
            )
        except ValueError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except Exception as error:
            logger.exception("serp_batch_item_failed", exc_info=True)
            raise HTTPException(
                status_code=502,
                detail="SERP provider unavailable. Please retry later.",
            ) from error

        report = build_report(snapshot)
        is_demo_data = is_demo_data and snapshot.is_demo_data
        items.append(
            SerpBatchItem(
                keyword=keyword,
                snapshot_id=snapshot.id,
                result_count=report["result_count"],
                feature_counts=report["feature_counts"],
            )
        )

    return SerpBatchResponse(
        total=len(items),
        completed=len(items),
        items=items,
        is_demo_data=is_demo_data,
    )


@router.get(
    "/projects/{project_id}/serp-snapshots/{snapshot_id}",
    response_model=SerpSnapshotResponse,
)
def read_serp_snapshot(
    project_id: str,
    snapshot_id: str,
    result_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> SerpSnapshotResponse:
    if result_type and result_type not in SUPPORTED_RESULT_TYPES:
        raise HTTPException(status_code=422, detail="Unsupported SERP result type.")
    snapshot = get_snapshot(db, project_id, snapshot_id)

    if snapshot is None:
        raise HTTPException(status_code=404, detail="SERP snapshot not found.")

    return snapshot_response(snapshot, result_type=result_type)


@router.get(
    "/projects/{project_id}/serp-snapshots/{snapshot_id}/export.csv",
)
def export_serp_snapshot(
    project_id: str,
    snapshot_id: str,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    snapshot = get_snapshot(db, project_id, snapshot_id)
    if snapshot is None:
        raise HTTPException(status_code=404, detail="SERP snapshot not found.")

    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=[
            "position",
            "result_type",
            "title",
            "url",
            "domain",
            "snippet",
            "metadata",
        ],
    )
    writer.writeheader()
    for result in snapshot.results:
        writer.writerow(
            {
                "position": result.position,
                "result_type": result.result_type,
                "title": result.title,
                "url": result.url,
                "domain": result.domain,
                "snippet": result.snippet,
                "metadata": json.dumps(result.metadata_json, ensure_ascii=False),
            }
        )

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                f'attachment; filename="serp-{snapshot.id}.csv"'
            )
        },
    )


@router.get(
    "/projects/{project_id}/serp-history",
    response_model=SerpHistoryResponse,
)
def read_serp_history(
    project_id: str,
    keyword: str,
    limit: int = 20,
    db: Session = Depends(get_db),
) -> SerpHistoryResponse:
    snapshots = get_history(
        db,
        project_id,
        keyword,
        min(max(limit, 1), 100),
    )

    return SerpHistoryResponse(
        keyword=keyword,
        snapshots=[
            snapshot_response(snapshot)
            for snapshot in snapshots
        ],
    )


@router.get(
    "/projects/{project_id}/serp-report",
    response_model=SerpReportResponse,
)
def read_serp_report(
    project_id: str,
    keyword: str,
    db: Session = Depends(get_db),
) -> SerpReportResponse:
    snapshots = get_history(db, project_id, keyword, 1)

    if not snapshots:
        raise HTTPException(
            status_code=404,
            detail="No SERP snapshot exists for this keyword.",
        )

    return SerpReportResponse(**build_report(snapshots[0]))
