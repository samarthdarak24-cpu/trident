# API REFERENCE

Base URL: `http://localhost:9000/api/v1` · OpenAPI: `http://localhost:9000/api/openapi.json` · Swagger UI:
`http://localhost:9000/api/docs`

All protected calls use the HttpOnly session cookie set by login. Bodies and responses are JSON except the two
SSE endpoints. The app currently exposes **91 OpenAPI paths**.

```json
// error envelope
{ "error": "Human-readable message", "correlation_id": "cor-1a2b3c4d" }
```

Common status codes: `400` validation, `401` not signed in, `403` capability denied, `404` not found **or wrong
tenant**, `409` conflict/replay/invalid state, `410` expired token/approval, `413` body too large, `422` Pydantic
validation, `429` rate limited, `503` optional adapter/key unavailable.

## Capabilities and roles

| Role | Key capabilities |
|---|---|
| `platform_admin` | platform, manage_companies/users, system_health, audit, approve, run_tasks, manage_integrations/agents, evaluate |
| `company_admin` | audit, approve, run_tasks, manage_integrations/agents/team, view_reports/runs |
| `employee` | run_tasks, view_own_runs, request_approval |
| `evaluator` | evaluate, run_tasks, approve, view_runs, audit, manage_integrations |
| `admin` / `analyst` / `approver` | Legacy governance roles preserved for the original console and tests |

The server checks capabilities on every route. Hiding a button in the UI is never the authorization boundary.

---

## Authentication and accounts

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/register` | Create a tenant and its first `company_admin`; bootstraps tools/agent/policies |
| POST | `/auth/login` | Email + password → session cookie |
| POST | `/auth/demo-login` | Seeded legacy role; disabled in production unless explicitly allowed |
| POST | `/auth/evaluator-login` | Sign in to the isolated evaluator tenant using configured credentials |
| POST | `/auth/logout` | Revoke current session and clear cookie |
| GET | `/auth/me` | User plus legacy capability booleans |
| PATCH | `/auth/profile` | Update display name |
| POST | `/auth/password` | Change password (current password required; other sessions remain) |
| POST | `/auth/forgot-password` | Create hashed reset token; non-production response includes the token |
| POST | `/auth/reset-password` | Single-use token + new password; revokes active sessions |
| POST | `/auth/verify-email` | Single-use verification token |
| GET | `/auth/team` | Team members in the caller's tenant (`manage_team`) |
| POST | `/auth/team/invite` | Create 7-day hashed invitation (`manage_team`) |
| POST | `/auth/team/accept` | Accept invitation and create user |
| POST | `/auth/team/create` | Directly create an employee/admin in the same tenant |

`POST /auth/register` body: `email`, `password` (≥8), `display_name`, `company`. It returns the user, organization
and a dev-only email verification token when email delivery is not configured.

## Health and observability

| Method | Path | Purpose |
|---|---|---|
| GET | `/system/health` | Public API/DB/policy probe, counts, tool invocation counters, honest adapter status |
| GET | `/system/ready` | `200 {"ready":true}` or `503`; DB + policy engine only |
| GET | `/system/metrics` | Auth; metrics from persisted records, tenant-scoped except platform admin |

Metrics include task success/failure rates, tool success rate, verification rate, duration, token usage, cost per
task, tool calls and average approval wait. `null` means no data — values are never fabricated.

## Agent runs — the main platform API

| Method | Path | Purpose |
|---|---|---|
| POST | `/runs` | Create and immediately start a governed run (`run_tasks`) |
| GET | `/runs` | List runs; params `limit` (1–200), `state`, `mine` |
| GET | `/runs/{run_id}` | Plan, steps, tool calls, results, receipts, final answer, error, timings |
| GET | `/runs/{run_id}/events` | Persisted AG-UI-shaped event list |
| GET | `/runs/{run_id}/evidence` | Receipts, artifacts and matching hash-chain audit events |
| POST | `/runs/{run_id}/cancel` | Cancel a non-terminal run |
| POST | `/runs/{run_id}/resume` | Reattach to a run left in `RUNNING`/`PLANNING`/`VALIDATING` |

```http
POST /api/v1/runs
{"instruction":"Look up GitHub repository info for octocat/Hello-World and report its star count.",
 "agent":"AIGuardAgent","environment":"production","idempotency_key":"optional-key"}
```

The response includes `state` (`CREATED` → … → `COMPLETED`), `model_mode` (`gemini` or `sandbox`),
`plan.planner`, `steps[]`, `tool_calls[]`, `results[]`, `receipts[]` with `verification_status`, and a factual
`final_answer`. A tool result can be `success`, `blocked` (DENY) or `rejected` (human); all are reported honestly.

## Approvals

| Method | Path | Purpose |
|---|---|---|
| GET | `/approvals` | Tenant-scoped inbox; filters `status`, `agent`, `tool`, `q` |
| GET | `/approvals/{id}` | Enriched detail |
| POST | `/approvals/{id}/approve` | `{"reason":"..."}` (≥3 chars) — executes bound operation once, resumes run |
| POST | `/approvals/{id}/reject` | `{"reason":"..."}` — no execution, resumes run as rejected |

`409` means already consumed, argument mismatch, policy changed or otherwise invalid state; `410` means expired.
Approval of an agent-run step returns the resumed run in `run`.

## Evaluator workspace

| Method | Path | Purpose |
|---|---|---|
| GET | `/evaluations/scenarios` | Guided seeded scenarios (`evaluate`) |
| POST | `/evaluations/scenarios/{key}/run` | Execute one scenario through the real runtime |
| POST | `/evaluations/custom` | Execute a custom instruction (`instruction`, max 4000) |
| GET | `/evaluations/runs` | Evaluation history with live run state and score metadata |
| GET | `/evaluations/evidence/{run_id}` | Rich evidence with explicit LIVE INTEGRATION / SANDBOX EXECUTION / SYNTHETIC TEST TOOL / DISCONNECTED INTEGRATION labels |
| POST | `/evaluations/reset` | Evaluator-only; clear runs/evidence in the evaluator tenant |

Scenario groups: A live AI planning, B public GitHub, C Gmail reading, D email approval, E MCP execution,
F prohibited actions, G prompt injection, H tool failure/recovery.
See [`EVALUATOR_GUIDE.md`](EVALUATOR_GUIDE.md).

## Integration centre

| Method | Path | Purpose |
|---|---|---|
| GET | `/connectors` | Provider catalogue with honest status: `connected`, `available` or `disconnected` |
| POST | `/connectors/connect` | Store encrypted credential (`provider`, `display_name`, `secret`, `auth_type`, `scopes`) |
| POST | `/connectors/{provider}/test` | Live test; only GitHub is testable without external credentials |
| POST | `/connectors/{provider}/disconnect` | Remove secret and mark disconnected |
| GET | `/connectors/registry/tools` | Declared schemas, risk, provider, verification and `synthetic` flag |
| GET | `/connectors/google_workspace/oauth/start` | Returns Google OAuth URL + single-use state (503 if client not configured) |
| GET | `/connectors/google_workspace/oauth/callback?code&state` | Exchanges code, encrypts tokens, registers Gmail tools, runs live test |
| POST | `/connectors/google_workspace/refresh` | Refresh access token from encrypted refresh token |
| POST | `/connectors/google_workspace/revoke` | Revoke at Google and clear local tokens |
| POST | `/connectors/mcp/discover` | Discover allowlisted MCP tools; stores them unapproved |
| GET | `/connectors/mcp/tools` | Discovered/approved MCP tools with risk and permission |
| POST | `/connectors/mcp/tools/{name}/approve` | Admin approval/rejection with explicit risk and permission |
| GET | `/integrations` | SDK/adapter installation status, audit validity, honest secret presence booleans |
| GET | `/providers` | Honest provider status: connected_tested, configured_untested, disconnected, authentication_failure, rate_limit, service_unavailable, sandbox_planner_active |
| POST | `/providers/{provider}/test` | Live provider health test (gemini, github, google_workspace, mcp, browser, slack) |

No credential value is ever returned to the browser. Google Workspace, Slack and MCP remain `disconnected` until
configured.

## Platform administration

| Method | Path | Purpose |
|---|---|---|
| GET | `/admin/companies` | Tenants with member/run/connected-integration counts |
| GET | `/admin/users` | All users (no password hashes) |
| PATCH | `/admin/users/{id}/active?active=true|false` | Enable/disable a user |
| GET | `/admin/health` | Platform counts and Gemini mode |
| GET | `/admin/agents` | Agent definitions and tool allowlists |

All require `platform` capability.

## Events / SSE

| Method | Path | Purpose |
|---|---|---|
| GET | `/events/stream` | Tenant-scoped audit-event tail (`ready`, `audit`, heartbeat, `reconnect`) |
| GET | `/events/runs/{run_id}` | Tenant-scoped run-event tail with AG-UI envelopes |

Reconnect with `Last-Event-ID` or `?last=<sequence>`. The stream tails persisted rows, so it survives worker
restarts and emits nothing that was not stored. Heartbeats keep proxies from closing idle connections; after
30 minutes the server asks the browser to reconnect.

**Protocol accuracy:** the run stream is **AIGuard custom SSE** with an AG-UI-shaped envelope, not AG-UI 1.0
compliant. See [`EVENT_PROTOCOL.md`](EVENT_PROTOCOL.md) for the exact envelope, event types and differences.

## Workspace (preserved LangGraph console)

| Method | Path | Purpose |
|---|---|---|
| GET | `/workspace` | Framework status, mode, agents, tools, counts |
| GET/POST | `/workspace/threads` | List/create a thread (registered agent identity required) |
| GET/PATCH/DELETE | `/workspace/threads/{id}` | Read/rename/delete an owned thread |
| POST | `/workspace/threads/{id}/messages` | Send a task; every tool call crosses the gateway |
| POST | `/workspace/threads/{id}/retry` | Re-run the last user turn without duplicating it |
| GET | `/workspace/emails` | Tenant-scoped simulated outbox; nothing is actually sent |

## Original governance console

These routes are unchanged in contract and documented in detail in [`API.md`](API.md):

`/gateway/*`, `/action-requests`, `/agents`, `/tools`, `/policies`, `/approvals` legacy fields, `/audit/*`,
`/reports/*`, `/security-tests/*`, `/users`, `/notifications`, `/dashboard/*`, `/ai-agents/*`.

Changes relevant to the platform: audit list/get are tenant-scoped, custom policies are scoped to the caller's
organization while core rules remain global, and gateway execution dispatches registered real tools through
`dispatch_tool()` while synthetic tools stay clearly labelled.

## Tenant rules

* `organization_id` comes from the authenticated session, never from the request body.
* Cross-tenant resources return `404`, not `403`.
* Employees see only their own runs; `view_runs` roles can see all runs in their tenant.
* Evaluators cannot read company runs, approvals or audit events.
* Platform admins can read cross-tenant aggregates; ordinary platform endpoints remain tenant-scoped.
