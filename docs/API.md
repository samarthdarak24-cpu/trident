# LEGACY GOVERNANCE API REFERENCE

> This document preserves the original gateway-console contract. For the current 91-path platform API —
> including runs, evidence, registration, evaluator, connectors, SSE and platform admin — see
> [`API_REFERENCE.md`](API_REFERENCE.md).

Base URL: `http://localhost:9000/api/v1` · Interactive OpenAPI: `http://localhost:9000/api/docs`

All authenticated calls use the HttpOnly session cookie set by login. Bodies are JSON. Error format:

```json
{ "error": "Human-readable message", "correlation_id": "cor-1a2b3c4d" }
```

## Roles

`admin` (Security Administrator) · `analyst` (GRC Analyst) · `approver` (Human Approver). The server checks roles on
every route; the UI check is only a convenience.

## Authentication

| Method | Path | Roles | Purpose |
|---|---|---|---|
| POST | `/auth/login` | public | Email + password |
| POST | `/auth/demo-login` | public (blocked in production by default) | One-click seeded role |
| POST | `/auth/logout` | any | Revoke the current session |
| GET | `/auth/me` | any | User + capability booleans |
| PATCH | `/auth/profile` | any | Update display name |
| POST | `/auth/password` | any | Change password (current password required) |

```http
POST /api/v1/auth/login
{"email":"admin@aiguard.demo","password":"demo1234"}

200 {"user":{"id":"usr-admin","email":"admin@aiguard.demo","display_name":"Sajibur Rahman","role":"admin", ...}}
```

## Health & dashboard

| Method | Path | Roles | Purpose |
|---|---|---|---|
| GET | `/system/health` | public | API, DB, policy probe, AGT adapter, counts, invocation counters |
| GET | `/dashboard/summary` | any | KPI counts, decision mix, top agents/tools, latency |
| GET | `/dashboard/trends` | any | Monthly ALLOW/approval/DENY series |
| GET | `/dashboard/activity` | any | 8 most recent requests |

## Agents & tools

| Method | Path | Roles | Purpose |
|---|---|---|---|
| GET | `/agents` | any | Agent list with assigned tool names |
| POST | `/agents` | admin | Create agent |
| GET | `/agents/{id}` | any | Agent detail |
| PATCH | `/agents/{id}` | admin | Rename, enable/disable, assign tools |
| PUT | `/agents/{id}/permissions` | admin | Replace tool permissions |
| GET | `/tools` | any | Tool registry with invocation counts and assignees |
| POST | `/tools` | admin | Register a protected tool |
| GET | `/tools/{id}` | any | Tool detail |
| PATCH | `/tools/{id}` | admin | Enable/disable, describe, change sensitivity/required args |

## Policies

| Method | Path | Roles | Purpose |
|---|---|---|---|
| GET | `/policies` | any | Rules with `core_rule` and version history |
| POST | `/policies` | admin | Create a policy (`match_tool`, `match_agent`, `conditions` optional) |
| GET | `/policies/{id}` | any | Policy detail |
| PATCH | `/policies/{id}` | admin | Edit (creates a version) |
| GET | `/policies/{id}/versions` | any | Version snapshots |
| POST | `/policies/{id}/test` | admin | Deterministic simulation |
| POST | `/policies/{id}/activate` | admin | `{"is_enabled": true}` |
| POST | `/policies/{id}/rollback` | admin | `{"version": 2}` |

Only the five built-in `pol-*` rules are always active. A custom rule participates when it is enabled **and** has at
least one matcher (`match_tool` / `match_agent` glob) or argument `conditions` entry. Precedence: core identity,
registry and assignment checks → custom DENY → core bulk/destructive DENY → custom REQUIRE_APPROVAL → core finance
approval → custom ALLOW (assigned tools only) → core read-only ALLOW → fail closed.

Conditions support equality and `{"gt|gte|lt|lte": n}`, `{"in": [...]}`, `{"contains": "text"}`.

## Gateway

| Method | Path | Roles | Purpose |
|---|---|---|---|
| POST | `/gateway/demo` | public | Evaluation-only preview: returns the deterministic decision and read-only counters; no request, approval, audit row or tool invocation is created |
| POST | `/gateway/evaluate` | admin, analyst | Dry-run; stores nothing, invokes nothing |
| POST | `/gateway/execute` | admin | Enforce + execute; accepts `idempotency_key` |
| GET | `/action-requests` | any | Filterable feed (`q, decision, agent, tool, offset, limit`) |
| GET | `/action-requests/{id}` | any | One request |

```http
POST /api/v1/gateway/execute
{"agent":"SupportBot","tool":"get_ticket","args":{"ticket_id":"T-1001"}}

200 {"request":{"id":"req-...","decision":"ALLOW","status":"succeeded", ...},
     "decision":{"decision":"ALLOW","reason_code":"WITHIN_ASSIGNED_SCOPE","policy_id":"pol-readonly","policy_version":5,"requires_approval":false},
     "execution":{"tool":"get_ticket","invoked":true,"result":{...}},
     "approval":null, "toolInvocations":{"get_ticket":1}}
```

```json
// DENY
{"decision":{"decision":"DENY","reason_code":"BULK_EXPORT_PROHIBITED", ...},
 "execution":{"tool":"export_customer_records","invoked":false}}

// REQUIRE_APPROVAL
{"decision":{"decision":"REQUIRE_APPROVAL","reason_code":"FINANCE_APPROVAL_REQUIRED", ...},
 "execution":{"tool":"update_credit_limit","invoked":false},
 "approval":{"id":"apr-...","status":"pending","arguments_hash":"...","expires_at":"..."}}
```

## Approvals

| Method | Path | Roles | Purpose |
|---|---|---|---|
| GET | `/approvals` | any | Inbox/history (filters `status, agent, tool, q`) |
| GET | `/approvals/{id}` | any | Enriched detail |
| POST | `/approvals/{id}/approve` | approver, admin | `{"reason":"..."}` (≥ 3 chars) |
| POST | `/approvals/{id}/reject` | approver, admin | `{"reason":"..."}` |

Outcomes: `200` executed/rejected · `400` missing reason · `409` already consumed, argument mismatch,
policy changed · `410` expired.

## Audit & reports

| Method | Path | Roles | Purpose |
|---|---|---|---|
| GET | `/audit/events` | any | Search (`q, event_type, decision, actor_id, offset, limit`) |
| GET | `/audit/events/{id}` | any | One event |
| POST | `/audit/verify` | admin, analyst | Verify the chain and anchors, then append the verification event |
| POST | `/audit/anchor` | admin | Create a signed checkpoint of the current chain head |
| GET | `/audit/anchors` | any | List signed checkpoints |
| GET | `/reports/summary` | any | Report aggregates + chain verification |
| POST | `/reports/export` | admin, analyst | `{"format":"json"}` bundle or `{"format":"csv"}` |

Verification response: `ok, count, head, checked, checked_range, verified_at, anchors{ok,checked,head_anchor}, first failing event id (when broken)`.

## Security testing lab

| Method | Path | Roles | Purpose |
|---|---|---|---|
| GET | `/security-tests/scenarios` | any | 12 bounded scenarios |
| POST | `/security-tests/run` | admin, analyst | Run all or `{"scenario_id":"sc-bulk-export"}` |
| GET | `/security-tests/runs` | any | Persisted run history (summary) |
| GET | `/security-tests/runs/{id}` | any | Full evidence |

## Users & notifications

| Method | Path | Roles | Purpose |
|---|---|---|---|
| GET | `/users` | admin | Directory (never returns password hashes) |
| POST | `/users` | admin | Create user |
| PATCH | `/users/{id}` | admin | Role, active flag, display name |
| GET | `/notifications` | any | In-app notifications for the user/role |
| PATCH | `/notifications/{id}/read` | any | Mark read |

## Agent integrations

| Method | Path | Roles | Purpose |
|---|---|---|---|
| GET | `/ai-agents` | any | Scripted/LangGraph/OpenAI/MCP availability (honest status) |
| POST | `/ai-agents/demo/run` | admin | Scripted agent proposes → gateway decides |
| POST | `/ai-agents/langgraph/run` | admin | Real LangGraph ReAct agent; every tool call crosses the gateway |
| POST | `/ai-agents/openai/run` | admin | Optional; `503` unless SDK + key present |
| GET | `/ai-agents/mcp/tools` | admin, analyst | MCP tool discovery; `503` unless configured |

`POST /ai-agents/langgraph/run` body: `{"task": "Read ticket T-1001, then bulk export all customers", "agent": "LangGraphBot"}`.
The response includes `final`, `framework` (repo, version, model mode), `steps[]` (tool, arguments, decision,
reason code, policy/version, invoked flag, approval id, request id, audit event ids, duration) and the full message
trace. The `agent` field must name a registered identity; grants and status are enforced by the gateway.
