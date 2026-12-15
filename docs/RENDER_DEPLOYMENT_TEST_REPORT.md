# AIGuard — Render Deployment Test Report

**Date:** 2026-12-15  
**Frontend URL:** `https://aiguard-web-gw5v.onrender.com`  
**Backend URL:** `https://aiguard-api-6f3i.onrender.com`  
**Deployed Commit:** `babed7a`

## 1. Local Pre-Deploy Verification
- `.\.venv-agt\Scripts\python.exe -m pytest backend\tests -q`: **93 passed, 1 skipped** (prior to `babed7a` orchestrator fix).
- `.\.venv-agt\Scripts\python.exe -m pytest backend\tests\test_platform.py -q`: **39 passed** (after `babed7a` orchestrator fix, including `test_record_step_truncates_long_fields_for_postgres`).
- `npm --prefix client run build`: **Succeeded** (`vite build`).
- Alembic head: `f1a2b3c4d5e6 (head)`.

## 2. Live Render Smoke Tests
- **Health Check (`GET /api/v1/system/health`)**: `200 OK`, `"status": "ok"`, `"mode": "fastapi-sqlalchemy-postgresql"`, `"database": "healthy"`, `"policy_engine": "healthy"`, `"gateway": "ready"`.
- **Auth & Cross-Site Session**: `POST /api/v1/auth/login` (`admin@aiguard.demo`) -> `200 OK`; `GET /api/v1/auth/me` after page reload -> `200 OK` (no CORS or `401` errors post-login).
- **SPA Routes (direct navigation & reload)**: `/`, `/login`, `/app`, `/app/runs`, `/app/policies`, `/app/approvals`, `/app/tools`, `/app/integrations`, `/app/connectors`, `/app/audit`, `/app/evaluator`, `/app/reports`, `/app/settings`, `/app/providers` all returned `200` and rendered cleanly.
- **OpenRouter Provider Test (`/app/providers`)**: `POST /api/v1/providers/openrouter/test` -> `200 OK`, `status: "connected_tested"`, `"Live free-model request succeeded."` (`openrouter/free`, `FREE_ONLY_MODE=true`).
- **Live Multi-Step Agent Run (`run-252a2358`)**:
  - Task: `"List public GitHub repositories for octocat and summarize security posture"`
  - `POST /api/v1/runs` -> `201 Created` (`openrouter` / `openrouter/free`, `plan mode: live`).
  - Step 1: `github_search_repos` -> `ALLOW` (`WITHIN_ASSIGNED_SCOPE`), `verified`, `succeeded`.
  - Step 2: `create_report` -> `ALLOW` (`WITHIN_ASSIGNED_SCOPE`), `succeeded`.
  - Final state: `Completed` (`1745 ms`, `1853 tokens`, `cost: 0`), persisted across `/app/runs` reload.
- **Security Gateway Approval & Rejection (`run-0cb83fb4` / `apr-a555c334`)**:
  - Task: `"Send an email to security@example.com with subject Test and body Hello"`
  - `send_email` -> `REQUIRE_APPROVAL` (`EXTERNAL_EMAIL_APPROVAL`, `pol-org-1-send_email v1`), run paused at `Needs approval`.
  - Rejected on `/app/approvals` (`POST /api/v1/approvals/apr-a555c334/reject` -> `200 OK`), zero tool execution side effects.
- **Audit Chain (`/app/audit`)**: `Chain valid`, events recorded sequentially in PostgreSQL.

## 3. Free-Tier Operational Notes
- Render free web services spin down after inactivity (cold-start requests can take ~30–60s).
- `aiguard-db` is on the Render free PostgreSQL plan (check Render dashboard for free-tier limits/expiry).
- `ENABLE_BROWSER=false` in `render.yaml`; Gmail OAuth, Slack, and MCP remain disconnected until external credentials are configured.
