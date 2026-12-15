# DEPLOYMENT

## Topology

```
Browser (:8000 dev)  ──►  FastAPI API (:9000)  ──►  SQLite (dev) / PostgreSQL 16 (compose/prod)
                              │
                              ├─ agent runtime → planner → governed tool registry
                              ├─ SSE event tails (audit + run events)
                              └─ audit hash chain + signed anchors
```

The original Express server in `server/` is reference-only. Do not run it alongside the FastAPI API on port 9000.
Port 5173 is never used by this project.

## Local development

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e "backend[dev,gemini]"
npm install --prefix client

python -m uvicorn app.main:app --port 9000 --app-dir backend   # terminal 1
npm run dev --prefix client                                    # terminal 2
```

Linux/macOS: replace activation with `source .venv/bin/activate`.

On first startup the app calls `init_db()` (both model modules), seeds the legacy demo organization/users/tools,
bootstraps the LangGraph and platform workspaces, seeds the evaluator tenant, expires stale approvals, and marks
interrupted runs `FAILED` without replaying possibly executed steps. SQLite is created automatically at
`backend/data/aiguard.db`.

Open:

* Web: `http://localhost:8000`
* Swagger: `http://localhost:9000/api/docs`
* Health: `http://localhost:9000/api/v1/system/health`
* Readiness: `http://localhost:9000/api/v1/system/ready`

## Docker Compose

`docker-compose.yml` defines `db` (PostgreSQL 16), `api` and `web` (Vite dev server).

```bash
cp .env.example .env        # fill real secrets; never commit .env
docker compose up -d db api
docker compose logs -f api
```

* Host PostgreSQL port is **55432** (container 5432) to avoid common local conflicts.
* API is published on **9000**; web dev server on **8000**.
* `api` depends on a healthy `db` and has its own healthcheck against `/api/v1/system/health`.
* The Compose file passes `GEMINI_API_KEY`, `GEMINI_MODEL`, `ENCRYPTION_KEY`, `GITHUB_TOKEN`, evaluator credentials
  and `ALLOW_EVALUATOR_LOGIN` from your `.env`. It still contains demo-only values for `ALLOW_DEMO_LOGIN`,
  `COOKIE_SECURE` and database passwords — change these before any real deployment.
* The `web` service runs `npm install && npm run dev`; it is a development convenience, not a production build.

To run migrations against the Compose database:

```bash
docker compose exec api python -m alembic upgrade head
```

## Production configuration

Copy `.env.example` and set at minimum:

| Variable | Production guidance |
|---|---|
| `AIGUARD_ENV` | `production` |
| `DATABASE_URL` | `postgresql+psycopg://...` with least-privilege credentials |
| `CLIENT_ORIGIN` | Exact HTTPS origin(s), comma-separated; drives CORS and unsafe-method `Origin` checks |
| `COOKIE_SECURE` | `true` behind HTTPS |
| `SESSION_COOKIE` | Rotate from the default |
| `SESSION_HOURS` | Session lifetime; default 8 |
| `ENCRYPTION_KEY` | Required in production; generate with `python -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `ANCHOR_KEY` | Protect like a signing key; anchors detect chain rewrites only if this is secret |
| `GEMINI_API_KEY` | Required for live planning; otherwise runs are labelled `sandbox` |
| `GEMINI_MODEL` | Default `gemini-3.8-flash` |
| `GITHUB_TOKEN` | Optional; raises public API rate limit |
| `EVALUATOR_EMAIL` / `EVALUATOR_PASSWORD` | Strong credentials (≥12 chars when enabled); `ALLOW_EVALUATOR_LOGIN` defaults false in production |
| `ALLOW_DEMO_LOGIN` | `false`; the production startup guard rejects true |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI` | Google OAuth client; redirect URI must match the API callback |
| `GOOGLE_OAUTH_SCOPES` | Least-privilege Gmail scopes; default `gmail.readonly` + `gmail.compose` |
| `MCP_SERVER_COMMAND` / `MCP_ALLOWED_COMMANDS` | Trusted administrator command; exact allowlist recommended; no shell |
| `BROWSER_EXECUTABLE` | Optional explicit Chrome/Chromium path; auto-detected when empty |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` / `SMTP_FROM` | Required by production startup guard for account recovery mail |
| `RATE_LIMIT_PER_MINUTE` | In-process default 240; add an edge limiter |
| `MAX_PLAN_STEPS` / `MAX_RUN_SECONDS` / `TOOL_TIMEOUT_SECONDS` | Runtime bounds; defaults 8 / 120 / 20 |
| `RETENTION_DAYS` | Configuration only; no purge job is implemented yet |
| `ENABLE_BROWSER` | Keep `false` unless Chromium is allowed by host policy and a domain allowlist is set |

No SMTP provider is wired. Reset and verification tokens are returned in API responses only when
`AIGUARD_ENV != "production"`. Configure a mail provider before relying on self-service recovery in production.

## Migrations

Managed schema changes use Alembic from `backend/`:

```powershell
cd backend
python -m alembic current
python -m alembic upgrade head
python -m alembic downgrade -1     # only with a verified backup
```

Revisions:

1. `5c8e35bc1c26` — initial governance schema.
2. `cb399ded1da6` — policy matchers, tool JSON Schema, audit anchors.
3. `d7e9f1a2b3c4` — autonomous platform tables (tenants, runs, events, evidence, memory, connectors, evaluation).
4. `a1b2c3d4e5f6` — OAuth tokens/states, provider health tests and admin-approved MCP tools.

`AIGUARD_ENV=production` fails closed at startup if required secrets, secure cookies, HTTPS CORS origins or SMTP
are missing, or if demo login is enabled. Run the production configuration check before rollout.

The local SQLite dev database can also be created from models via `init_db()`. For production, prefer explicit
migrations and take a backup before upgrading. See [`DATABASE_SCHEMA.md`](DATABASE_SCHEMA.md).

## Frontend production build

```bash
npm install --prefix client
npm run build --prefix client
```

Serve `client/dist` with any static web server and point `VITE_API_URL` at the API origin. The build succeeds with
a chunk-size warning (bundle ~876 kB, ~220 kB gzip); code splitting is a future improvement, not a correctness
issue.

## Operational checks

| Check | Command / URL | Expected |
|---|---|---|
| API alive | `GET /api/v1/system/health` | `status: ok`, DB and policy engine healthy |
| Ready for work | `GET /api/v1/system/ready` | `200 {"ready":true}` |
| Platform health | `GET /api/v1/admin/health` (platform_admin) | Persisted counts, honest Gemini mode |
| Metrics | `GET /api/v1/system/metrics` | Values or `null`; nothing fabricated |
| Audit integrity | `POST /api/v1/audit/verify` | `ok: true`, chain and anchors checked |
| Frontend build | `npm run build --prefix client` | `dist/` produced |
| Backend tests | `.venv-agt/Scripts/python.exe -m pytest -q` from `backend` | 65 passed, 1 skipped |

## Scaling and reliability notes

* SSE streams are database tails, not in-process pub/sub, so they work across multiple workers as long as all
  workers share the database.
* The rate limiter and origin checks run per process; terminate TLS and rate-limit at the edge for real scale.
* `recover_stale_runs()` fails interrupted runs on startup rather than replaying possibly completed steps.
* Retries are bounded and only for transient markers (timeout, rate limit, 5xx, connection reset). Denials and
  validation errors are never retried.
* Idempotency keys are unique at both the run layer (`idempotency_key`) and the gateway execution boundary, so
  replay returns the original record.
* No HA/load/failover test was performed. The earlier 216 rps / p99 153 ms loopback measurement is from one Windows
  machine and is not a production benchmark.

## Security before go-live

Follow the checklist in [`SECURITY.md`](SECURITY.md). In particular: real secrets, HTTPS and `Secure` cookies,
disabled demo/evaluator login unless needed, external audit anchoring, edge rate limiting, and an independent
security review. The app does **not** ship SSO/MFA/SCIM or an external secret manager.

## Stabilization addendum (2026-12-15)

- **PostgreSQL:** the compose `db` service (PostgreSQL 16, host port 55432) and
  `postgresql+psycopg://` URLs are supported by config/alembic (`is_postgres`, psycopg v3 driver
  present in the venv). A disposable-database test was **BLOCKED BY CONFIGURATION** on this machine:
  the Docker daemon is stopped and no local PostgreSQL server exists. When Docker (or any PG16 server)
  is available: `docker compose up -d db`, set `DATABASE_URL=postgresql+psycopg://aiguard:<secret>@localhost:55432/aiguard`,
  run `python -m alembic upgrade head`, then the backend suite against it before promoting. SQLite+WAL
  remains the dev default; do not claim production concurrency from SQLite tests.
- **Stale-run recovery:** startup recovery now uses a `max(600s, 5×max_run_seconds)` no-progress
  threshold across CREATED/VALIDATING/PLANNING/RUNNING/VERIFYING (WAITING_FOR_APPROVAL exempt),
  sets `duration_ms`, and writes a `run.recovered` audit event. Steps are never replayed.
- **External anchoring (future):** local signed anchors are tamper-evident only within DB trust
  boundaries. Production setup: periodically export `GET /audit/anchors` heads to object-lock/WORM
  storage (or a transparency log) with an independent key, and verify `(sequence_number, event_hash,
  signature)` against the exported copies. No external anchor is configured today.
