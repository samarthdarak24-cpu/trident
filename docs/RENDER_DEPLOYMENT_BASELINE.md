# AIGuard — Render Deployment Baseline

**Date:** 2026-12-15  
**Repository:** `https://github.com/samarthdarak24-cpu/trident.git` (`master`)  
**Workspace:** `c:\Users\darak\Downloads\trident`

## 1. Architecture Summary
- **Frontend (`client/`)**: React 18 + Vite 6 SPA (`client/package.json`). Uses `VITE_API_URL` (`client/src/lib/api.js`, `client/src/context/LiveContext.jsx`) with `credentials: 'include'` for cookie-authenticated API calls and SSE streams.
- **Backend (`backend/`)**: Python 3.12 + FastAPI (`backend/app/main.py`, `backend/pyproject.toml`). Uses SQLAlchemy 2.0 + `psycopg[binary]>=3.1` for PostgreSQL, Alembic (`backend/migrations/`, head `f1a2b3c4d5e6`) + `init_db()` on startup.
- **Database**: SQLite (`sqlite:///./data/aiguard.db`) for local development; Render-managed PostgreSQL 18 (`aiguard-db`) in production.
- **AI Providers (`backend/app/provider_manager.py`)**:
  - Local development: Ollama (`http://localhost:11434`, `qwen3.5:4b`).
  - Cloud / Render: OpenRouter (`openrouter/free` with `FREE_ONLY_MODE=true`), plus Gemini (`gemini-3.8-flash`) configured as secondary provider.
- **Security & Governance**: Native policy evaluator, gateway (`run_gateway`), single-use argument-bound approvals (`15m` TTL), SHA-256 hash-chained audit log (`AuditEvent`), and advisory-lock concurrency protection (`lock_sequence`, `lock_audit_chain`).

## 2. Issues Discovered & Fixed During Audit
1. **PostgreSQL `DATABASE_URL` Driver (`backend/app/core/config.py`)**: Render's `fromDatabase: property: connectionString` injects `postgresql://...`, which defaults SQLAlchemy to `psycopg2` (not installed). Fixed `_database_url()` to normalize `postgres://` and `postgresql://` to `postgresql+psycopg://`.
2. **Cross-Site Session Cookies (`backend/app/core/config.py`, `backend/app/core/security.py`, `render.yaml`)**: `aiguard-web-gw5v.onrender.com` and `aiguard-api-6f3i.onrender.com` are cross-site (`onrender.com` is on the Public Suffix List). Added `COOKIE_SAMESITE` support and set `COOKIE_SECURE="true"` + `COOKIE_SAMESITE="none"` in `render.yaml`.
3. **Render Subdomain Collision (`render.yaml`)**: `aiguard-web.onrender.com` and `aiguard-api.onrender.com` were already taken globally on Render. Updated `VITE_API_URL` and `CLIENT_ORIGIN` in `render.yaml` to the assigned URLs (`https://aiguard-api-6f3i.onrender.com` and `https://aiguard-web-gw5v.onrender.com`).
4. **PostgreSQL `VARCHAR(80)` Truncation in `_record_step` (`backend/app/agent_runtime/orchestrator.py`)**: OpenRouter generated a 107-character `action` for `create_report`, triggering `psycopg.errors.StringDataRightTruncation` (`HTTP 500`) on PostgreSQL. Bounded `step_key[:40]`, `action[:80]`, `tool[:80]`, `risk[:20]` in `_record_step` with a regression test in `backend/tests/test_platform.py`.
5. **PostgreSQL Concurrency Hardening (`backend/app/audit.py`, `backend/app/agent_runtime/events.py`)**: Added `lock_sequence`, `lock_audit_chain`, and `SAVEPOINT`-scoped retries in `emit_event`.
