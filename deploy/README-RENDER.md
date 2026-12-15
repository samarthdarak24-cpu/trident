# Deploy AIGuard on Render (easy mode)

Repo layout stays simple — nothing was moved:

```
backend/          FastAPI API (Dockerfile inside)
client/           React + Vite frontend
render.yaml       Render Blueprint (DB + API + static web)
docker-compose.yml  local full-stack compose (optional)
docs/             all documentation
```

## One-click deploy

1. Push this repo to GitHub (already done by your agent — `master` branch).
2. Go to <https://dashboard.render.com> → **New → Blueprint**.
3. Connect the GitHub repo `samarthdarak24-cpu/trident`, branch `master`.
4. Render reads `render.yaml` and creates:
   - `aiguard-db` — PostgreSQL database
   - `aiguard-api` — API web service (Docker, health check `/api/v1/system/health`)
   - `aiguard-web` — static frontend (SPA rewrite to `index.html`)
5. When prompted, set these **secret** env vars on `aiguard-api`:
   - `OPENROUTER_API_KEY` — your OpenRouter key (required for live AI in the cloud).
     Never commit it; paste only in the Render dashboard.
   - `ENCRYPTION_KEY` — generate: `openssl rand -hex 32`
   - `ANCHOR_KEY` — generate: `openssl rand -hex 32`
   - `GITHUB_TOKEN` — optional (raises GitHub rate limits).
6. Deploy. Open `https://aiguard-web.onrender.com`, sign in with the demo admin
   (`admin@aiguard.demo` / `demo1234`), open **Providers** — OpenRouter should show
   `connected_tested` after its test — then submit a task in **Agent Runs**.

If the service names `aiguard-web` / `aiguard-api` are taken on Render, edit the two
URLs in `render.yaml` (`VITE_API_URL`, `CLIENT_ORIGIN`) to your assigned subdomains
and push again.

## Important notes

- **Ollama is local-only.** Render free web services have no GPU and cannot run your
  local `qwen3.5:4b`. The cloud deployment uses OpenRouter free models
  (`FREE_ONLY_MODE=true`, no paid fallback). Keep using Ollama for local development.
- The blueprint uses `AIGUARD_ENV=development` so the demo deploy boots without SMTP.
  Before any real production use: set `AIGUARD_ENV=production`, real
  `ENCRYPTION_KEY`/`ANCHOR_KEY`, `ALLOW_DEMO_LOGIN=false`, `COOKIE_SECURE=true`, and a
  real SMTP sender (the app refuses to start in production mode without them — by design).
- Free web services sleep after inactivity; the first request after idle can take
  ~1 minute. The free PostgreSQL plan has limits/expiry — check your plan in the dashboard.
- Browser automation stays disabled in the cloud image (`ENABLE_BROWSER=false`); Gmail
  stays disconnected until Google OAuth credentials exist. Nothing fake is shown as connected.
- Database: tables are created automatically on first boot (`init_db`), and Alembic
  migrations (`backend/migrations/`, head `f1a2b3c4d5e6`) are included in the image if
  you ever need `python -m alembic upgrade head` inside the service shell.

## Local development (unchanged)

```powershell
# API (from backend/)
..\.venv-agt\Scripts\python.exe -m uvicorn app.main:app --port 9000
# Frontend (repo root)
npm run dev --prefix client   # http://localhost:8000
```
