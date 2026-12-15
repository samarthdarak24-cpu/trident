# AIGuard — Live AI Integration Baseline

**Date:** 2026-12-15  
**Repository:** `https://github.com/samarthdarak24-cpu/trident.git` (`master`)  
**Frontend URL:** `https://aiguard-web-gw5v.onrender.com`  
**Backend URL:** `https://aiguard-api-6f3i.onrender.com`  
**Database:** Render PostgreSQL 18 (`aiguard-db`)

## Baseline Verification
- `GET https://aiguard-api-6f3i.onrender.com/api/v1/system/health` -> `200 OK`, `"status": "ok"`, `"mode": "fastapi-sqlalchemy-postgresql"`, `"database": "healthy"`, `"policy_engine": "healthy"`, `"gateway": "ready"`.
- `FREE_ONLY_MODE=true` enforced server-side (`backend/app/provider_manager.py`).
- Cloud default active provider: `openrouter` (`openrouter/free`).
- Local development model: Ollama `qwen3.5:4b` at `http://127.0.0.1:11434`.
- Authenticated Ollama proxy (`deploy/ollama_proxy.py`) added to allow Render `aiguard-api` to reach local `qwen3.5:4b` over an authenticated HTTPS tunnel without exposing `11434` unauthenticated.
