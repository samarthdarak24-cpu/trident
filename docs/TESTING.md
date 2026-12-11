# TESTING

## Automated backend suite (FastAPI)

```powershell
cd backend
python -m pytest -q
```

Last run: **23 passed, 0 failed** (~14 s) on an isolated temporary SQLite database.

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

## Legacy Express suite (kept for reference)

```powershell
npm test --prefix server
```

**14 passed, 0 failed.** The FastAPI backend supersedes it on port 9000, but the old suite still documents the
original contract.

## Frontend

```powershell
npm run build --prefix client
```

Passes (Vite warns the single bundle exceeds 500 kB). Pages were visually checked in headless Chrome at desktop,
dark and 390 px mobile widths.

## PostgreSQL, Docker and MCP verification (this environment)

- **PostgreSQL 16** (Docker Compose): both Alembic migrations applied to a fresh database, then the complete smoke flow ran against it (seed, login, every endpoint group, ALLOW/DENY/REQUIRE_APPROVAL, approve once, replay `409`, lab scenario, chain verify). After the run the database held 644 requests, 22 audit events and 3 users.
- **Docker image**: `docker compose build api` succeeded after explicit setuptools package discovery.
- **Compose runtime**: `docker compose up -d db api` brought up the API against PostgreSQL; health returned `status=ok`, `mode=fastapi-sqlalchemy-postgresql`, 4 agents and 640 seeded requests. The stack was then stopped in favour of the local SQLite dev server.
- **Windows Docker port forwarding** added ~0.3–0.9 s per request from the host, so latency measurements were taken against the local server instead.
- **MCP**: the demo server (`backend/mcp_demo_server.py`) was discovered over stdio with `mcp 2.3.0`; two tools were listed.
- **OpenAI Agents SDK**: `openai-agents 0.27.0` was installed in an isolated venv and `Agent`/`Runner` plus the `output_type` parameter were verified. No live model run was possible without `OPENAI_API_KEY`.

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

- A live OpenAI model run (no API key).
- MCP tool invocation through the gateway (discovery is verified; invocation remains behind registration).
- The Compose `web` dev container end-to-end (the API and PostgreSQL services were verified).
- AGT inside the running app (verified in the isolated venv only).
- Multi-tenant isolation, SSO/SCIM, dual-control approval and external audit anchoring (not implemented).
