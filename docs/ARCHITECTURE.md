# Architecture

## System shape

```
React console (Vite :8000)
  │  fetch /api/v1 with HttpOnly session cookie
  ▼
FastAPI (:9000)
  ├─ middleware: correlation id, origin check, body-size limit, rate limit, security headers
  ├─ auth: Argon2id, opaque server sessions (SHA-256 hashed), RBAC capability matrix
  ├─ tenant layer: org_id(user) on every platform query; cross-tenant ids → 404
  │
  ├─ Agent runtime (app/agent_runtime)
  │     orchestrator → planner (Gemini / labelled sandbox) → lifecycle → memory → events → recovery
  │
  ├─ Governance gateway (app/services.run_gateway + app/governance)
  │     identity → grants → JSON-Schema → policy → decision → execute once → audit
  │
  ├─ Tool registry (app/tools) — declared schema, permission, risk, timeout, verification
  │     real GitHub REST API · governed synthetic lab tools · optional restricted browser
  │
  └─ Storage: SQLAlchemy 2.x → SQLite (local) / PostgreSQL (deployed)
        34 domain tables; hash-chained audit; durable run_events; usage records
```

## Backend modules

| Path | Responsibility |
|---|---|
| `app/main.py` | App factory, lifespan (seed + evaluator bootstrap + recovery), middleware, error handlers |
| `app/core/config.py` | Env-driven settings (incl. Gemini, encryption, GitHub, limits) |
| `app/core/security.py` | Argon2id, sessions, cookie, legacy RBAC helpers |
| `app/platform_security.py` | Capability matrix, `org_id`/`assert_tenant`, token hashing, Fernet encryption, redaction |
| `app/models.py` | Original 19 tables (governance) |
| `app/models_platform.py` | 17 additive tables (runs, lifecycle, receipts, memory, connectors, evaluation) |
| `app/governance.py` | Deterministic policy evaluator, synthetic tools, scenarios, dispatch + verification hooks |
| `app/services.py` | Gateway, approvals, dashboards, seeding, org bootstrap, evaluator workspace |
| `app/ai_agents/gemini_adapter.py` | Primary LLM: structured JSON plans + factual summaries; status when unconfigured |
| `app/ai_agents/langgraph_adapter.py` | Existing governed ReAct graph (preserved) |
| `app/agent_runtime/` | planner, orchestrator, lifecycle, events, memory, reliability |
| `app/tools/` | registry (GitHub), browser adapter (restricted) |
| `app/observability.py` | OTel-compatible spans + metrics from persisted records |
| `app/webhooks.py` | HMAC signature validation, SSRF-safe URL checks |
| `app/api/` | Auth/accounts, runs, events, connectors, evaluations, admin, plus all original route modules |

## Request flows

### Task execution (`POST /api/v1/runs`)

1. Session → user; capability `run_tasks`; tenant derived from user.
2. `AgentRun` created `CREATED` + `RUN_CREATED` event; idempotency key dedupes.
3. `VALIDATING → PLANNING`: planner calls Gemini (or sandbox), validates every tool/argument against the
   registry, stores the JSON plan + `PLAN_CREATED` event. Risk/approval always derived from the registry.
4. `RUNNING`: for each step the orchestrator calls `run_gateway` (with bounded retry for transient errors only).
5. Gateway decides ALLOW/DENY/REQUIRE_APPROVAL; ALLOW dispatches to the real tool handler once.
6. Results, `ToolCall`, `ToolResult` and `ExecutionReceipt` (with re-fetch verification) are persisted;
   events stream to the console.
7. `VERIFYING → COMPLETED` (or FAILED): factual final answer from observed results, task memory, artifact.

### Approval path

Sensitive steps (high/critical risk) produce `WAITING_FOR_APPROVAL`. The approval binds the canonical argument
hash, policy version, org, request id and expiry. `POST /approvals/{id}/approve|reject` re-checks policy,
consumes single-use, executes/rejects exactly once, then resumes the run through the orchestrator. Replay → 409.

### Live events

`GET /api/v1/events/runs/{id}` tails persisted `run_events` (AG-UI-shaped envelope: `eventId`, `runId`,
`sequence`, `type`, `timestamp`, `data`) with `Last-Event-ID` reconnect, heartbeats and keepalive reconnect.
The original audit stream `GET /api/v1/events/stream` is preserved.

## Data model

See `docs/DATABASE_SCHEMA.md`. Every org-owned table has `organization_id`; new platform code never writes a
hardcoded tenant. Timestamps are ISO-8601 strings.

## Frontend preservation

All original pages, components, styling, polling and the Finexy visual language are preserved. New pages:
registration, forgot/reset password, Agent workspace (`/app/runs`), Evaluator (`/app/evaluator`), Integration
Centre (`/app/connectors`). Navigation is role-aware. No per-page state is authoritative — runs are re-read
from the API and subscribed to over SSE.
