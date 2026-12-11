# ARCHITECTURE

## System shape

```
Existing React frontend (Vite :8000)
        │  fetch /api/v1  (HttpOnly session cookie)
        ▼
FastAPI application (:9000)  ──  RBAC + organization scoping + rate limit + origin checks
        │
        ▼
AIGuard gateway  ──►  deterministic governance engine (fail closed)
        │                  ├─ ALLOW            ──► protected tool executes once
        │                  ├─ DENY             ──► tool never executes
        │                  └─ REQUIRE_APPROVAL ──► approval (hash, expiry, single use)
        │                                             └─ human decision ──► re-evaluate ──► execute once
        ▼
Audit hash chain (SHA-256 previous_hash ‖ canonical payload)
        │
        ▼
SQLAlchemy 2.x ── SQLite (local) / PostgreSQL (deployed)

Agent integrations:
  scripted demo agent  ── proposes only
  OpenAI Agents SDK    ── optional, proposes only
  MCP Python SDK       ── tool discovery
  Microsoft AGT        ── optional execution-time guard (AIGuard remains authoritative)
```

## Backend modules

| Path | Responsibility |
|---|---|
| `backend/app/main.py` | FastAPI app, lifespan (init + seed), CORS, correlation IDs, origin/size checks, rate limit, error handlers |
| `app/core/config.py` | Environment settings |
| `app/core/security.py` | Argon2id, opaque sessions, cookie, RBAC dependencies, capabilities |
| `app/core/exceptions.py` | Typed API errors |
| `app/database.py` | Engine/session, SQLite pragmas, `init_db` |
| `app/models.py` | 17 relational models |
| `app/governance.py` | Native deterministic evaluator, synthetic tools, scenarios, AGT adapter |
| `app/services.py` | Gateway, approval consumption, scenario runner, dashboards/reports, seeding |
| `app/audit.py` | Canonical JSON, hash-chain append/verify |
| `app/serializers.py` | JSON contracts consumed by the React pages |
| `app/ai_agents/` | Scripted agent, OpenAI adapter, MCP adapter |
| `app/api/` | Auth, health, dashboard, registry, policies, gateway, approvals, audit/reports, testing lab, users/notifications, AI agents |

## Enforcement flow (`POST /api/v1/gateway/execute`)

1. Session cookie resolved to an active user (admin role required for execute).
2. Agent resolved by name/id and checked for `active` status.
3. Tool resolved in the registry; required arguments and basic types validated.
4. Agent→tool permissions checked.
5. The core policy rules and any enabled, matcher-scoped custom rules are evaluated in documented precedence
   (custom DENY → core prohibitions → custom approval → finance approval → custom ALLOW → read-only ALLOW); anything
   unmatched is DENY. Optional per-tool JSON Schema validation runs before policy matching.
6. `ActionRequest` is persisted with decision, reason code, policy id and **policy version**.
7. ALLOW → protected function runs once, `ExecutionRecord` written. DENY → no execution row. REQUIRE_APPROVAL →
   `Approval` created with a canonical-arguments SHA-256 hash and expiry; the tool is not called.
8. `gateway.decision` (and `tool.executed` when applicable) are appended to the audit chain.
9. Response reports the actual status; the client can never submit a decision.

## Approval integrity

- Bound to organization, request, agent, tool, canonical argument hash, policy version and destination.
- 15-minute default expiry; expired approvals return `410` and never execute.
- Consumption is a conditional `UPDATE ... WHERE status='pending'`; the second update affects 0 rows → `409`.
- Policy is re-evaluated before execution; if it no longer requires approval the approval is `invalidated`.
- Modified arguments fail the hash comparison → `409`.
- Rejections are terminal.
- The audit head can be checkpointed as an HMAC-signed anchor, detecting truncation or a full chain rewrite.

## Data model (17 tables)

`organizations`, `users`, `sessions`, `agents`, `agent_tool_permissions`, `tool_definitions`, `policies`,
`policy_versions`, `action_requests`, `approvals`, `execution_records`, `audit_events`, `audit_anchors`,
`security_test_runs`, `security_test_results`, `integration_configurations`, `notifications`.

All organization-owned rows carry `organization_id`. Timestamps are ISO-8601 strings so the React client
receives exactly the format it already renders.

## Frontend preservation

No page, component or style was replaced. The Vite dev server proxies `/api` to port 9000, so the FastAPI
backend serves the existing client unchanged. Types remain JavaScript because the instruction was to preserve
the existing frontend, not to migrate it.

## Ports

- Web: **8000**
- API: **9000**
- Port **5173** is never used or touched by this project.
