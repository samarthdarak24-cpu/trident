# AIGuard — Implementation Plan (this work stream)

This plan supersedes the older root-level `IMPLEMENTATION_PLAN.md`, which described the *previous* delivery
(a governance gateway demo). The audit that motivated this plan is in `docs/PROJECT_AUDIT.md`.

## Guiding decisions

1. **Extend, never replace.** The governance gateway (policy engine, approvals, hash-chain audit, SSE tail,
   session/RBAC) is real and tested. All new agent functionality is built on top of it.
2. **The gateway stays authoritative.** The model proposes; application code validates, authorizes, executes
   once and records evidence. No model-supplied permission decision is trusted.
3. **Honest credentials.** No `GEMINI_API_KEY` or OAuth credential is present in this environment. Integrations
   that need secrets are fully implemented but reported as disconnected until configured. One real,
   credential-free external integration (GitHub public REST API) is implemented and verified end to end.
4. **Existing tests must keep passing.** Roles and routes are added additively; demo accounts remain.

## Stages and status

| Stage | Goal | Status |
|---|---|---|
| 1 | Audit repository, docs, frameworks, APIs, DB, auth, AI, pages, mocks, deployment; run app | Done (`docs/PROJECT_AUDIT.md`) |
| 2 | Design target architecture | Done (`docs/AGENT_ARCHITECTURE.md`) |
| 3 | Backend data model + APIs: registration, tenants, roles, runs, steps, receipts, events, evaluator | In progress |
| 4 | Real AI agent runtime: Gemini primary + deterministic sandbox, dynamic JSON planner, lifecycle | Pending |
| 5 | Tool registry + real GitHub tool + MCP discovery + verification receipts | Pending |
| 6 | Genuine external service end to end (GitHub public API) | Pending |
| 7 | Secure approvals for agent steps (reuse hash-bound approvals) | Pending |
| 8 | Event streaming for run lifecycle (persisted, reconnectable) | Pending |
| 9 | Company dashboard additions (runs, execution history, approvals, audit) | Pending |
| 10 | Evaluator workspace (isolated tenant, guided scenarios, evidence) | Pending |
| 11 | Security/observability hardening + tenant isolation tests | Pending |
| 12 | Tests: unit, integration, e2e, failure | Pending |
| 13 | Deployment config + documentation + final report | Pending |

## Concrete implementation steps

### Backend (Python / FastAPI)

- **Config**: add `GEMINI_API_KEY`, `GEMINI_MODEL`, `ENCRYPTION_KEY`, `GITHUB_TOKEN` (optional),
  `EVALUATOR_*`, resource limits, retention. Never log secrets.
- **Models (new, additive)**: `organization_members`, `invitations`, `password_reset_tokens`,
  `agent_definitions`, `agent_runs`, `run_events`, `execution_steps`, `tool_calls`, `tool_results`,
  `execution_receipts`, `memories`, `connector_credentials`, `artifacts`, `evaluation_scenarios`,
  `evaluation_runs`, `usage_records`. Keep existing tables and columns untouched.
- **Tenant layer**: a single `org_of(user)` helper; every new query filters by `organization_id`.
  Refactor the hardcoded `org-1` writes in the new code paths to use the caller's org.
- **Auth extension**: `POST /auth/register` (creates org + company_admin), `/auth/forgot-password`,
  `/auth/reset-password`, `/auth/verify-email` (token-based; delivery disabled without mail config and
  clearly reported), `/auth/logout-all`.
- **Roles**: `platform_admin`, `company_admin`, `employee`, `evaluator` added as first-class values while
  keeping legacy `admin`/`analyst`/`approver` for backward compatibility. Capability matrix in one place.
- **Agent runtime** (`app/agent_runtime/`): orchestrator with persisted lifecycle
  (`CREATED, VALIDATING, PLANNING, WAITING_FOR_APPROVAL, RUNNING, VERIFYING, COMPLETED, FAILED, CANCELLED`);
  planner calls Gemini with structured JSON output when a key exists, otherwise the labelled local sandbox
  planner; bounded step loop; every tool proposal re-validated by the gateway.
- **Tool registry** (`app/tools/`): each tool has id, name, description, JSON input schema, permission,
  risk, provider, handler, timeout, verification. Real tools: `github_repo_info`, `github_search_repos`
  (public API, verified by re-fetch); plus governed wrappers for the existing synthetic tools used by labs.
- **MCP**: keep discovery via `mcp_adapter`; add discovery endpoint and per-org allowlist/disable.
- **APIs**: `/api/v1/runs` (create, get, list, cancel, resume, evidence), `/api/v1/events/runs/{id}` (SSE),
  `/api/v1/connectors` (status/test/connect/disconnect), `/api/v1/evaluations` (scenarios, run, reset),
  `/api/v1/admin` (users, companies, health), `/api/v1/overview` (real counters).
- **Verification/reliability**: execution receipts with provider response reference and verification status;
  bounded retry with exponential backoff + jitter for transient network errors only; idempotency keys;
  timeouts; cancellation checks; run recovery on startup (mark stale RUNNING as FAILED with honest reason).

### Frontend (React + Vite + Tailwind)

Preserve every existing page and the Finexy visual language. Add:

- Registration, forgot/reset password pages; evaluator login path.
- Agent Workspace v2: task submission, dynamic plan view, persisted run state, live timeline from run SSE,
  tool-call cards with real arguments/results, approval cards, final report + evidence links.
- Run history with filters, approval centre, audit centre (already present, reuse), integration centre with
  real connection status and test button, evaluator workspace with guided scenarios and reset.
- Shell navigation updated for the new modules; role-gated menu entries.

### Security / observability / reliability

- Derive tenant from session on every endpoint; cross-tenant access returns 404.
- Encrypt connector credentials at rest (Fernet derived from `ENCRYPTION_KEY`); never return secrets.
- SSRF protection (allowlisted hosts for web/GitHub tools), prompt-injection labelling of tool output,
  rate limits, origin checks (existing), secret redaction in logs, webhook signature verification helper.
- Structured run/tool metrics and OpenTelemetry-compatible spans where SDK is available; token/cost tracking.
- Retention job for ephemeral data (reset tokens, expired approvals, old run events) documented.

### Testing

- Fix the MCP test to spawn the active interpreter (`sys.executable`).
- Unit tests: planner schema, state transitions, permission checks, approval binding, GitHub arg validation.
- Integration tests: register → isolated org → run with real GitHub tool → receipt → verify → evidence;
  Gemini adapter status without key (sandbox label) and with a stubbed client (plan parsing); SSE run stream.
- Failure tests: invalid credentials, timeout, malformed tool output, duplicate idempotency, revoked permission,
  tenant isolation (org A cannot read org B run), restart recovery.
- Keep the existing 28 tests green; add new tests in `backend/tests/`.

### Deployment & docs

- `.env.example` with all new placeholders; Docker/compose updates; CI runs the full suite.
- Docs: README, `ARCHITECTURE.md`, `AGENT_RUNTIME.md`, `MCP_INTEGRATIONS.md`, `SECURITY.md`,
  `DATABASE_SCHEMA.md`, `API_REFERENCE.md`, `EVALUATOR_GUIDE.md`, `DEPLOYMENT.md`, `TESTING.md`,
  plus the four audit docs already created.

## Definition of done — tracked at the end

Every checkbox in the build request is re-checked in `docs/FINAL_REPORT.md`, with honest "needs credentials"
markers where an external secret is genuinely required.
