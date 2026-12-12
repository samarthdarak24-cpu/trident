# AIGuard — AI Agent Security & Governance Gateway

AIGuard sits between AI agents and protected tools. Every call is authenticated, validated and evaluated by a
deterministic policy engine before anything runs: **ALLOW** executes once, **DENY** never executes,
**REQUIRE_APPROVAL** waits for a bound, expiring, single-use human decision. Every step lands in a SHA-256
hash-chained audit log. The React console (Finexy visual language: coral, charcoal, pill nav, dark mode) is the
existing frontend, preserved and served unchanged.

> **Honest scope:** this is a demo/MVP, not a certified product. Data is synthetic and labelled. No customer logos,
> certifications, uptime figures, benchmarks or prices are claimed. See [Limitations](#limitations-honest).

## Architecture

```
React console (Vite :8000) ──► FastAPI (:9000) ──► gateway ──► deterministic governance engine
                                     │                        ├─ ALLOW → tool executes once
                                     │                        ├─ DENY  → tool never runs
                                     │                        └─ REQUIRE_APPROVAL → human decision
                                     ├─ Argon2id + server-side sessions + RBAC
                                     ├─ SQLAlchemy → SQLite (local) / PostgreSQL (deployed)
                                     └─ audit hash chain + verification + JSON/CSV export
Agent integrations: scripted agent · optional OpenAI Agents SDK · MCP discovery · optional Microsoft AGT adapter
```

The legacy Express implementation in `server/` is kept for reference. Do not run it on port 9000 at the same time
as FastAPI.

All console pages auto-refresh their data every 5 seconds via the shared `useLoad` polling hook (pass `refreshMs = 0` to opt out). The Agents page also shows a "Best agent" stat card and an agent ranking ordered by allowed calls.

## Quick start (FastAPI backend)

```powershell
# 1. dependencies (Python 3.11+; Node 18+ for the client)
pip install -e "backend[dev]"
npm install --prefix client

# 2. API on :9000 (SQLite is created and seeded automatically)
python -m uvicorn app.main:app --port 9000 --app-dir backend

# 3. web on :8000 (separate terminal)
npm run dev --prefix client
```

Open **http://localhost:8000** · API docs **http://localhost:9000/api/docs** · health
**http://localhost:9000/api/v1/system/health**.

Alternative single-command API start from `backend/`: `python -m uvicorn app.main:app --port 9000`.

**Demo accounts** (seeded, password `demo1234`): `admin@aiguard.demo` (Security Admin) ·
`analyst@aiguard.demo` (GRC Analyst) · `approver@aiguard.demo` (Human Approver). Demo login is disabled when
`AIGUARD_ENV=production` unless `ALLOW_DEMO_LOGIN=true`.

## Pages

Public: `/`, `/how-it-works`, `/platform`, `/roles`, `/pricing`, `/faq`, `/login`.
Console: `/app` Overview · Gateway · Agents · Tools · Policies · Approvals · Tests · Audit · Reports · Users ·
Settings · Help.

## The five-minute proof

1. Gateway → **Safe ticket read** → ALLOW; the protected-tool counter increments.
2. Gateway → **Bulk customer export** → DENY; the counter does **not** move.
3. Gateway → **Credit-limit change** → REQUIRE_APPROVAL; nothing executes.
4. Approvals → approve with a reason → executes once; approve again → `409`; expired → `410`.
5. Test Lab → run all 12 scenarios; Audit → verify chain → export evidence.

## Tests

```powershell
cd backend; python -m pytest -q        # 23 passed
npm test --prefix server              # legacy Express suite: 14 passed
npm run build --prefix client         # production build
```

The FastAPI suite covers RBAC, ALLOW-once vs DENY-no-invoke, idempotency, approval reason/expiry/replay/hash
mismatch/policy revalidation, conditional single-use consumption, chain verification and tampering, export
permissions, the bulk-export acceptance proof (DENY, zero invocations, audit record), all 12 lab scenarios,
users, policy versioning, profile/password change, the scripted agent, custom-policy enforcement, JSON Schema
argument validation, argument size limits, signed audit anchors and live MCP tool discovery.

## Documentation

- [`docs/EXISTING_PROJECT_AUDIT.md`](docs/EXISTING_PROJECT_AUDIT.md) — what was found before the change
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · [`docs/API.md`](docs/API.md)
- [`docs/SECURITY.md`](docs/SECURITY.md) · [`docs/TESTING.md`](docs/TESTING.md)
- [`PLAN.md`](PLAN.md) — task-by-task status
  - [`docs/FINAL_REPORT.md`](docs/FINAL_REPORT.md) — consolidated delivery report: implemented vs remaining, commands, URLs, credentials, test results

## Repository layout

```
client/    React 18 + Vite + Tailwind console (preserved)
backend/   FastAPI app, SQLAlchemy models, migrations, pytest suite, Dockerfile
server/    legacy Express implementation (reference)
docs/      architecture, API, security, testing and audit documents
docker-compose.yml   PostgreSQL + API + web (Docker daemon required)
```

## Ports

Web **8000** · API **9000**. Port **5173** belongs to another project and is never used or touched here.

## Limitations (honest)

- Synthetic protected tools; no external system is connected.
- One demo organization. Multi-tenant isolation is modelled in the schema but not exercised by a second tenant.
- No SSO/MFA/SCIM, custom roles or dual-control approvals; password change does not revoke other sessions.
- The audit chain is tamper-evident and has signed local anchors, but the anchor head is not yet shipped to an
  external WORM/timestamp service, so third-party immutability is still a production step.
- Argument validation uses per-tool JSON Schema when configured, plus built-in checks and an 8 KB argument cap.
- Microsoft AGT is an optional adapter verified in an isolated venv; AIGuard's evaluator is authoritative.
  The OpenAI Agents SDK imports were verified in an isolated venv, but no live model run was possible without an
  API key. MCP discovery was verified against a real local MCP server; MCP invocation stays behind the gateway.
- PostgreSQL and the API Docker image were verified here; the full three-service Compose stack (including the
  web dev container) was not run end-to-end.
- No independent security review or penetration test exists. Do not claim one.
- Port 9000 was occupied by another project's MinIO container, which was stopped to honour the required port.
