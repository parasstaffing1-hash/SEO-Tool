from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration.

    Safe defaults are intentionally development-friendly. Production deployments
    must explicitly disable automatic schema creation and demo data.
    """

    app_name: str = "SEO Intelligence"
    app_version: str = "0.3.0"
    app_env: Literal["development", "test", "staging", "production"] = "development"
    log_level: str = "INFO"
    database_url: str = "sqlite:///./seo_intelligence.db"
    auto_create_db: bool = True
    keyword_provider: str = "demo"
    serp_provider: str = "demo"
    demo_mode: bool = True
    allow_demo_data: bool = False
    dataforseo_login: SecretStr | None = None
    dataforseo_password: SecretStr | None = None
    dataforseo_base_url: str = "https://api.dataforseo.com"
    dataforseo_timeout_seconds: float = Field(default=30.0, ge=3, le=120)

    # Comma-separated values keep deployment configuration simple on Docker/Kubernetes.
    allowed_origins: str = "http://localhost:8000,http://127.0.0.1:8000"
    trusted_hosts: str = "localhost,127.0.0.1,testserver"
    expose_docs: bool = True
    api_key: SecretStr | None = None
    require_api_key: bool = False
    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = Field(default=120, ge=1, le=100_000)
    max_request_bytes: int = Field(default=1_048_576, ge=16_384, le=50_000_000)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def host_allowlist(self) -> list[str]:
        return [host.strip() for host in self.trusted_hosts.split(",") if host.strip()]

    @model_validator(mode="after")
    def validate_production_safety(self) -> "Settings":
        if self.app_env == "production" and self.auto_create_db:
            raise ValueError("AUTO_CREATE_DB must be false in production; run migrations first.")
        if self.app_env == "production" and self.demo_mode and not self.allow_demo_data:
            raise ValueError("Demo data is disabled in production. Configure live providers.")
        if not self.demo_mode and (
            self.keyword_provider == "demo" or self.serp_provider == "demo"
        ):
            raise ValueError("DEMO_MODE=false requires live keyword and SERP providers.")
        if self.keyword_provider == "dataforseo" or self.serp_provider == "dataforseo":
            if not self.dataforseo_login or not self.dataforseo_password:
                raise ValueError(
                    "DATAFORSEO_LOGIN and DATAFORSEO_PASSWORD are required for DataForSEO."
                )
        if self.require_api_key and not self.api_key:
            raise ValueError("API_KEY is required when REQUIRE_API_KEY=true.")
        if self.app_env == "production" and not self.require_api_key:
            # Keep the deployment possible behind an identity-aware proxy, but make the
            # missing in-app auth explicit in startup logs (see app.main).
            pass
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
