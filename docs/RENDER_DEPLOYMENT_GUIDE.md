# AIGuard — Render Deployment Guide

## 1. Blueprint Overview (`render.yaml`)
- **Repository**: `https://github.com/samarthdarak24-cpu/trident`
- **Branch**: `master`
- **Blueprint**: `render.yaml` at repository root
- **Resources**:
  1. `aiguard-db` — Render PostgreSQL (free plan, database `aiguard`, user `aiguard`)
  2. `aiguard-api` — Docker Web Service (`./backend/Dockerfile`, context `./backend`, free plan)
  3. `aiguard-web` — Static Site (`./client/dist`, SPA rewrite `/* -> /index.html`)

## 2. Exact Service Commands & Health Check
- **Frontend Build Command**: `npm --prefix client ci && npm --prefix client run build`
- **Frontend Publish Directory**: `./client/dist`
- **Backend Build**: Docker (`./backend/Dockerfile` -> `pip install --no-cache-dir ".[gemini]"`)
- **Backend Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-9000}`
- **Backend Health Check Path**: `/api/v1/system/health`
- **Database Migration Command** (if needed manually in Render shell): `python -m alembic upgrade head` (tables are also initialized on boot via `init_db()`, Alembic head `f1a2b3c4d5e6`).

## 3. Render Dashboard Deployment Steps
1. Open `https://dashboard.render.com` -> **New -> Blueprint**.
2. Connect `samarthdarak24-cpu/trident`, branch `master`, blueprint path `render.yaml`.
3. Provide secret env vars on `aiguard-api`:
   - `OPENROUTER_API_KEY` (required for live AI)
   - `GITHUB_TOKEN` (optional, raises GitHub API rate limits)
   - `ENCRYPTION_KEY` and `ANCHOR_KEY` are auto-generated (`generateValue: true`).
4. Click **Deploy Blueprint** and wait for `aiguard-db`, `aiguard-api`, and `aiguard-web` to reach **Available / Live**.
5. If Render assigns suffixed subdomains (e.g., `aiguard-web-gw5v.onrender.com`, `aiguard-api-6f3i.onrender.com`), update `VITE_API_URL` and `CLIENT_ORIGIN` in `render.yaml` and push to `master` so Blueprint auto-syncs.
6. Optional additional keys in `aiguard-api` -> **Environment**: `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_FREE_TIER_CONFIRMED`, `GOOGLE_API_KEY`, `RESEND_API_KEY`.

## 4. Verification & Troubleshooting
- **Health**: `GET https://aiguard-api-6f3i.onrender.com/api/v1/system/health` -> `200 OK`, `"mode": "fastapi-sqlalchemy-postgresql"`.
- **Logs**: Render Dashboard -> `aiguard-api` -> **Logs**.
- **Live Agent Test**: Open `https://aiguard-web-gw5v.onrender.com/app/providers` -> **Test connection** on OpenRouter -> open `/app/runs` -> submit a task and verify `201 Created`, gateway decision, and persistence across page reload.
- **Common Failures**:
  - `401` after login: verify `CLIENT_ORIGIN` matches the exact frontend origin and `COOKIE_SECURE=true`, `COOKIE_SAMESITE=none`.
  - `psycopg2` import error: ensure `_database_url()` normalizes `postgresql://` to `postgresql+psycopg://`.
  - Cold-start `503`: Render free services spin down after inactivity; wait ~30–60s for wake-up.
