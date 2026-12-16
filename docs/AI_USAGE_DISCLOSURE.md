# AIGuard — AI Tools and Open-Source Software Disclosure

This document discloses the AI-assisted development tools, runtime AI models/providers, and open-source technologies used in **AIGuard**, along with what our team implemented and verified.

---

## 1. AI-Assisted Development Tools

During development, testing, and documentation, AI coding assistants (including **Antigravity / Gemini**) were used for:
- Reviewing FastAPI, SQLAlchemy, and React/Vite codebases and identifying bugs (e.g., cross-site session token fallback, tenant isolation gaps on policy endpoints, UI state synchronization).
- Drafting and refactoring unit/integration tests (`backend/tests/`), Alembic migration scripts, and markdown documentation.
- Automating browser-based QA and verification scripts.

### What Our Team Designed, Implemented, and Verified
- **Security & Governance Architecture:** The core principle — *"The AI proposes actions; AIGuard independently enforces whether those actions can execute"* — was designed and enforced server-side (`backend/app/governance.py`, `backend/app/services.py`), never delegated to an LLM.
- **Independent Verification:** Every AI-assisted code change was reviewed, tested against `pytest` (`backend/tests/`), built with Vite (`npm run build --prefix client`), and manually verified against the live Render deployment (`https://aiguard-web-gw5v.onrender.com` and `https://aiguard-api-6f3i.onrender.com`).
- **Known Limitations of AI-Generated Code:** AI-generated suggestions can occasionally miss cross-cutting concerns (such as cross-site cookie restrictions or tenant-scoping edge cases) or introduce stale UI copy; all such issues discovered during live auditing were manually reproduced, fixed, and regression-tested.

---

## 2. Runtime AI Providers & Models

AIGuard operates in `FREE_ONLY_MODE=true` by default and never silently switches to a paid model:

| Provider | Model | Role in AIGuard | Notes & Limitations |
|---|---|---|---|
| **OpenRouter** | `openrouter/free` | Default 24/7 cloud planner for live Render deployment | Subject to upstream free-tier rate limits (`429`) and external availability. |
| **Ollama (Local)** | `qwen3.5:4b` | Local privacy-preserving planner | Runs on local hardware (`127.0.0.1:11434`) behind an authenticated proxy (`deploy/ollama_proxy.py`, `:11435`) and temporary HTTPS tunnel (`localhost.run`). Unavailable when the local host/tunnel is offline. |
| **Google Gemini** | `gemini-3.8-flash` (configurable) | Optional cloud provider adapter | Requires `GEMINI_API_KEY` and `GEMINI_FREE_TIER_CONFIRMED=true` when `FREE_ONLY_MODE=true`. |
| **Labelled Sandbox** | Deterministic local planner | Fallback when no live key is configured | Explicitly labelled as sandbox/synthetic in UI and run metadata; never disguised as live LLM inference. |

---

## 3. Open-Source Technologies & Libraries

### Backend (`backend/requirements.txt`)
- **FastAPI** & **Uvicorn** — REST API, dependency injection, SSE event streaming, and ASGI serving.
- **SQLAlchemy 2.x** & **Alembic** — ORM, schema definitions, and database migrations (SQLite for local dev, PostgreSQL via `psycopg` on Render).
- **Pydantic v2** — Request/response schema validation.
- **Passlib / Argon2 (`argon2-cffi`)** — Password hashing.
- **Cryptography (Fernet)** — Encryption at rest for connector credentials when `ENCRYPTION_KEY` is configured.
- **HTTPX** — Async/sync HTTP client for OpenRouter, Ollama, Gemini, and GitHub REST API calls.
- **Pytest** — Automated backend and security regression testing.
- **Playwright** *(optional, disabled by default via `ENABLE_BROWSER=false`)* — Restricted browser automation adapter.

### Frontend (`client/package.json`)
- **React 18** & **React Router** — Single-page application and routing.
- **Vite** — Development server and production static bundler.
- **Tailwind CSS** — Responsive utility-first styling.
- **Lucide React** — Iconography.
- **Framer Motion** — UI transitions and status animations.

---

*Note: All third-party libraries remain the property of their respective maintainers under their published open-source licenses.*
