# AIGuard Target Agent Architecture

This is the architecture being implemented on top of the existing governance gateway
(see `docs/EXISTING_ARCHITECTURE.md`). It intentionally reuses the gateway for every side effect.

## 1. Trust model (unchanged and enforced)

```
User ──► FastAPI (session + RBAC + tenant) ──► Agent orchestrator
                                                   │ proposes only
                                                   ▼
                                            AIGuard gateway (authoritative)
                                       validate → policy → approval → execute once → audit
                                                   │
                                                   ▼
                                     Tool adapters → real services / sandbox
```

- The language model never executes a tool, never grants itself permission, and never sees secrets.
- External content (web pages, repo descriptions, emails) is data only. It cannot change tools, policy or state.
- Every tool proposal is re-validated against the caller's agent grants and policy before execution.

## 2. Components

### Agent runtime (`app/agent_runtime/`)

| Component | Responsibility |
|---|---|
| `models.py` | `TaskState` enum + valid transition table; persisted lifecycle |
| `planner.py` | Builds a structured JSON plan from the task, available tools and context. Primary: Gemini with structured output. Fallback: labelled local sandbox planner. Returns `{task, objective, steps:[{id, action, tool, arguments, risk, requires_approval, reason}], notes}` |
| `orchestrator.py` | Creates run → validate → plan (PLANNING) → for each step: gateway call → record tool call/result/receipt → handle WAITING_FOR_APPROVAL → verify → RUNNING/VERIFYING → finalise COMPLETED/FAILED. Supports cancel and resume. |
| `memory.py` | Three isolated stores: short-term (current run + tool observations), long-term (approved org instructions/preferences), task memory (past runs, failures, verified results). All keyed by `organization_id`. |
| `events.py` | Persist run lifecycle events (`RUN_CREATED`, `PLAN_CREATED`, `STEP_STARTED`, `TOOL_CALL`, `TOOL_RESULT`, `APPROVAL_REQUIRED`, `APPROVAL_DECIDED`, `VERIFICATION`, `RUN_COMPLETED`, `RUN_FAILED`) with monotonic sequence for SSE reconnect. |
| `recovery.py` | On startup, mark runs stuck in RUNNING/PLANNING beyond a timeout as FAILED with an honest reason; never re-execute a possibly completed destructive step. |

### Tool layer (`app/tools/`)

A registry where each entry declares: `id`, `name`, `description`, `input_schema` (JSON Schema),
`required_permission`, `risk` (low/medium/high), `provider`, `handler`, `timeout_seconds`,
`verification` (callable or re-fetch spec), `enabled`.

Real tools implemented now:

| Tool | Provider | Credentials | Verification |
|---|---|---|---|
| `github_repo_info` | GitHub public REST API | none (optional token raises rate limit) | Re-fetch repo by `full_name`, compare id |
| `github_search_repos` | GitHub public REST API | none | Re-run bounded query, compare top result id |

Governed wrappers for the existing synthetic tools (`get_ticket`, `search_customer`, `send_email`,
`export_customers`, `read_external_document`, etc.) remain available for the security lab and sandbox
scenarios and are labelled synthetic in every response.

MCP tools are discovered via the existing `mcp_adapter`, schema-validated, allowlisted per org, and always
executed through the gateway — never directly from the model.

### Gemini integration (`app/ai_agents/gemini_adapter.py`)

- Uses `google-genai`. `GEMINI_API_KEY` + `GEMINI_MODEL` (default `gemini-3.8-flash`) from env.
- `status()` reports `available`, `model`, `configured`, `error`, and `mode` — no key means
  `mode="sandbox"` and a clear note. The UI must display this honestly.
- `generate_plan(task, tools, context)` requests a JSON plan conforming to a declared schema, parses and
  **validates** it: only tool names from the registry survive; arguments are coerced/checked; unexpected
  fields are dropped; plan length is bounded. Bad output raises a typed error → run fails honestly.
- `final_answer(task, steps)` summarises actual observed results, not a fabricated narrative.
- A stubbed client is used in tests so plan parsing is covered without a key. No live key = no live claim.

## 3. Persisted task lifecycle

```
CREATED → VALIDATING → PLANNING → RUNNING → VERIFYING → COMPLETED
                          │            │           │
                          │            ├─ WAITING_FOR_APPROVAL ─► (decided) ─► RUNNING
                          │            ├─ FAILED
                          │            └─ CANCELLED
                          └─ FAILED
```

States live in `agent_runs.state`; every transition writes a `run_events` row and an `audit_events` row.
Frontend state is never authoritative; the client re-reads the run and subscribes to the event stream.

## 4. Data added (all tenant-owned)

`organization_members`, `invitations`, `password_reset_tokens`, `agent_definitions`, `agent_runs`,
`run_events`, `execution_steps`, `tool_calls`, `tool_results`, `execution_receipts`, `memories`,
`connector_credentials` (encrypted), `artifacts`, `evaluation_scenarios`, `evaluation_runs`, `usage_records`.

Existing tables remain; the new code always scopes by `user.organization_id`.

## 5. Roles and tenants

| Role | Scope | Key powers |
|---|---|---|
| `platform_admin` | platform | manage users/companies, health, global config |
| `company_admin` | one org | workspace config, integrations, policies, audit, approvals |
| `employee` | one org | submit tasks, view own results, request approval |
| `evaluator` | evaluator tenant only | guided scenarios, custom tasks, approvals, evidence, reset |
| legacy `admin`/`analyst`/`approver` | one org | preserved; mapped via capability matrix for existing pages/tests |

Tenant isolation: every endpoint derives org from the session. Cross-tenant ids return 404. The evaluator
tenant has its own sandbox connectors and can never query a company's runs, memories or audit log.

## 6. Event streaming (AIGuard custom SSE, AG-UI-shaped)

```
{ "eventId", "runId", "sequence", "type", "timestamp", "data": {...} }
```

`GET /api/v1/events/runs/{id}` tails persisted `run_events` (DB-tail, like the existing audit stream),
supports `Last-Event-ID`, heartbeats and reconnect. The existing `GET /api/v1/events/stream` (audit tail)
is preserved. No event is emitted unless a durable row exists. Model chain-of-thought and credentials are
never in the payload.

**Not AG-UI 1.0 compliant:** official AG-UI uses `RUN_STARTED`, `RUN_FINISHED`, `RUN_ERROR`,
`TOOL_CALL_START/ARGS/END/RESULT`, `threadId`, numeric timestamps and other fields. The exact differences and a
future adapter path are documented in [`EVENT_PROTOCOL.md`](EVENT_PROTOCOL.md).

## 7. Verification and receipts

For every material tool call a receipt records: `execution_id`, tool, provider, input summary, status,
provider response reference (e.g. GitHub `id`/`html_url`), verification status, duration, timestamp, error.
Read tools are verified by a second read; write tools by re-fetch where the provider allows it. A successful
HTTP status alone is never treated as proof of the business outcome.

## 8. Reliability

Bounded retries with exponential backoff + jitter only for transient network errors; timeouts per tool;
idempotency keys on run creation and gateway calls; cancellation checked between steps; checkpoints after
each step; startup recovery marks interrupted runs FAILED without re-running possibly executed side effects.

## 9. Evaluator

A seeded, isolated `evaluator` organization with clearly labelled local sandbox fixtures where no external
account exists, plus real GitHub scenarios that use the public API. Each scenario shows the original
instruction, generated plan, actual tool invocations, actual results, approval events, verification evidence,
final result, duration and errors. Reset clears only the evaluator tenant's runs/events.
