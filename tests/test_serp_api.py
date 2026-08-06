from fastapi.testclient import TestClient

from app.db.models import Project
from app.db.session import SessionLocal
from app.main import app


def test_serp_batch_filter_and_export():
    project_id = None
    with TestClient(app) as client:
        try:
            project = client.post(
                "/api/v1/projects",
                json={
                    "name": "SERP API Test",
                    "target_domain": "serp-api-test.example.com",
                },
            )
            assert project.status_code == 201
            project_id = project.json()["id"]

            batch = client.post(
                f"/api/v1/projects/{project_id}/serp-batch",
                json={
                    "keywords": ["openai", "weather london"],
                    "max_results": 100,
                },
            )
            assert batch.status_code == 200
            assert batch.json()["completed"] == 2

            snapshot_id = batch.json()["items"][0]["snapshot_id"]
            snapshot = client.get(
                f"/api/v1/projects/{project_id}/serp-snapshots/{snapshot_id}"
            )
            assert snapshot.status_code == 200
            assert len(snapshot.json()["results"]) == 100

            organic = client.get(
                f"/api/v1/projects/{project_id}/serp-snapshots/{snapshot_id}",
                params={"result_type": "organic"},
            )
            assert organic.status_code == 200
            assert organic.json()["results"]
            assert all(result["result_type"] == "organic" for result in organic.json()["results"])

            export = client.get(
                f"/api/v1/projects/{project_id}/serp-snapshots/{snapshot_id}/export.csv"
            )
            assert export.status_code == 200
            assert export.text.startswith("position,result_type,title,url,domain,snippet,metadata")
        finally:
            if project_id:
                db = SessionLocal()
                project = db.get(Project, project_id)
                if project:
                    db.delete(project)
                db.commit()
                db.close()
