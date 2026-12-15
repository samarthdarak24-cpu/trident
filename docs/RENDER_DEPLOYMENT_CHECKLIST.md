# AIGuard — Render Deployment Checklist

- [x] Verify `.gitignore` excludes `.env`, `.venv-agt/`, `node_modules/`, `client/dist/`, `data/`, `*.pyc`.
- [x] Scan tracked files for hardcoded secrets (`git grep` clean).
- [x] Verify `backend/tests/test_platform.py` passes (`39 passed`).
- [x] Verify `npm --prefix client run build` succeeds (`vite build`).
- [x] Normalize `DATABASE_URL` (`postgresql+psycopg://`) in `backend/app/core/config.py`.
- [x] Enable `COOKIE_SECURE=true` and `COOKIE_SAMESITE=none` for cross-site Render origins.
- [x] Bound `execution_steps` string columns in `backend/app/agent_runtime/orchestrator.py` for PostgreSQL `VARCHAR` limits.
- [x] Update `render.yaml` with actual assigned Render subdomains (`aiguard-web-gw5v.onrender.com`, `aiguard-api-6f3i.onrender.com`).
- [x] Push verified commits to `origin/master`.
- [x] Deploy `aiguard-db`, `aiguard-api`, and `aiguard-web` via Render Blueprint (`aiguard-trident`).
- [x] Configure `OPENROUTER_API_KEY`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_FREE_TIER_CONFIRMED`, `GOOGLE_API_KEY`, and `RESEND_API_KEY` in `aiguard-api` Render Environment.
- [x] Verify `GET /api/v1/system/health` (`200 OK`, `fastapi-sqlalchemy-postgresql`).
- [x] Verify live login, OpenRouter `Test connection` (`connected_tested`), multi-step agent run (`run-252a2358` `Completed`), `REQUIRE_APPROVAL` + `Reject` (`apr-a555c334`), and `/app/audit` chain integrity.
