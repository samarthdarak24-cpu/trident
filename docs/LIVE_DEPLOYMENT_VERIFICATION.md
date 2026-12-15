# AIGuard — Live Deployment Verification

**Date:** 2026-12-15  
**Deployed Backend Commit:** `694686c` (plus documentation commits)

## Verified Checks
- **Proxy & Auth Unit Tests (`backend/tests/test_ollama_proxy.py`)**: `8 passed in 2.18s` (missing/invalid token `401`, valid `/api/tags` & `/api/chat` `200`, disallowed `/api/pull`/`/api/delete`/`/api/push` `403`, payload > limit `413`, timeout `504`, connect error `502`, `OllamaProvider` Bearer header).
- **Platform Security & Concurrency Tests (`backend/tests/test_platform.py`)**: `39 passed` (auth, tenant isolation, gateway `ALLOW`/`DENY`/`REQUIRE_APPROVAL`, single-use approval replay `409`, audit hash chain, advisory locks, PostgreSQL `VARCHAR` bounds).
- **Full Backend Suite (`backend/tests`)**: `93 passed, 1 skipped` (prior to `babed7a` + `694686c` additions; targeted suites re-ran after edits).
- **Frontend Production Build (`npm --prefix client run build`)**: `vite build` exited `0`.
- **Live Render Health**: `https://aiguard-api-6f3i.onrender.com/api/v1/system/health` -> `200 OK`, `fastapi-sqlalchemy-postgresql`.
- **Secret Hygiene**: `.env` untracked/ignored; `VITE_` bundle contains only `VITE_API_URL`; `OLLAMA_AUTH_TOKEN` stored only in Render Environment and local scratch file outside Git.
