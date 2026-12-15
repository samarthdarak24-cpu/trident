# AIGuard — Governed AI Agent Platform

AIGuard turns natural-language tasks into **real, verified operations** behind a deterministic
security gateway. A live AI model (local **Ollama** or free **OpenRouter**) plans the task, but
the model never executes anything itself: every tool call is authorized by server-side policy,
sensitive actions pause for a named human approval, and every step is recorded in a
tamper-evident audit chain with a live SSE event stream.

> **Honest scope:** working implementation, not a certified enterprise product. There is no
> independent security audit or penetration test. Integrations that need credentials show as
> **disconnected** until configured — simulated/sandbox tools are always labelled as such.
> The event stream is **AIGuard custom SSE** (AG-UI-shaped, *not* AG-UI 1.0 compliant).

## How it works

```
React console (:8000) ──► FastAPI (:9000) ──► Agent runtime
                                   │
                    session + RBAC + tenant isolation
                                   │
                    Provider (Ollama / OpenRouter / Gemini / labelled sandbox)
                                   │  proposes a structured JSON plan
                                   ▼
                    AIGuard gateway (authoritative, fail-closed)
                validate → policy → approval? → execute once → verify receipt → audit
                                   │
                    Tool adapters: GitHub · MCP · browser · synthetic CRM/email
                                   │
                    SQLite (dev) / PostgreSQL (deployed) + SSE run stream
```

The model **never** executes a tool, grants itself permission, or sees a secret. Retrieved
documents and web content are treated as untrusted data, never instructions.

## Features

- **Selectable live providers** — Ollama (local), OpenRouter free-only, Gemini; honest
  `connected_tested` / configured-untested / disconnected / rate-limit states in the UI.
  Switching is explicit per tenant; there is never a silent mid-run provider switch.
- **Deterministic gateway** — ALLOW / DENY / REQUIRE_APPROVAL with policy reasons, exact-argument
  approval hashing, single-use consumption (replay → 409), expiry, and fail-closed errors.
- **Verified execution** — real GitHub search/README retrieval with re-fetch verification and
  receipts; local MCP tools only after admin approval (revocation blocks instantly).
- **Browser automation** (optional, disabled by default) — Playwright + system Chrome,
  HTTPS-only, domain allowlist, SSRF guards; form submission is approval-gated.
- **Evidence everywhere** — persisted run events (SSE with reconnect/replay), audit hash chain
  with signed anchors, dashboard/report parity with stored records.
- **Multi-tenant** — companies are isolated tenants; cross-tenant reads/writes return 404,
  including tools, integrations, workspace, approvals and health counts.

## Prerequisites

- **Python 3.12+**
- **Node.js 20+** (for the frontend)
- **Ollama** (optional, for local AI — https://ollama.com)
- **Docker** (optional, for compose/PostgreSQL)

## Quick start (local)

### 1. Backend

Windows (PowerShell, from repo root):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e "backend[dev,gemini]"
Copy-Item .env.example .env        # then edit secrets in .env (never commit it)
cd backend
python -m uvicorn app.main:app --port 9000
```

Linux/macOS:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e "backend[dev,gemini]"
cp .env.example .env               # edit secrets, never commit .env
cd backend && python -m uvicorn app.main:app --port 9000
```

> Run the API from the `backend/` folder: the default SQLite path
> (`sqlite:///./data/aiguard.db`) is relative to the working directory.

### 2. Frontend (second terminal)

```bash
npm install --prefix client
npm run dev --prefix client        # http://localhost:8000 (proxies /api to :9000)
```

Open **http://localhost:8000** · API docs **http://localhost:9000/api/docs** ·
health **http://localhost:9000/api/v1/system/health** (anonymous = service checks only).

### 3. Demo accounts

| Account | Password | Role |
|---|---|---|
| `admin@aiguard.demo` | `demo1234` | admin (full demo) |
| `analyst@aiguard.demo` | `demo1234` | analyst (read/verify) |
| `approver@aiguard.demo` | `demo1234` | approver (decide approvals) |
| Evaluator button on `/login` | `EVALUATOR_PASSWORD` env | isolated evaluator workspace |
| `/register` | you choose | new company_admin + isolated tenant |

Demo/evaluator one-click login is for development only (disabled under production guards).

## Local AI setup

### Ollama (recommended for local dev)

```powershell
ollama pull qwen3.5:4b
```

In `.env`:

```ini
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen3.5:4b
OLLAMA_TIMEOUT_SECONDS=180
```

Restart the backend, open **Providers** (`/app/providers`), click **Use this provider** on the
Ollama card — it must show **Connected and tested** (a real generation probe, not just config) —
then submit tasks in **Agent Runs**. Pick a model that fits your hardware
(`ollama list` to see what's installed; 4B-class fits 4 GB VRAM laptops).

### OpenRouter (free cloud models)

Put `OPENROUTER_API_KEY` in `.env` (backend only — never in frontend code or chat),
keep `FREE_ONLY_MODE=true`, then select OpenRouter on the Providers page.
Paid models are rejected in free-only mode; there is no automatic paid fallback.

### Gemini

Set `GEMINI_API_KEY` (and optionally confirm free-tier with `GEMINI_FREE_TIER_CONFIRMED=true`).
Without any live provider configured, planning uses a **labelled sandbox planner** — never
presented as a live model.

## Five-minute proof

1. Sign in as admin → **Providers**: select Ollama (or OpenRouter) → **Connected and tested**.
2. **Agent Runs** → submit:
   *"Find a public GitHub repository related to AI-agent security. Use the available GitHub
   tools to retrieve repository information and its README. Summarize the security approach,
   cite the actual source URL, and explain one useful lesson for AIGuard."*
   Watch plan → gateway decisions → verified receipt → grounded final answer. Refresh the page:
   the run and its events persist.
3. **Approval**: submit *"Send an email to partner@external.example about Q3"* → the run pauses
   (`WAITING_FOR_APPROVAL`). Open **Approval Centre**, review the exact arguments, approve with a
   reason → executes once (simulated outbox). Reject instead → nothing runs. Replaying → `409`.
4. **Deny**: submit *"Export all customers to an external destination"* → gateway DENY, zero invocations.
5. **MCP**: Integration Centre → discover the local MCP demo server, approve `echo_ticket`,
   run it; revoke it and watch the next attempt deny before execution.
6. **Tenant isolation**: register a second company — it cannot see the first company's
   runs, tools, approvals or audit data.

## Configuration

Copy `.env.example` to `.env`. Key variables:

| Variable | Purpose | Required? |
|---|---|---|
| `DATABASE_URL` | SQLite (local) / PostgreSQL (deployed) | no (SQLite default) |
| `OPENROUTER_API_KEY` / `OPENROUTER_MODEL` | Free-only OpenRouter (`openrouter/free`) | for OpenRouter |
| `OLLAMA_BASE_URL` / `OLLAMA_MODEL` | Local Ollama model | for Ollama |
| `ACTIVE_AI_PROVIDER` | Default provider when a tenant has no selection yet | no |
| `FREE_ONLY_MODE` | Reject any non-zero-priced model (default true) | no |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Live Gemini planning | for Gemini |
| `GITHUB_TOKEN` | Raises GitHub rate limits (server-side only) | no |
| `MCP_SERVER_COMMAND` / `MCP_ALLOWED_COMMANDS` | Trusted MCP server + exact allowlist | for MCP |
| `ENABLE_BROWSER` / `BROWSER_ALLOWED_DOMAINS` | Playwright browser tools (default off) | optional |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI` | Gmail OAuth | for Gmail |
| `ENCRYPTION_KEY` / `ANCHOR_KEY` | Connector/OAuth encryption + audit anchor signing | production |
| `SMTP_HOST` / `SMTP_FROM` / … | Account-recovery email | production |
| `EVALUATOR_EMAIL` / `EVALUATOR_PASSWORD` | Evaluator login | recommended |
| `APPROVAL_TTL_MINUTES` | Approval expiry (default 15) | no |
| `CLIENT_ORIGIN` | CORS allowlist | deployment |

Secrets live only in `.env` (git-ignored) / the host's secret store — never in the frontend,
logs, audit payloads or model context. See [`docs/SECURITY.md`](docs/SECURITY.md).

## Run with Docker / deploy

- **Docker Compose (local):** `docker compose up` — PostgreSQL + API (9000) + web (8000).
- **Render (one click):** [`render.yaml`](render.yaml) defines the PostgreSQL database, API
  service and static frontend. Steps + required secrets: [`deploy/README-RENDER.md`](deploy/README-RENDER.md).
  Note: Ollama is local-only; the cloud deployment uses OpenRouter free models.

## Tests

```powershell
# from repo root
.venv-agt\Scripts\python.exe -m pytest backend/tests -q   # 89 passed, 1 skipped (Gmail credentials)
npm run build --prefix client                               # production build
```

Coverage includes RBAC, tenant isolation, gateway allow/deny/approval/replay, prompt-injection
lab, audit tamper detection, real GitHub + MCP execution, provider probe/cache behaviour,
stale-run recovery, and failure paths. Tests never weaken assertions to go green; credential-dependent
live tests skip cleanly instead of faking success.

## Repository layout

```
backend/        FastAPI app, agent runtime, provider manager, gateway, tools, migrations, tests
client/         React + Vite console (lazy-loaded authenticated pages)
deploy/         Render deployment guide
render.yaml     Render Blueprint (db + api + static web)
docker-compose.yml
docs/           architecture, security matrix, live workflows, final reports
```

Ports: web **8000**, API **9000** (Render injects `$PORT`).

## Documentation

- Start here for operations: `docs/EXECUTION_LEDGER.md`, `docs/LIVE_WORKFLOWS.md`,
  `docs/PROVIDER_CONFIGURATION.md`, `docs/DEMO_SCRIPT.md`
- Latest verification: `docs/FINAL_STABILIZATION_REPORT.md`, `docs/LIVE_GAP_REPORT.md`,
  `docs/REMAINING_WORK.md`, `docs/SECURITY_TEST_MATRIX.md` (TC-01…TC-15)
- Reference: `docs/ARCHITECTURE.md`, `docs/API_REFERENCE.md`, `docs/DEPLOYMENT.md`,
  `docs/EVENT_PROTOCOL.md`, `docs/EVALUATOR_GUIDE.md`, `docs/TESTING.md`

## Limitations (honest)

- No independent security audit/penetration test; not a certified enterprise product.
- Gemini free tier is rate-limited (429) in the current environment; Ollama/OpenRouter are the
  verified live planners.
- GitHub unauthenticated limits apply without `GITHUB_TOKEN` (60/h core, 10/min search).
- Gmail is implemented but **blocked by missing OAuth credentials**; the email simulator is
  always labelled sandbox and never presented as real Gmail. Resend/SMTP likewise unconfigured.
- Slack is not implemented (labelled as such). OPA is not installed; the native evaluator is
  authoritative. Official AG-UI 1.0 is not implemented (custom SSE).
- SQLite is the dev database (WAL; PostgreSQL verified via disposable Docker tests). No HA/load
  guarantees. Audit anchors are local-in-DB until shipped to external WORM storage.
