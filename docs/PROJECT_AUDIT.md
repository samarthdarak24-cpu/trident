# AIGuard — Project Audit

Audit date: 2026-12-14. Scope: the full `trident/` repository, executed before any change in this work stream.
This document records what was actually found, including the state left by an earlier development pass.

## 1. Repository structure

| Directory | What it is | State |
|---|---|---|
| `backend/` | FastAPI 2.x API, SQLAlchemy ORM, Alembic migrations, pytest suite, Dockerfile | Primary, working backend |
| `client/` | React 18 + Vite + Tailwind console | Primary, working frontend |
| `server/` | Legacy Express/Node governance proxy | Reference only; README says do not run on port 9000 together with FastAPI |
| `.references/agent-guard/` etc. | Cloned third-party open-source governance tools | Reference material, licences in `THIRD_PARTY_NOTICES.md` |
| `docs/` | Architecture, API, security, testing, prior audit, final report | Present |

## 2. Documentation reviewed

`README.md`, `PLAN.md`, `IMPLEMENTATION_PLAN.md`, `docs/ARCHITECTURE.md`, `docs/API.md`,
`docs/SECURITY.md`, `docs/TESTING.md`, `docs/EXISTING_PROJECT_AUDIT.md`, `docs/FINAL_REPORT.md`,
`THIRD_PARTY_NOTICES.md`, `.env.example`, `.github/workflows/backend.yml`, `docker-compose.yml`.

The README honestly describes an MVP: synthetic protected tools, one demo organization, no SSO/MFA,
deterministic offline planner by default, optional live OpenAI model not exercised.

## 3. Frontend

React 18 + Vite + Tailwind, JavaScript (not TypeScript). Existing routes:

- Public: `/`, `/how-it-works`, `/platform`, `/roles`, `/pricing`, `/faq`, `/login`
- Console (`/app`): Overview, Gateway, Agents, Workspace, Integrations, Tools, Policies, Approvals,
  Tests, Audit, Reports, Users, Settings, Help

Shared context: `AuthContext` (session cookie via `/api/v1/auth`), `LiveContext` (one `EventSource` on
`/api/v1/events/stream`). `useLoad` polls console data every 5 s. The visual language is a custom
"Finexy" style (coral/charcoal, pill nav, dark mode). No component library beyond Tailwind primitives.

## 4. Backend APIs

All under `/api/v1`: auth (login, demo-login, logout, me, profile, password), health, dashboard,
registry, policies, gateway (`execute`, requests), approvals, audit (+verify, export, anchor), reports,
testing lab, users/notifications, ai-agents (status, LangGraph run, scripted run), workspace, events,
integrations. Full contract in `docs/API.md` and `/api/docs`.

## 5. Database, auth and authorization

- SQLAlchemy 2.x; SQLite file `backend/data/aiguard.db` locally, PostgreSQL via `DATABASE_URL`.
- 19 mapped tables (the README/architecture doc say 17; `agent_threads` and `agent_thread_messages` were added later).
- Argon2id password hashing; opaque random session tokens stored only as SHA-256 hashes in `sessions`;
  HttpOnly/SameSite cookie; 8 h expiry; revocation on logout.
- RBAC roles: `admin`, `analyst`, `approver`. `require_roles(...)` dependency; `capabilities()` view model.
- **Tenant scoping is incomplete**: most service functions hardcode `organization_id="org-1"` instead of
  deriving it from the authenticated user. Only one organization is seeded. This is the single largest
  correctness gap against the multi-tenant requirement.

## 6. Existing AI integrations and agent implementations

- `ai_agents/langgraph_adapter.py`: a real `StateGraph` ReAct loop (`agent -> tools -> agent`). Each tool
  is a governed wrapper that opens a fresh DB session and calls `run_gateway`, so decisions, approvals,
  counters and audit apply. Default model is an offline deterministic planner that pattern-matches the task
  into at most four tool calls. Optional `ChatOpenAI` needs `AIGUARD_LANGGRAPH_MODEL=openai:...` + key +
  extra package; not installed or exercised.
- `ai_agents/openai_adapter.py`, `demo_agent.py`, `mcp_adapter.py`: optional adapter and MCP discovery.
- `ai_agents/base.py`: common agent interface.
- **No Gemini integration.** No dynamic JSON plan object is persisted; there is no explicit agent task
  lifecycle state machine; no execution receipts/verification objects; no three-tier memory.

## 7. Pages and roles

Landing and public pages exist; login uses seeded demo accounts or demo-login drop-down. Console is gated by
a signed-in user; some write actions are admin-only. There is no registration, no forgot/reset password, no
email verification, no platform-admin vs company-admin vs employee vs evaluator distinction, and no
dedicated evaluator workspace.

## 8. Incomplete / fake / hardcoded elements

- `governance.execute_tool()` returns **synthetic fixtures** for all nine tools (e.g. "Acme (synthetic)",
  "status: simulated, sent: False"). No external system is connected.
- `read_external_document` returns a canned prompt-injection string used by the security lab.
- `services.seed_database()` writes hundreds of historical `ActionRequest` rows with synthetic months
  for chart data.
- Hardcoded `org-1` in `services.py`, `workspace.py`, `langgraph_adapter.py`, `report_payload`, and elsewhere.
- No real tool result verification (re-fetch after write), no retries/backoff, no idempotency beyond the
  gateway key, no cancellation, no recovery of interrupted runs.
- Integration Centre reports *status of frameworks/adapters*, not real connected SaaS accounts.
- No OpenTelemetry/traces/token/cost metrics; structured logging is basic.

## 9. Deployment and environment

Dockerfile (API), `docker-compose.yml` (PostgreSQL + API + web), Alembic migrations (two revisions),
GitHub Actions workflow for backend. `.env.example` at root and `backend/.env.example` contain placeholders.
No real credentials are committed. Docker daemon was not available in this environment for a full stack run.

## 10. Running the existing application — verified in this audit

- Runtime: Python 3.12 in `.venv-agt`, Node 22, npm 10. No `GEMINI_API_KEY`, `OPENAI_API_KEY`,
  `DATABASE_URL` or `ENCRYPTION_KEY` set in the environment.
- Installed `backend[dev,agents]` and `google-genai`. A local Windows Application Control policy blocked
  SQLAlchemy's compiled `.pyd` extensions; they were disabled in the venv so the shipped pure-Python
  fallbacks load. No source change was required.
- Baseline test run: **27 passed, 1 failed**. The failure (`test_mcp_discovery_against_a_real_server`)
  is an environment issue: the test spawns bare `python` (3.13, lacks `mcp`) instead of the venv interpreter.
  The application code is unaffected; the test harness is fixed during implementation.
- External network: `https://api.github.com/repos/octocat/Hello-World` returned HTTP 200 with real data
  (full_name, stargazers_count). A genuine credential-free integration is therefore feasible.

## 11. Audit conclusion

The repository already contains a strong, tested **governance gateway** — the authorization, approval and
audit primitives are real and should be preserved and reused. It does **not** yet contain the autonomous
agent platform described in the build request. The implementation therefore extends, not replaces, this
codebase: add a real Gemini-connected planner/orchestrator with persisted task lifecycle, a governed tool
registry with at least one genuine external tool (GitHub public API), tenant isolation and registration,
and an evaluator workspace — while keeping every existing page, test and behaviour working.
