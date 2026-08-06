from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.rate_limit import InMemoryRateLimiter
from app.main import app


def test_health_probes_and_request_id_headers():
    with TestClient(app) as client:
        liveness = client.get("/healthz")
        readiness = client.get("/readyz")

    assert liveness.status_code == 200
    assert readiness.status_code == 200
    assert liveness.headers["x-request-id"]
    assert liveness.headers["x-content-type-options"] == "nosniff"
    assert readiness.json()["status"] == "ready"


def test_validation_error_has_stable_safe_shape():
    with TestClient(app) as client:
        response = client.post("/api/v1/projects", json={"name": "x"})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["request_id"]
    assert "Traceback" not in response.text


def test_request_size_limit_is_enforced_before_parsing():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/projects",
            content="{}",
            headers={"content-length": "999999999"},
        )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "request_too_large"


def test_rate_limiter_tracks_window_and_retry():
    limiter = InMemoryRateLimiter(limit=1, window_seconds=60)
    allowed, remaining, _ = limiter.check("client")
    assert allowed is True
    assert remaining == 0

    allowed, remaining, retry_after = limiter.check("client")
    assert allowed is False
    assert remaining == 0
    assert retry_after > 0


def test_production_settings_reject_unsafe_defaults():
    try:
        Settings(app_env="production", auto_create_db=True)
    except ValidationError as error:
        assert "AUTO_CREATE_DB" in str(error)
    else:
        raise AssertionError("Production must reject automatic schema creation")

    try:
        Settings(
            app_env="production",
            auto_create_db=False,
            demo_mode=True,
            allow_demo_data=False,
        )
    except ValidationError as error:
        assert "Demo data" in str(error)
    else:
        raise AssertionError("Production must reject demo data unless explicitly allowed")
