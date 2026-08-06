from __future__ import annotations

import hmac
import time
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes import router as phase1_router
from app.api.serp_routes import router as serp_router
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger, request_id_context
from app.core.rate_limit import InMemoryRateLimiter
from app.db.session import check_database, init_db


BASE_DIR = Path(__file__).resolve().parent
settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger(__name__)
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
rate_limiter = InMemoryRateLimiter(settings.rate_limit_per_minute)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    logger.info(
        "application_started",
        extra={
            "environment": settings.app_env,
            "keyword_provider": settings.keyword_provider,
            "serp_provider": settings.serp_provider,
            "demo_mode": settings.demo_mode,
        },
    )
    if settings.app_env == "production" and not settings.require_api_key:
        logger.warning("api_auth_not_enabled; protect the API with an identity-aware proxy")
    yield
    logger.info("application_stopped")


docs_url = "/docs" if settings.expose_docs else None
redoc_url = "/redoc" if settings.expose_docs else None

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Python SEO intelligence platform: keyword research and SERP intelligence.",
    lifespan=lifespan,
    docs_url=docs_url,
    redoc_url=redoc_url,
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.host_allowlist,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key", "Authorization", "X-Request-ID"],
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", "").strip()
    if not request_id or len(request_id) > 128:
        request_id = str(uuid4())
    token = request_id_context.set(request_id)
    request.state.request_id = request_id
    started = time.perf_counter()

    try:
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > settings.max_request_bytes:
            return JSONResponse(
                status_code=413,
                content={
                    "error": {
                        "code": "request_too_large",
                        "message": "Request body exceeds the configured limit.",
                    },
                    "request_id": request_id,
                },
                headers={"X-Request-ID": request_id},
            )

        if settings.require_api_key and request.url.path.startswith("/api/"):
            if request.url.path not in {"/api/v1/health", "/api/v1/ready"}:
                presented = request.headers.get("X-API-Key", "")
                authorization = request.headers.get("Authorization", "")
                if authorization.lower().startswith("bearer "):
                    presented = authorization[7:].strip()
                expected = settings.api_key.get_secret_value() if settings.api_key else ""
                if not expected or not hmac.compare_digest(presented, expected):
                    return JSONResponse(
                        status_code=401,
                        content={
                            "error": {
                                "code": "unauthorized",
                                "message": "A valid API key is required.",
                            },
                            "request_id": request_id,
                        },
                        headers={"X-Request-ID": request_id},
                    )

        rate_key = f"{request.client.host if request.client else 'unknown'}:{request.url.path}"
        should_limit = (
            settings.rate_limit_enabled
            and request.url.path.startswith("/api/")
            and request.url.path not in {"/api/v1/health", "/api/v1/ready"}
        )
        if should_limit:
            allowed, remaining, retry_after = rate_limiter.check(rate_key)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": {
                            "code": "rate_limited",
                            "message": "Too many requests. Try again later.",
                        },
                        "request_id": request_id,
                    },
                    headers={
                        "Retry-After": str(retry_after),
                        "X-RateLimit-Limit": str(settings.rate_limit_per_minute),
                        "X-RateLimit-Remaining": "0",
                        "X-Request-ID": request_id,
                    },
                )
        else:
            remaining = settings.rate_limit_per_minute

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-RateLimit-Limit"] = str(settings.rate_limit_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if settings.app_env == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response
    finally:
        logger.info(
            "request_complete",
            extra={
                "method": request.method,
                "path": request.url.path,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
            },
        )
        request_id_context.reset(token)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "validation_error",
                "message": "Request validation failed.",
                "details": exc.errors(),
            },
            "request_id": getattr(request.state, "request_id", "-"),
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {"code": "http_error", "message": detail},
            "request_id": getattr(request.state, "request_id", "-"),
        },
        headers=exc.headers,
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("unhandled_exception", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "internal_server_error",
                "message": "An unexpected error occurred.",
            },
            "request_id": getattr(request.state, "request_id", "-"),
        },
    )


@app.get("/healthz", include_in_schema=False)
def liveness() -> dict:
    return {"status": "ok", "service": "seo-intelligence", "version": settings.app_version}


@app.get("/readyz", include_in_schema=False)
def readiness() -> JSONResponse:
    try:
        check_database()
    except Exception:
        logger.exception("readiness_database_check_failed")
        return JSONResponse(status_code=503, content={"status": "not_ready", "database": "down"})
    return JSONResponse(
        status_code=200,
        content={
            "status": "ready",
            "database": "up",
            "keyword_provider": settings.keyword_provider,
            "serp_provider": settings.serp_provider,
            "demo_mode": settings.demo_mode,
        },
    )


app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static",
)
app.include_router(phase1_router)
app.include_router(serp_router)


@app.get("/", include_in_schema=False)
def dashboard(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")
