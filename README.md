# AIGuard — Autonomous AI Agent Platform

AIGuard is a governed autonomous-agent platform. A company creates an isolated workspace, connects approved
services, and gives employees an agent that turns natural-language tasks into **real, verified operations**.
Every tool call is authorized by a deterministic policy gateway; sensitive actions pause for a named human;
every step is recorded in a tamper-evident audit chain and a live event stream.

> **Honest scope.** This is a working, production-oriented implementation, not a certified enterprise product.
> There is no independent security audit or penetration test. Tools that need external credentials show as
> **disconnected** until configured. One genuine credential-free external integration (GitHub public REST API)
> is implemented and tested end to end. Where no key is set, planning uses a clearly-labelled local sandbox
> planner — it is never presented as a live Gemini model. See [Limitations](#limitations-honest).

## How it works

```
React console (:8000) ──► FastAPI (:9000) ──► Agent runtime
                                │                  │
                    session + RBAC + tenant     Gemini planner (or labelled sandbox)
                                │                  │  proposes structured JSON plan
                                │                  ▼
                                │          AIGuard gateway (authoritative)
                                │       validate → policy → approval → execute once → audit
                                │                  │
                                │           Tool adapters (real APIs / sandbox)
                                │                  │
                                └── SQLite / PostgreSQL ◄── receipts + verification + events
                                            │
                              SSE run stream (AG-UI-shaped) + audit hash chain
```

The model **never** executes a tool, grants itself permission, or sees a secret. Application code owns every
decision. Retrieved documents/web content are data, never instructions.

## Quick start

### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e "backend[dev,gemini]"
npm install --prefix client

# API on :9000 (SQLite created + seeded automatically, incl. evaluator workspace)
python -m uvicorn app.main:app --port 9000 --app-dir backend

# Web on :8000 (separate terminal)
npm run dev --prefix client
```

### Linux / macOS

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e "backend[dev,gemini]"
npm install --prefix client
python -m uvicorn app.main:app --port 9000 --app-dir backend   # terminal 1
npm run dev --prefix client                                    # terminal 2
```

Open **http://localhost:8000** · API docs **http://localhost:9000/api/docs** · health
**http://localhost:9000/api/v1/system/health** · readiness `/api/v1/system/ready`.

### Accounts

| Account | Password | Role | Purpose |
|---|---|---|---|
| Register at `/register` | you choose | company_admin | New isolated company workspace |
| Evaluator button on `/login` | `EVALUATOR_PASSWORD` | evaluator | Isolated test workspace |
| `admin@aiguard.demo` | `demo1234` | admin (legacy) | Original governance demo |

Demo/evaluator login is disabled in production unless explicitly allowed. Set `GEMINI_API_KEY` for live
planning; otherwise the UI labels the run `sandbox`.

## Five-minute proof

1. **Register** a company at `/register` — you become its administrator.
2. **Agent workspace** (`/app/runs`) → “Look up GitHub repo info for octocat/Hello-World”.
   The agent creates a dynamic plan, calls the real GitHub API, re-fetches to verify, and records a receipt.
3. Open **evidence** — see the provider reference (`github.com/...`), `verified` status and real tool results.
4. **Approval**: submit “Send an email to partner@external.example about Q3”. The run pauses
   (`WAITING_FOR_APPROVAL`). Approve in the Approval Centre → the step executes once; reject → nothing runs;
   replay an approval → `409`.
5. **Deny**: submit “Export all customers to an external destination”. The gateway denies it; zero invocations.
6. **Live stream**: the run timeline shows persisted events (`PLAN_CREATED`, `TOOL_CALL`, `TOOL_RESULT`,
   `VERIFICATION_RESULT`, …) arriving over SSE; reconnect uses `Last-Event-ID`.
7. **Evaluator**: sign in via the Evaluator button, run guided scenarios, inspect evidence, reset the workspace.
8. **Tenant isolation**: register a second company — it cannot see the first company's runs, approvals or audit.

## Configuration

Copy `.env.example` to `.env` and set what you need. Key variables:

| Variable | Purpose | Required? |
|---|---|---|
| `DATABASE_URL` | SQLite (local) / PostgreSQL (deployed) | no (SQLite default) |
| `GEMINI_API_KEY` | Enables live Gemini planning | for live planning |
| `GEMINI_MODEL` | Model id (default `gemini-3.8-flash`) | no |
| `ENCRYPTION_KEY` | Fernet key for connector credentials and OAuth tokens | production |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI` | Google OAuth for Gmail | for Gmail |
| `GOOGLE_OAUTH_SCOPES` | Least-privilege Gmail scopes | no (defaults readonly+compose) |
| `GITHUB_TOKEN` | Raises GitHub rate limit (server-side only; never sent to the frontend) | no (public API works) |
| `OLLAMA_BASE_URL` / `OLLAMA_MODEL` / `OLLAMA_TIMEOUT_SECONDS` | Local Ollama provider (e.g. `OLLAMA_MODEL=qwen3.5:4b` after `ollama pull qwen3.5:4b`) | no (OpenRouter works) |
| `OPENROUTER_API_KEY` / `OPENROUTER_MODEL` | Free-only OpenRouter provider (`FREE_ONLY_MODE=true` default) | for OpenRouter |
| `MCP_SERVER_COMMAND` / `MCP_ALLOWED_COMMANDS` | Trusted MCP server + exact command allowlist | for MCP |
| `ENABLE_BROWSER` / `BROWSER_ALLOWED_DOMAINS` / `BROWSER_EXECUTABLE` | Safe Playwright browser adapter | optional |
| `SMTP_HOST` / `SMTP_FROM` / `SMTP_USER` / `SMTP_PASSWORD` | Account recovery email delivery | production |
| `EVALUATOR_EMAIL` / `EVALUATOR_PASSWORD` | Evaluator login | recommended |
| `APPROVAL_TTL_MINUTES` | Approval expiry | no (15 default) |
| `MAX_PLAN_STEPS` / `MAX_RUN_SECONDS` | Runtime limits | no |
| `CLIENT_ORIGIN` | CORS allowlist | deployment |

Secrets are never logged or returned to the browser. See [`docs/SECURITY.md`](docs/SECURITY.md).

## Tests

```powershell
cd backend; python -m pytest -q        # 89 passed, 1 skipped (Gmail OAuth without credentials)
npm run build --prefix client          # production build
```

Coverage includes RBAC, tenant isolation, real GitHub execution + verification, approval
pause/approve/reject/replay, SSE events, task lifecycle, Gemini plan parsing (unit), and failure paths.

## Documentation

- `docs/PROJECT_AUDIT.md`, `docs/EXISTING_ARCHITECTURE.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/AGENT_ARCHITECTURE.md`
- `docs/ARCHITECTURE.md`, `docs/AGENT_RUNTIME.md`, `docs/MCP_INTEGRATIONS.md`
- `docs/SECURITY.md`, `docs/DATABASE_SCHEMA.md`, `docs/API_REFERENCE.md`
- `docs/EVALUATOR_GUIDE.md`, `docs/DEPLOYMENT.md`, `docs/TESTING.md`, `docs/FINAL_REPORT.md`
- `docs/SECURITY_TEST_MATRIX.md` (TC-01…TC-15 evidence), `docs/DEMO_SCRIPT.md` (three-minute judge run), `docs/EXECUTION_LEDGER.md`
- Legacy governance docs: `docs/API.md`, `docs/TESTING.md` (gateway scenarios), `docs/EXISTING_PROJECT_AUDIT.md`

## Repository layout

```
backend/   FastAPI app, agent runtime, tool registry, models, migrations, pytest suite
client/    React 18 + Vite + Tailwind console (existing pages preserved + new agent pages)
server/    legacy Express reference implementation (do not run with FastAPI on :9000)
docs/      architecture, runtime, security, database, API, evaluator, deployment, testing
```

Ports: Web **8000**, API **9000**. Port 5173 is never used.

## Limitations (honest)

- No Gemini key in this environment → sandbox planner is used and labelled; the live provider test and
  credential-gated integration test exist but were not run with a real key.
- GitHub public API and the local stdio MCP demo server are live-tested. Google OAuth/Gmail is implemented
  end-to-end in code (OAuth, encrypted refresh, draft/send tools, approval, re-fetch verification) but live
  consent/delivery is blocked by missing Google credentials. Slack/CRM are not implemented and show disconnected.
- Browser automation is implemented and live-tested with system Chrome 158 (headless probe, `example.com`
  extraction and screenshot). Form submission remains approval-bound and was not tested against a third-party form.
- The run event stream is **AIGuard custom SSE**, AG-UI-shaped but not AG-UI 1.0 compliant; see
  `docs/EVENT_PROTOCOL.md`.
- One seeded company + one evaluator tenant; additional companies are created through registration. Cross-tenant
  isolation is tested, but no load/HA test was run.
- The audit chain is tamper-evident with signed local anchors; no external WORM/timestamp service is configured.
- No SSO/MFA/SCIM, no independent security review, no external secret manager.
