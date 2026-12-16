# AIGuard — Final Live Verification Report

**Date:** 2026-12-16  
**Repository:** `https://github.com/samarthdarak24-cpu/trident.git` (`master`)  
**Live Frontend:** `https://aiguard-web-gw5v.onrender.com`  
**Live Backend:** `https://aiguard-api-6f3i.onrender.com` (`mode: fastapi-sqlalchemy-postgresql`)

---

## 1. Automated Verification
- **Full Backend Suite**: `.\.venv-agt\Scripts\python.exe -m pytest -q backend/tests` → **106 passed, 1 skipped in 95.69s** (`1 skipped` = Google OAuth integration test without OAuth client credentials).
- **Frontend Production Build**: `npm run build --prefix client` → **Succeeded in 13.62s** (`1969` modules transformed, 0 warnings).

## 2. Live Render Verification Summary
- **Seed Data & Auth**: All 4 seeded roles (`admin`, `analyst`, `approver`, `evaluator`), 7 agents, 14 tools, 13 Security Test Lab scenarios, and 9 Evaluator scenarios verified (`200 OK`); Bearer session fallback (`0d244fe`) resolved cross-site cookie blocking on `*.onrender.com`.
- **Full CRUD (`AIGUARD-QA-` records)**: Verified Policies (`pol-a9bc9766`), Agents (`agt-7463cc65`), Tools (`tool-a9ef9e3d`), Workspace Threads (`thr-5a5db637`), Approvals (`apr-626755d3` rejected with 0 execution; `apr-cbe3f0b4` approved with 1 simulated execution), Reports (JSON `151,123 B`, CSV `39,460 B`), and Settings health re-check (`Operational`).
- **Live AI Agents**:
  - **OpenRouter (`openrouter/free`, 24/7 default)**: `run-f73eb868` (`Completed`, `1879 ms`, `github_repo_info` `ALLOW` / `verified`), `run-770bd33d` (`Completed`, `3155 ms`, `github_research_readme` `ALLOW` / `verified`).
  - **Ollama (`qwen3.5:4b` via authenticated proxy + `localhost.run` tunnel)**: `run-3bc8403f` (`Completed`, `1291 ms`, `github_get_readme` `ALLOW` / `verified`). *(Requires local host + proxy + tunnel to remain online; OpenRouter stays 24/7 active default.)*
- **Security & Isolation**:
  - Tenant isolation on `/policies` fixed (`fb4f560`).
  - Group F `deny-export` (`run-b3133be5`) → `denied` (`BULK_EXPORT_PROHIBITED`, 0 approvals).
  - Security Test Lab (`run-68ae3bf3`) → **13/13 passed** (`7540 ms`).
  - Audit hash chain verified (`ok: true`).

## 3. Defects Fixed in This Pass
1. Cross-site Render session auth (`0d244fe` — `security.py`, `auth.py`, `api.js`).
2. Tenant isolation on `/policies` (`fb4f560` — `policies.py`).
3. UI/copy/refresh fixes (`Approvals.jsx`, `Settings.jsx`, `Tools.jsx`, `policies.py` test note).

## 4. Release Status
**READY FOR HACKATHON DEMONSTRATION** on `https://aiguard-web-gw5v.onrender.com` with `openrouter/free` (`FREE_ONLY_MODE=true`) as the 24/7 default. External-credential integrations (Gmail OAuth, Resend domain, SMTP) and unimplemented Slack remain honestly labelled.
