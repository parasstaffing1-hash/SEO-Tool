# SEO Intelligence

Phase 1 and Phase 2 of a Python SEO intelligence platform with production
configuration, request tracing, health probes, rate limiting, and migrations.

## Included

- Keyword discovery
- Search volume, CPC, competition, difficulty
- Search intent
- Trends and seasonality
- Opportunity scoring
- Keyword clustering and parent topics
- SERP collection
- SERP feature parsing
- AI Overview detection
- Featured snippets
- People Also Ask
- Local Pack
- Shopping
- Videos
- Images
- News
- Knowledge Panels
- SERP history
- SERP reports
- SERP result-type filtering
- SERP CSV exports
- Batch SERP lookup
- Rich demo metadata for local, shopping, news, video, brand, and weather features

The default provider is deterministic demo data. This repository includes an
authorized DataForSEO adapter for live keyword metrics and Google SERP data.
Other providers can be added behind the same provider interfaces.

## Run locally

~~~powershell
cd seo-intelligence
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
~~~

Open http://localhost:8000 or http://localhost:8000/docs.

## Production deployment

Use a managed PostgreSQL database and a credentialed keyword/SERP provider. Do
not run with demo data in production.

1. Set `APP_ENV=production`, `AUTO_CREATE_DB=false`, `DEMO_MODE=false`, and
   `ALLOW_DEMO_DATA=false`.
2. Set `DATABASE_URL`, `KEYWORD_PROVIDER=dataforseo`, and
   `SERP_PROVIDER=dataforseo`. Add `DATAFORSEO_LOGIN` and
   `DATAFORSEO_PASSWORD` as deployment secrets. Do not commit `.env` or paste
   credentials into source control or chat. `DATAFORSEO_BASE_URL` defaults to
   `https://api.dataforseo.com` and `DATAFORSEO_TIMEOUT_SECONDS` defaults to 30.
3. Set `TRUSTED_HOSTS` and `ALLOWED_ORIGINS` to the real domains. Set
   `EXPOSE_DOCS=false` unless the docs are protected by your gateway.
4. Run the versioned schema migration before starting workers:

~~~powershell
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers
~~~

For public deployments, set `REQUIRE_API_KEY=true` with a long random
`API_KEY`, or put the service behind an identity-aware gateway. The built-in
rate limiter is process-local; use a shared gateway/Redis limiter when running
multiple replicas.

Health probes:

- `/healthz` is a process liveness check.
- `/readyz` checks database connectivity and reports provider configuration.

### Enable live mode locally

Copy the example file, then edit `.env` with your provider credentials:

~~~powershell
Copy-Item .env.example .env
# Set KEYWORD_PROVIDER=dataforseo, SERP_PROVIDER=dataforseo,
# DEMO_MODE=false, ALLOW_DEMO_DATA=false, DATAFORSEO_LOGIN, and
# DATAFORSEO_PASSWORD in .env.
uvicorn app.main:app --reload
~~~

The application refuses to start in live mode when either DataForSEO secret is
missing; it will not silently fall back to fixture data.

All responses include an `X-Request-ID` for support and log correlation.

Run the automated checks with `pip install -r requirements-dev.txt` followed by
`python -m pytest -q`.

## API examples

Create a project:

~~~http
POST /api/v1/projects
Content-Type: application/json

{
  "name": "Acme SEO",
  "target_domain": "acme.example",
  "country_code": "US",
  "language_code": "en"
}
~~~

Run SERP collection:

~~~http
POST /api/v1/projects/PROJECT_ID/serp-snapshots
Content-Type: application/json

{
  "keyword": "seo software",
  "country_code": "US",
  "language_code": "en",
  "device": "desktop",
  "max_results": 20
}
~~~
