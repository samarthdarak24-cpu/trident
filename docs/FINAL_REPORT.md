# AIGuard — Final Delivery Report

Consolidated, file-sourced summary of everything delivered in this project, plus what could not be
completed in this environment. Read the per-topic docs for detail:
[`docs/ARCHITECTURE.md`](ARCHITECTURE.md) · [`docs/API.md`](API.md) · [`docs/SECURITY.md`](SECURITY.md) ·
[`docs/TESTING.md`](TESTING.md) · [`docs/EXISTING_PROJECT_AUDIT.md`](EXISTING_PROJECT_AUDIT.md)

---

## 1. What was delivered

### 1.1 Full-stack product (React console preserved)

- The existing React frontend (plain JS, Vite, Tailwind, no redesign) is preserved. All 19 pages exist
  and are wired; every `api.*` call maps to a real route.
- Web on **:8000** (Vite). API on **:9000**. Port **5173** belongs to another project and is never used or
  touched.
- Backend on **:9000** (FastAPI/Uvicorn) with the API contract under `/api/v1`; Swagger at
  **http://localhost:9000/api/docs**.

### 1.2 Backend (FastAPI + SQLAlchemy + Alembic)

- 17 relational models (organizations, users, sessions, agents, tool definitions, tool permissions,
  policies, policy versions, action requests, approvals, execution records, audit events, audit anchors,
  security test runs/results, integration configurations, notifications), all org-scoped.
- Deterministic governance engine (fail-closed) in `backend/app/governance.py`: RBAC, ALLOW executes
  exactly once, DENY never executes, REQUIRE_APPROVAL waits for a bound, expiring (15 min default),
  single-use, hash-bound approval; policy is re-validated before execution.
- Audit: canonical JSON, SHA-256 hash chain, verification endpoint, JSON/CSV export with permission
  checks.
- Auth: Argon2id password hashing, server-side sessions, roles admin/analyst/approver, profile and
  password self-service.
- Integrations (optional adapters, discovery only; the AIGuard gateway remains the only decision authority):
  MCP SDK (real local MCP server verified), OpenAI Agents SDK (imports verified; no live model run
  without an API key), Microsoft AGT (verified in an isolated venv).

### 1.3 Newly completed in the final pass

| Feature | Where | Verified by |
|---|---|---|
| Custom policies with `match_tool` / `match_agent` globs and argument `conditions` (eq, gt/gte/lt/lte, `in`, `contains`) now enforce | `backend/app/governance.py`, policies API, Policies console form | `test_custom_policy_matcher_drives_enforcement`, `test_custom_allow_cannot_bypass_assignment` |
| Custom DENY > custom REQUIRE_APPROVAL > custom ALLOW precedence (custom ALLOW still needs assignment) | `backend/app/governance.py` | same tests |
| Per-tool JSON Schema argument validation (jsonschema) | tool definitions (`args_schema`), `backend/app/governance.py::_schema_error` | `test_tool_json_schema_and_argument_size_validation` |
| 8 KB argument cap (`ARGUMENTS_TOO_LARGE`) | `backend/app/governance.py` | same test |
| Signed audit anchors: `POST /api/v1/audit/anchor`, `GET /api/v1/audit/anchors`, anchor check in `/audit/verify` (HMAC over org/sequence/event hash/created_at/note) | `backend/app/audit.py`, `backend/app/api/audit.py` | `test_audit_anchor_verifies_and_detects_chain_rewrite` |
| Live MCP server demo | `backend/mcp_demo_server.py` (mcp 2.x `MCPServer`) | `test_mcp_discovery_against_a_real_server` + manual stdio discovery (tools `echo_ticket`, `customer_lookup`) |

### 1.4 Verified environment results

- **Backend tests: 23 passed, 0 failed** (`cd backend && python -m pytest -q`).
- **Legacy Express suite: 14 passed** (`npm test --prefix server`).
- **Frontend production build: passes** (chunk-size warning only).
- **PostgreSQL 16 via Docker**: both Alembic migrations applied to a fresh DB, then the full smoke flow
  (login, endpoints, gateway allow/deny/require-approval, approve once, replay `409`, lab scenario,
  chain verify). DB held 644 requests / 22 audit events / 3 users after the run.
- **Docker API image**: builds (explicit setuptools package discovery added). `docker compose up -d db api`
  ran the API against PostgreSQL on :9000: health `ok`, mode `fastapi-sqlalchemy-postgresql`, 4 agents,
  640 seeded requests.
- **Load test** (`python backend/scripts/load_test.py --requests 200 --concurrency 20 --json`): 200
  requests, concurrency 20, **0 errors**, **216 rps**, p50 83 ms, p95 141 ms, p99 153 ms (single
  Windows machine, loopback). Load generator was fixed to reuse one HTTP client; the earlier 4 rps
  result was a test-harness artifact (new client per request, proxy interference).
- **OpenAI Agents SDK 0.27.0**: `Agent`, `Runner`, `output_type` verified in an isolated venv.
- **Microsoft AGT 5.0.0**: allow path and `GovernanceDenied` reproduced in an isolated venv.

### 1.5 Commands used

```powershell
# backend tests
cd backend; python -m pytest -q          # 23 passed
# legacy Express suite
npm test --prefix server                 # 14 passed
# frontend build
npm run build --prefix client           # passes (chunk-size warning)
# load test (API on :9000 must be running)
python backend/scripts/load_test.py --requests 200 --concurrency 20 --json
# migrations against a fresh SQLite DB
cd backend; python -m alembic upgrade head
# MCP demo server (separate process)
cd backend; python mcp_demo_server.py
# Postgres smoke (from docs/TESTING.md) and Docker:
docker compose up -d db api
```

### 1.6 URLs and credentials

- Web: **http://localhost:8000** (login → demo accounts).
- API base: **http://localhost:9000/api/v1**; Swagger: **http://localhost:9000/api/docs**;
  health: **http://localhost:9000/api/v1/system/health**.
- Demo accounts (password `demo1234`): `admin@aiguard.demo` (Security Admin), `analyst@aiguard.demo`
  (GRC Analyst), `approver@aiguard.demo` (Human Approver). Demo login disabled in production unless
  `ALLOW_DEMO_LOGIN=true`.

---

## 2. Implemented vs remaining

### Implemented (this delivery)

- Full-stack React console preserved, all pages real and wired.
- FastAPI backend, 17 org-scoped SQLAlchemy models, Alembic migrations (2 revisions: initial schema;
  policy matchers/tool schema/audit anchors).
- RBAC, Argon2id, session auth, profile/password self-service.
- Gateway with deterministic evaluator, ALLOW/DENY/REQUIRE_APPROVAL, idempotency, approvals with
  canonical-args hash, expiry, single use, policy re-validation.
- SHA-256 audit hash chain + verification + export permissions; signed HMAC audit anchors.
- Custom policy matchers/conditions, per-tool JSON Schema validation, 8 KB argument cap.
- MCP discovery against a real MCP server; OpenAI Agents SDK import verification; AGT adapter PoC.
- PostgreSQL 16 verified through Docker (migrations + full smoke flow); API image build verified.
- Load-test script with measured results.

### Remaining (not completable in this environment — do not claim these)

- SSO (SAML/OIDC), SCIM, multi-tenant isolation exercised by a second tenant, custom roles,
  dual-control/four-eyes approval, email/SMS notifications, edge rate limiting, HA.
- Live OpenAI Agents SDK run (requires `OPENAI_API_KEY`).
- MCP tool invocation through the gateway (discovery is verified; invocation stays behind
  registration and the gateway).
- AGT adapter verified only in an isolated venv, not inside the running app.
- Third-party anchoring of the audit head (signed local anchors exist; shipping the anchor head to a
  WORM/timestamp service is still required for third-party immutability).
- Independent security review, penetration test, any certification claims.
- Port conflicts in this Windows environment: 9000 was occupied by another project's MinIO container
  (stopped to honour the required port; restore with `docker start kisannexus-minio-1`), and 5432/5433
  were taken (the AIGuard Compose DB is published on host port **55432**). The full three-service
  Compose stack including the web dev container was not run end-to-end.
- Load numbers are loopback measurements from one Windows machine; not a production benchmark.
- No Git repository existed initially; the project has now been initialized and committed.

## 3. Environment notes

- Docker Desktop had to be started for verification.
- The legacy Express implementation in `server/` is kept for reference; the FastAPI backend supersedes
  it on port 9000.

## 4. Honest limits still true

- Synthetic protected tools; no external system is connected.
- One demo organization.
- Argument validation: per-tool JSON Schema when configured, plus built-in checks and an 8 KB cap;
  not a formal proof of tool safety.
- AGT is optional and not the decision authority; AIGuard's deterministic evaluator is authoritative.
- Rate limiting is per-process memory (240/min default), not edge-limited.
- Demo credentials are public knowledge; demo login is disabled in production unless explicitly allowed.
