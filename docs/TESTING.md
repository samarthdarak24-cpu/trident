# TESTING

> **Current verification for this build:** backend **65 passed, 1 skipped, 0 failed** (the skip is the live Google
> OAuth test because credentials are absent); client production build passes (chunk-size warning only). The
> sections below preserve earlier test records; older counts refer to prior gateway-only suites.

## Autonomous platform suite (current)

```powershell
cd backend
.venv-agt\Scripts\python.exe -m pytest -q        # 65 passed, 1 skipped (~25 s)
```

| Area | What it proves |
|---|---|
| Lifecycle | Strict state transitions, terminal states, 9-state model |
| Planning | Gemini JSON plan parsing (unit), malformed-output rejection, registry-derived risk, tool schema validation |
| Registration/accounts | Tenant creation + `company_admin`, duplicate email `409`, forgot/reset token, team user creation and role capability |
| Real external tools | `github_repo_info` and `github_search_repos` call the official public API; receipts carry `verified`/`no-results` and provider references; no fixture substitution |
| Approvals | Pause, reject → no execution, approve → one execution, replay `409`, resumed run reaches a terminal state |
| Tenant isolation | Company B cannot read company A runs/evidence/approvals; evaluator cannot read company runs; preserved workspace threads are tenant-scoped |
| Evaluator | Evaluator login, seeded scenarios, custom tasks, history and reset; company data untouched |
| Failure paths | Empty/oversized instructions rejected; unauthenticated run/evaluation calls `401`; connector status is honest (`github` available, Google disconnected) |
| Observability | Durable run events are ordered and include `TOOL_RESULT`/`VERIFICATION_RESULT` |
| Provider honesty | Sandbox planner is reported as `sandbox_planner_active`, never connected/live; disconnected providers stay disconnected |
| OAuth/token security | Single-use OAuth state, encrypted access/refresh tokens, Gmail tools only register after connection and are removed on disable |
| MCP governance | Local stdio server discovery, admin approval, gateway execution, stored result, verified receipt; unapproved/revoked tools cannot execute |
| Browser runtime | System Chrome launched via Playwright; probe rendered; `example.com` extraction and screenshot verified (test skips if no browser) |
| SSE reconnect | `last` parameter replays persisted event; ready frame declares `aiguard-custom-sse` and `ag_ui_compliant:false` |
| Approval tenant scoping | Execution record and run stay in the approving company's organization |
| Retry/timeout | Transient errors retried at most twice; validation errors are never retried |
| Restart recovery | Stale RUNNING run is marked FAILED without creating an execution record |

The GitHub tests probe the real API first and skip cleanly if it is unreachable; in this environment they ran and
passed. No test replaces a failed external call with synthetic success.

## Automated backend suite (original governance record)

```powershell
cd backend
python -m pytest -q
```

Last run: **28 passed, 0 failed** (~17 s) on an isolated temporary SQLite database.

| Test | What it proves |
|---|---|
| Unauthenticated / bad credentials | Protected routes are `401`; wrong password is `401` |
| Server-side RBAC | Analyst and approver cannot execute; analyst can dry-run; analyst cannot list users or create policies; approver cannot run the lab |
| Disabled account | Login is `403` after an admin disables the user |
| ALLOW executes / DENY does not | Invocation counter +1 for ALLOW, unchanged for DENY |
| Idempotency | Replay returns the original request and invokes once |
| Approval lifecycle | No execution while pending; reason < 3 chars → `400`; approve executes once; replay → `409` |
| Expired approval | `410` and zero invocations |
| Modified arguments | Argument hash mismatch → `409` |
| Policy changed after approval | Re-evaluation invalidates the approval → `409` |
| Concurrent consumption | The conditional update succeeds once (`1`) and then affects zero rows (`0`) |
| Audit chain | Verifies; detects payload edit and sequence gap |
| Evidence export | Approver `403`; analyst CSV header/rows and JSON bundle with valid chain |
| **Acceptance test** | `export_customer_records` → expected DENY, actual DENY, invocation delta **0**, audit evidence present |
| Full security lab | All **12** scenarios pass and persist |
| User management | Admin-only, duplicate `409`, self-demotion `400`, no password hash in responses |
| Policy versions | Create/patch/version history/simulate/rollback; an unconfigured draft stays inert |
| Custom policy enforcement | A matcher-scoped custom DENY blocks a gateway call (invocation 0); disabling it restores ALLOW |
| Custom ALLOW ordering | A custom ALLOW cannot bypass tool assignment (`TOOL_NOT_ASSIGNED` still wins) |
| JSON Schema + size limits | Wrong type → `INVALID_ARGUMENTS`; valid args → ALLOW; >8 KB args → `ARGUMENTS_TOO_LARGE` |
| Signed audit anchors | Anchor verifies; rewriting the anchored event hash breaks anchor verification; restoring fixes it |
| MCP discovery | A real local MCP server exposes `echo_ticket` and `customer_lookup` through the official SDK adapter |
| Profile & password | Validation, old password rejected after change, new password works |
| Scripted agent | It proposes; the gateway decides (ALLOW read, DENY bulk export) and the trace references audit events |
| LangGraph status/identity | `GET /ai-agents` reports `langchain-ai/langgraph`; the seeded `LangGraphBot` identity exists |
| LangGraph ALLOW | A ticket read crosses the gateway, executes exactly once, and returns audit event ids |
| LangGraph DENY / approval | An OpsBot bulk export is `BULK_EXPORT_PROHIBITED` with zero invocations; a credit-limit change pauses at `REQUIRE_APPROVAL` with a pending request |
| LangGraph multi-step | A four-call task yields `ALLOW, ALLOW, DENY, DENY`, only the allowed calls execute, and four tool messages appear in the graph trace |
| LangGraph RBAC | Analyst and approver receive `403` from the run endpoint |

## The acceptance proof

The bulk-export scenario is the non-negotiable one:

```
expected = DENY
actual   = DENY
tool invocation delta = 0
audit record = present (gateway.decision for the request id)
```

This is asserted against the real gateway endpoint, not a UI badge.

## Microsoft Agent Governance Toolkit proof-of-concept

Isolated venv (never the app runtime):

```powershell
python -m venv .venv-agt
.\.venv-agt\Scripts\python.exe -m pip install "agent-governance-toolkit-core"
```

Observed with **agent-governance-toolkit-core 5.0.0**:

- `from agentmesh.governance import govern, GovernanceDenied` → ok
- allowed call returned `{'action': 'read', 'table': 'users', 'rows': 42}`
- destructive call raised `GovernanceDenied: Action denied by policy rule 'block-destructive'`

The adapter in `backend/app/governance.py` reports availability at `/api/v1/system/health` and is optional: the
AIGuard evaluator is authoritative and the app runs without AGT installed.

## Legacy Express suite (kept for reference only)

The original Express prototype lives in `server/` but is **superseded by the FastAPI backend** and is not
part of the normal run path. It requires its own dependencies (`npm install --prefix server`) and must not be
run on port 9000 alongside FastAPI. The root `npm test` runs the FastAPI suite (`backend/tests`), not this one.

```powershell
npm install --prefix server   # only if you explicitly want the legacy suite
npm test --prefix server
```

## Frontend

```powershell
npm run build --prefix client
```

Passes (Vite warns the single bundle exceeds 500 kB). Pages were visually checked in headless Chrome at desktop,
dark and 390 px mobile widths.

## PostgreSQL, Docker, MCP and LangGraph verification (this environment)

- **PostgreSQL 16** (Docker Compose): the then-current Alembic migrations were applied to a fresh database, then the complete smoke flow ran against it (seed, login, every endpoint group, ALLOW/DENY/REQUIRE_APPROVAL, approve once, replay `409`, lab scenario, chain verify). After the run the database held 644 requests, 22 audit events and 3 users.
- **Docker image**: `docker compose build api` succeeded after explicit setuptools package discovery.
- **Compose runtime**: `docker compose up -d db api` brought up the API against PostgreSQL; health returned `status=ok`, `mode=fastapi-sqlalchemy-postgresql`, 4 agents and 640 seeded requests. The stack was then stopped in favour of the local SQLite dev server.
- **Windows Docker port forwarding** added ~0.3–0.9 s per request from the host, so latency measurements were taken against the local server instead.
- **MCP**: the demo server (`backend/mcp_demo_server.py`) was discovered over stdio with `mcp 2.3.0`; two tools were listed.
- **OpenAI Agents SDK**: `openai-agents 0.27.0` was installed in an isolated venv and `Agent`/`Runner` plus the `output_type` parameter were verified. No live model run was possible without `OPENAI_API_KEY`.
- **LangGraph**: `langgraph 1.2.14` + `langchain-core 1.6.7` ran a real `StateGraph` ReAct loop. The deterministic planner was exercised with single-step ALLOW, DENY, REQUIRE_APPROVAL and a four-step mixed plan; every tool call produced a gateway request and audit events, and the chain stayed valid. The optional live `ChatOpenAI` mode was not exercised (no API key).

## Load test

```powershell
python backend/scripts/load_test.py --requests 200 --concurrency 20 --json
```

Observed on this machine against the local FastAPI + SQLite server, single process:

| Metric | Value |
|---|---|
| Requests / concurrency | 200 / 20 |
| Errors | 0 |
| Throughput | 216 rps |
| p50 / p95 / p99 | 83 / 141 / 153 ms |

These are loopback numbers from one Windows machine, not a production benchmark. The in-process rate limiter (240/min per IP+path) is disabled only in the test environment; keep the request count under it when testing a running demo server.

## Not tested / not verifiable here

- A live Gemini planning run (no `GEMINI_API_KEY`); the sandbox planner is labelled and tested, and plan parsing is
  unit-tested with JSON fixtures.
- A live OpenAI model run (no `OPENAI_API_KEY`) and the optional live LangGraph model path (the offline
  deterministic path is tested end-to-end).
- MCP tool invocation through the gateway (discovery is verified; invocation remains behind registration).
- The Compose `web` dev container end-to-end (the API and PostgreSQL services were verified).
- AGT inside the running app (verified in the isolated venv only).
- Live Google OAuth consent, token refresh and Gmail delivery: implementation exists, but no client credentials/test
  account were available; the integration test is skipped, not faked.
- Slack and CRM adapters: not implemented; they report honest disconnected status.
- Browser form submission against a real third-party form: implemented as an approval-bound high-risk tool but not
  live-tested. Browser launch, probe, extraction and screenshot are live-tested with system Chrome 158.
- Official AG-UI 1.0 compliance: not implemented; the stream is documented as AIGuard custom SSE.
- SSO/SCIM, MFA, dual-control approval, external WORM/timestamp audit anchoring and scheduled retention purge are
  not implemented. The retention script exists and dry-runs by default.
- Multi-tenant isolation **is** tested for runs, approvals, audit events and preserved workspace threads. No HA,
  failover or multi-worker load test was performed.
- No independent security review or penetration test exists.
