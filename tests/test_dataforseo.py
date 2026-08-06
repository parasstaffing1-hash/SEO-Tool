import httpx
import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.services.dataforseo import (
    DataForSeoClient,
    DataForSeoConfig,
    DataForSeoError,
    DataForSeoKeywordProvider,
    DataForSeoSerpProvider,
)


class FakeClient:
    def __init__(self, task: dict):
        self.task = task
        self.path = None
        self.payload = None

    def post(self, path: str, payload: list[dict]) -> dict:
        self.path = path
        self.payload = payload
        return self.task


def test_dataforseo_keyword_provider_maps_live_metrics_and_language():
    client = FakeClient(
        {
            "result": [
                {
                    "items": [
                        {
                            "keyword": "seo strategy",
                            "keyword_info": {
                                "search_volume": 12100,
                                "cpc": 8.4,
                                "competition": 0.72,
                                "monthly_searches": [
                                    {"year": 2026, "month": 7, "search_volume": 11800}
                                ],
                            },
                            "keyword_properties": {"keyword_difficulty": 63},
                        }
                    ]
                }
            ]
        }
    )

    results = DataForSeoKeywordProvider(client).discover(
        ["seo"], "IN", 25, False, language_code="en"
    )

    assert client.path == "/v3/dataforseo_labs/google/keyword_ideas/live"
    assert client.payload[0]["location_name"] == "India"
    assert client.payload[0]["language_code"] == "en"
    assert results[0].keyword == "seo strategy"
    assert results[0].search_volume == 12100
    assert results[0].cpc == 8.4
    assert results[0].competition == 0.72
    assert results[0].difficulty == 63
    assert results[0].monthly_volumes == [{"month": "2026-07", "volume": 11800}]
    assert results[0].is_demo_data is False


def test_dataforseo_serp_provider_normalizes_feature_types():
    client = FakeClient(
        {
            "result": [
                {
                    "items": [
                        {
                            "type": "organic",
                            "rank_absolute": 4,
                            "title": "Result",
                            "url": "https://example.com/page",
                            "domain": "example.com",
                            "description": "A result",
                        },
                        {
                            "type": "knowledge_graph",
                            "title": "Knowledge",
                            "items": [{"title": "nested"} for _ in range(30)],
                        },
                        {"type": "local_pack", "title": "Nearby businesses"},
                    ]
                }
            ]
        }
    )

    results = DataForSeoSerpProvider(client).collect(
        "coffee shop near me", "US", "en", "desktop", 100
    )

    assert client.path == "/v3/serp/google/organic/live/advanced"
    assert client.payload[0]["depth"] == 100
    assert results[0]["result_type"] == "organic"
    assert results[0]["position"] == 4
    assert results[1]["result_type"] == "knowledge_panel"
    assert len(results[1]["metadata"]["items"]) == 20
    assert results[2]["result_type"] == "local_pack"


def test_dataforseo_client_uses_basic_auth_and_rejects_upstream_errors(monkeypatch):
    captured = {}

    def fake_post(url, **kwargs):
        captured.update(url=url, **kwargs)
        return httpx.Response(
            200,
            json={"status_code": 20000, "tasks": [{"status_code": 20000, "result": []}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    client = DataForSeoClient(DataForSeoConfig("login", "password", "https://api.example", 5))
    assert client.post("/v3/test", [{"keyword": "seo"}])["status_code"] == 20000
    assert captured["url"] == "https://api.example/v3/test"
    assert captured["auth"] == ("login", "password")

    def fake_bad_post(url, **kwargs):
        return httpx.Response(
            200,
            json={"status_code": 20000, "tasks": [{"status_code": 40100}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_bad_post)
    with pytest.raises(DataForSeoError, match="task failed"):
        DataForSeoClient(DataForSeoConfig("login", "password", "https://api.example", 5)).post(
            "/v3/test", []
        )


def test_dataforseo_requires_credentials():
    with pytest.raises(ValidationError, match="DATAFORSEO_LOGIN"):
        Settings(keyword_provider="dataforseo")

    settings = Settings(
        keyword_provider="dataforseo",
        serp_provider="dataforseo",
        demo_mode=False,
        dataforseo_login=SecretStr("login"),
        dataforseo_password=SecretStr("password"),
    )
    assert settings.dataforseo_login.get_secret_value() == "login"
