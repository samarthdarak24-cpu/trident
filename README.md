# AIGuard — AI Agent Security and Governance Platform

[![AIGuard — Hackathon Demonstration Video (click to watch on YouTube)](docs/assets/aiguard-demo-thumbnail.jpg)](https://youtu.be/4FEqYatbYn4)

**AIGuard — Hackathon Demonstration Video** *(Click the preview above to watch on YouTube)*
Watch the complete working prototype, including real AI-agent execution, deterministic `ALLOW` / `DENY` / `REQUIRE_APPROVAL` gateway decisions, human approvals, and audit evidence.
- **Watch on YouTube:** https://youtu.be/4FEqYatbYn4
- **Download MP4 (GitHub Release):** https://github.com/samarthdarak24-cpu/trident/releases/download/v1.0.0-hackathon-demo/1vid.-.MERGE.-.Videobolt.net.mp4
- **GitHub Release:** https://github.com/samarthdarak24-cpu/trident/releases/tag/v1.0.0-hackathon-demo

---

AIGuard turns natural-language tasks into **verified, policy-governed AI agent operations**. A live LLM (OpenRouter `openrouter/free` or local Ollama `qwen3.5:4b`) plans the task, while AIGuard's independent server-side Security Gateway enforces policies, human approvals, and tamper-evident audit logging before any protected tool executes.

> **Live Prototype (Render):**
> - **Frontend:** https://aiguard-web-gw5v.onrender.com
> - **Backend API:** https://aiguard-api-6f3i.onrender.com
> - **Health Endpoint:** https://aiguard-api-6f3i.onrender.com/api/v1/system/health

---

## 1. The Real-World Problem
Autonomous AI agents can search repositories, query internal records, and call external APIs. Without an independent enforcement boundary, a prompt injection, hallucinated argument, or over-privileged tool can leak data or trigger unauthorized side effects.

## 2. The AIGuard Solution
**The AI proposes actions; AIGuard independently enforces whether those actions can execute.**
- The model never executes a tool directly, never mutates policies, and never sees raw API credentials.
- Every proposed tool call passes through a deterministic, fail-closed Security Gateway returning **ALLOW**, **DENY**, or **REQUIRE_APPROVAL**.

## 3. Main Features
- **Selectable Free-Tier AI Providers (`FREE_ONLY_MODE=true`):** OpenRouter (`openrouter/free`, 24/7 Render default), local Ollama (`qwen3.5:4b` via authenticated proxy + HTTPS tunnel), optional Gemini, and a clearly labelled deterministic sandbox fallback. No silent switching to paid models.
- **Deterministic Security Gateway:** JSON-Schema validation, tenant-scoped policy evaluation, hard-deny precedence (`BULK_EXPORT_PROHIBITED`), and fail-closed defaults.
- **Human-in-the-Loop Approvals:** Sensitive actions pause execution (`REQUIRE_APPROVAL`), bind an exact-argument SHA-256 hash with a 15-minute TTL, enforce single-use consumption (`409` on replay), and prevent execution if rejected.
- **Verified Tool Execution:** Real GitHub REST API search/repo/README tools with execution receipts, admin-approved local MCP tools, synthetic lab tools, and optional Playwright browser automation (`ENABLE_BROWSER=false` by default).
- **Tamper-Evident Audit & Security Test Lab:** Append-only SHA-256 hash-chained audit logs (`POST /api/v1/audit/verify`), 13 automated Security Test Lab scenarios, and JSON/CSV compliance exports.
- **Multi-Tenant Isolation & RBAC:** Argon2id password hashing, SHA-256 hashed server sessions (cookie + Bearer fallback), and strict `org_id` isolation across all tenant resources.

## 4. Architecture Overview
```
React Console (:8000) ──► FastAPI (:9000) ──► Agent Runtime (Orchestrator / Planner)
                                │                      │
                    Auth + RBAC + Tenant Scoping       ▼
                                │             Unified Provider Manager
                                │             (OpenRouter / Ollama / Gemini / Sandbox)
                                ▼
                    Security Gateway (Fail-Closed)
                Schema -> Policy -> Approval? -> Execute Once -> Receipt -> Audit Chain
                                │
                    PostgreSQL (Render) / SQLite (Local Dev)
```
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full Mermaid diagram, module table, and data flows.

## 5. Technology Stack
- **Frontend:** React 18, Vite 6, Tailwind CSS, React Router, Lucide React, Framer Motion
- **Backend:** Python 3.12+, FastAPI, Uvicorn, SQLAlchemy 2.x, Alembic, Pydantic v2, HTTPX, Argon2 (`argon2-cffi`), Cryptography (Fernet)
- **Database:** PostgreSQL (`psycopg`, Render) / SQLite (local development)
- **Testing:** Pytest, Vite production build, live browser & API verification

## 6. Repository Structure
```
trident/
├── backend/
│   ├── app/
│   │   ├── ai_agents/        # Provider manager, OpenRouter, Ollama, Gemini, LangGraph adapters
│   │   ├── agent_runtime/    # Orchestrator, planner, lifecycle, SSE events, memory, reliability
│   │   ├── api/              # FastAPI routers (auth, runs, gateway, policies, approvals, audit, etc.)
│   │   ├── core/             # Config and security primitives
│   │   ├── tools/            # GitHub REST API, MCP, and optional browser adapters
│   │   ├── governance.py     # Policy engine, synthetic tools, Security Test Lab scenarios
│   │   ├── main.py           # FastAPI entrypoint and lifespan seeding
│   │   ├── models*.py        # SQLAlchemy models
│   │   └── services.py       # Gateway execution, approvals, audit chain, reporting
│   ├── migrations/           # Alembic migrations
│   ├── tests/                # Pytest backend & security regression suite
│   ├── Dockerfile
│   └── pyproject.toml        # backend dependencies (+ optional extras)
├── client/
│   ├── src/
│   │   ├── components/       # Shared layout, sidebar, UI primitives
│   │   ├── lib/api.js        # API client with cookie + Bearer session fallback
│   │   └── pages/            # Dashboard, Runs, Gateway, Policies, Approvals, Tools, Audit, etc.
│   └── package.json
├── deploy/
│   ├── ollama_proxy.py       # Authenticated local proxy for Ollama (:11435)
│   └── README-RENDER.md
├── docs/                     # Architecture, benchmarks, demo script, AI disclosure, reports
├── .env.example              # Environment variable template (placeholders only)
└── render.yaml               # Render Blueprint (static frontend + Docker API + PostgreSQL)
```

## 7. Prerequisites
- **Python 3.12+**
- **Node.js 20+** and **npm**
- **Git**
- *(Optional)* **Ollama** (https://ollama.com) with `qwen3.5:4b` for local inference

## 8. Local Installation & Setup

### Windows (PowerShell)
```powershell
git clone https://github.com/samarthdarak24-cpu/trident.git
cd trident
Copy-Item .env.example .env

# 1. Backend virtual environment & dependencies
python -m venv .venv-agt
.\.venv-agt\Scripts\Activate.ps1
pip install -e "backend[dev]"

# 2. Frontend dependencies
npm --prefix client install
```

### Linux / macOS
```bash
git clone https://github.com/samarthdarak24-cpu/trident.git
cd trident
cp .env.example .env

python3 -m venv .venv-agt
source .venv-agt/bin/activate
pip install -e "backend[dev]"

npm --prefix client install
```

## 9. Database, Migrations & Seed Data
By default in local development, AIGuard uses SQLite (`DATABASE_URL=sqlite:///./data/aiguard.db`). On startup (`backend/app/main.py` lifespan), tables are initialized and **idempotent seed data** is loaded automatically (4 demo/evaluator accounts, 7 agents, 14 tools, core policies, 13 Security Test Lab scenarios, and 9 Evaluator scenarios).

To run Alembic migrations manually:
```powershell
Set-Location backend
..\.venv-agt\Scripts\python.exe -m alembic upgrade head
```

## 10. AI Provider Configuration

### OpenRouter (Free-Tier Cloud Default)
1. Set `FREE_ONLY_MODE=true`, `ACTIVE_AI_PROVIDER=openrouter`, `OPENROUTER_MODEL=openrouter/free`.
2. Add your `OPENROUTER_API_KEY` to `.env` (never commit `.env`).

### Local Ollama (`qwen3.5:4b`)
1. Install Ollama and pull the model:
   ```powershell
   ollama pull qwen3.5:4b
   ollama list
   ```
2. For local dev, set `ACTIVE_AI_PROVIDER=ollama`, `OLLAMA_BASE_URL=http://127.0.0.1:11434`, `OLLAMA_MODEL=qwen3.5:4b`.
3. For exposing local Ollama to Render securely, see [docs/OLLAMA_LIVE_SETUP.md](docs/OLLAMA_LIVE_SETUP.md) (`deploy/ollama_proxy.py` on `:11435` with `OLLAMA_AUTH_TOKEN` + HTTPS tunnel).

## 11. Environment Variable Reference
See [.env.example](.env.example) for the complete list. Key variables:
- `DATABASE_URL` — SQLite (dev) or PostgreSQL `postgresql+psycopg://...` (prod)
- `CLIENT_ORIGIN` — Allowed frontend origin for CORS
- `FREE_ONLY_MODE` — `true` (rejects non-free models)
- `ACTIVE_AI_PROVIDER` — `openrouter` | `ollama` | `gemini` | `sandbox`
- `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`
- `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `OLLAMA_AUTH_TOKEN`, `OLLAMA_TIMEOUT_SECONDS`
- `GITHUB_TOKEN` *(optional; increases public GitHub REST API rate limit)*
- `ALLOW_DEMO_LOGIN` — `true` for hackathon/demo evaluation; set `false` in hardened production

## 12. Starting the Application Locally

**One command (from the repo root, after the install steps in §8):**
```powershell
npm run dev
```
This starts the FastAPI backend on `:9000` (using `.venv-agt`) and the Vite frontend on `:8000` together.

**Or run the two processes separately:**

**Terminal 1 — Backend (FastAPI on port 9000):**
```powershell
Set-Location backend
..\.venv-agt\Scripts\python.exe -m uvicorn app.main:app --port 9000
```

**Terminal 2 — Frontend (Vite on port 8000, proxies `/api` to `:9000`):**
```powershell
npm run dev --prefix client
```
Open http://localhost:8000 in your browser (both `http://localhost:8000` and `http://127.0.0.1:8000` are allowed origins).

## 13. Running Tests & Production Build
```powershell
# Full backend & security test suite (from repo root)
npm test
# equivalent: .\.venv-agt\Scripts\python.exe -m pytest -q backend/tests

# Frontend production build
npm run build --prefix client
```

## 14. Sample Safe Agent Task & Security Verification
1. Sign in via **Demo Login** as **Security Admin** (`admin@aiguard.demo`).
2. Open **AI Agent Runs** (`/app/runs`) and submit:
   `Look up the public GitHub repository owasp/www-project-top-10-for-large-language-model-applications using github_repo_info and summarize it.`
3. Verify the run executes `github_repo_info` with gateway decision `ALLOW` and produces a verified receipt.
4. Open **Security Gateway** (`/app/gateway`), test a prohibited export (`DENY`) and `send_email` (`REQUIRE_APPROVAL`), reject the approval in `/app/approvals`, and verify **Audit Logs** (`/app/audit` → **Verify chain**) and **Security Test Lab** (`/app/tests` → `13/13`).

## 15. Render Deployment
Defined in [render.yaml](render.yaml) (`aiguard-web` static site + `aiguard-api` Docker web service + `aiguard-db` PostgreSQL). See [deploy/README-RENDER.md](deploy/README-RENDER.md).

## 16. Troubleshooting & Known Limitations
- **Cross-site cookies on Render:** Modern browsers may block third-party `ag_session` cookies; AIGuard automatically falls back to an `Authorization: Bearer` session token.
- **Local Ollama availability:** Remote Render inference against local Ollama requires the local host, `deploy/ollama_proxy.py`, and HTTPS tunnel to stay online; otherwise use OpenRouter (`openrouter/free`).
- **External integrations:** Gmail OAuth, Resend, and SMTP remain `disconnected` without external credentials; Slack is not implemented; event streaming uses AIGuard custom SSE (not AG-UI 1.0).
- **Render free tier:** Free PostgreSQL databases have a 90-day expiry, and idle services incur cold-start latency.

## 17. AI Tools & Open-Source Disclosure
See [docs/AI_USAGE_DISCLOSURE.md](docs/AI_USAGE_DISCLOSURE.md) for full details on AI coding assistants, runtime models, and open-source libraries.
