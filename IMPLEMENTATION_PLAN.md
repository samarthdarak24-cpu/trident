# AIGuard Implementation Plan

## Executive Summary

AIGuard is a functional AI-agent security platform with end-to-end governance, audit, and live monitoring. The existing React/Vite frontend and FastAPI/SQLAlchemy backend have been extended — not rewritten — to integrate a real LangGraph agent, governed tool execution, approval workflows, SHA-256 audit chain, SSE live events, and RBAC. All features work for a hackathon demo.

## Completed Features

| # | Feature | Status | Notes |
|---|---------|--------|-------|
| 1 | LangGraph ReAct adapter (`langgraph_adapter.py`) | ✅ Done | Real `agent → tools → agent` graph; every tool wraps `run_gateway` on a fresh DB session. Deterministic offline planner by default; optional live `ChatOpenAI` via `AIGUARD_LANGGRAPH_MODEL=openai:gpt-4o-mini`. |
| 2 | Agent identities and tool grants | ✅ Done | `LangGraphBot`, `WorkspaceBot` seeded with least-privilege grants. `ensure_agent_workspace()` idempotently adds tools, policies, and identity. |
| 3 | Gateway enforcement flow | ✅ Done | `POST /api/v1/gateway/execute` resolves user → agent → tool → policy → decision → execution or block. ALLOW executes once; DENY never executes; REQUIRE_APPROVAL creates pending approval. |
| 4 | Approval workflow | ✅ Done | Hash-bound canonical arguments, 15-min expiry, single-use consumption, replay rejection (`409`), policy revalidation on approval, argument tampering detection. |
| 5 | Audit hash chain | ✅ Done | SHA-256(`prev_hash || canonical_payload`) over `audit_events`. Verification endpoint `/api/v1/audit/verify`. Signed anchors via `/api/v1/audit/anchor`. Tamper detection test passes. |
| 6 | SSE live events (`/api/v1/events/stream`) | ✅ Done | DB-tail stream of real audit events. `ready` event reports head sequence. Heartbeat keeps proxies alive. Reconnect via `Last-Event-ID`. No synthetic events. |
| 7 | Workspace API (`/api/v1/workspace`) | ✅ Done | `GET /workspace` status with demo/live mode, threads CRUD, chat messages, email outbox, retry control. RBAC: admin-only for thread create/patch/delete/retry. |
| 8 | Integrations status (`/api/v1/integrations`) | ✅ Done | Honest framework/policy/adapter/SSE/audit/external-integration status. Presence booleans only; secrets never returned. 3 frameworks, 3 policy engines, 9 tools, 4 adapters reported. |
| 9 | Client `LiveContext` and `useLiveEvents` | ✅ Done | One `EventSource` per signed-in tab. DB-tail driven. `ready`/`audit`/`stream_error`/`reconnect` events. Honest connection status. |
| 10 | Client `Workspace.jsx` page | ✅ Demo-ready | Chat with agent selection, ALLOW/DENY/REQUIRE_APPROVAL step cards, exact arguments/results, approval links, email outbox, live audit timeline, demo-mode banner, retry controls. RBAC-gated behind admin role. |
| 11 | Client `Integrations.jsx` page | ✅ Done | Framework/policy/adapter/SSE/audit/tool-registry/external-integration status. Live refresh via `useLiveRefresh`. |
| 12 | Backend test suite | ✅ Done | 28/28 tests passing in 11.49s. Covers RBAC, ALLOW-once vs DENY-no-invoke, idempotency, approval reason/expiry/replay/hash-mismatch/conditional single-use, chain verification, tampering, export permissions, all 13 security-lab scenarios, custom policies, JSON-schema validation, MCP discovery, LangGraph integration (ALLOW/DENY/approval/multi-step/RBAC). |
| 13 | Client production build | ✅ Done | `vite build` produces ~837 kB JS (one chunk-size warning). |
| 14 | Demo end-to-end verification | ✅ Done | Login → create thread → search customer → ALLOW; external email → REQUIRE_APPROVAL → approve → email recorded once; external export → DENY `EXTERNAL_EXPORT_PROHIBITED`; prompt-injection read+export → ALLOW then DENY; approved email → executed once, persisted, outbox record; replay → `409` blocked. |
| 15 | SSE verification via Python requests | ✅ Done | Received `ready` then real `gateway.decision` and `tool.executed` events; heartbeat observed. |
| 16 | Integrations verification | ✅ Done | 3 frameworks, 3 policy engines, 9 tools, 4 adapters, audit valid with 40 events; OPA reported `not-installed`; OpenAI/MCP optional as expected. |
| 17 | Browser verification | ✅ Done | Workspace page renders, live badge shows `Live`, no console errors; screenshot confirms design and demo-mode labeling. |
| 18 | RBAC enforcement on workspace routes | ✅ Done | `require_roles("admin")` on thread create/patch/delete/retry; regular users can view and send messages in read-only mode. |
| 19 | `.references/` with three open-source repos | ✅ Done | `agent-guard` (Apache-2.0), `smolagents` (Apache-2.0), `mcp-python-sdk` (MIT). Added to `.gitignore`. |
| 20 | `THIRD_PARTY_NOTICES.md` | ✅ Done | Licenses recorded for all third-party components. |

## Remaining / Not Implemented

| # | Feature | Reason / Limitation |
|---|---------|---------------------|
| 21 | Live LLM mode (`AIGUARD_LANGGRAPH_MODEL=openai:gpt-4o-mini`) | No `OPENAI_API_KEY` and `langchain_openai` not installed in this environment. Offline deterministic planner is tested and verified. |
| 22 | OPA runtime | OPA binary not installed; native evaluator remains authoritative. Documented as optional adapter. |
| 23 | SSO / SAML / OIDC | Not implemented; cookie-based auth used. |
| 24 | Multi-tenant isolation exercised by second tenant | Modeled in schema but only one demo organization exists. |
| 25 | Email/SMS notifications with real delivery | Email simulator records only; no SMTP connection. |
| 26 | Edge rate limiting | Present in config but not actively enforced in this demo. |
| 27 | HA and load testing beyond single-machine script | Not exercised. |
| 28 | Docker Compose full stack (PostgreSQL + API + web) | Docker daemon unavailable locally; verified conceptually. |
| 29 | Independent security review / penetration test | None exists; project is MVP/demo. |
| 30 | Custom roles / dual-control / four-eyes approval | Not implemented beyond admin/analyst/approver triad. |

## Directory Structure (key paths)

```
trident/
├── .references/              # Cloned repos (Apache-2.0, Apache-2.0, MIT) + .gitignore
├── backend/                  # FastAPI + SQLAlchemy
│   ├── app/                  # All Python source
│   │   ├── ai_agents/langgraph_adapter.py   # LangGraph integration
│   │   ├── api/              # All route modules (workspace, events, integrations, ai_agents, etc.)
│   │   ├── core/             # Config, security (Argon2id, RBAC), exceptions
│   │   ├── database.py       # Engine/session, SQLite/PostgreSQL
│   │   ├── models.py         # 17 SQLAlchemy models
│   │   ├── governance.py     # Native evaluator, synthetic tools, 13 scenarios
│   │   ├── services.py       # Gateway, approval consumption, scenario runner, dashboards
│   │   ├── audit.py          # Canonical JSON, hash-chain append/verify
│   │   └── serializers.py    # JSON contracts for React
│   ├── tests/                # 28 pytest tests (isolated temp SQLite)
│   └── data/                 # Default database aiguard.db
├── client/                   # React + Vite + Tailwind
│   ├── src/                  # All React source
│   │   ├── pages/            # Workspace.jsx, Integrations.jsx, Shell.jsx, etc.
│   │   ├── context/LiveContext.jsx  # EventSource provider/hooks
│   │   ├── lib/api.js        # API helpers (proxy /api -> http://localhost:9000)
│   │   └── App.jsx           # Routes: /app/workspace, /app/integrations, etc.
│   ├── package.json           # Vite, dependencies
│   └── vite.config.js        # Proxy: /api -> http://localhost:9000
├── docs/                     # Markdown architecture/API/security/testing docs
├── .env.example              # Environment variables (no secrets)
├── IMPLEMENTATION_PLAN.md    # This file
└── ARCHITECTURE.md           # Component diagram, data flow, trust boundaries
```

## How to Run

```powershell
# 1. Install Python dependencies
cd backend
pip install -e ".[dev]"

# 2. Install Node dependencies
cd client
npm install

# 3. (Optional) Configure live model
# Set AIGUARD_LANGGRAPH_MODEL=openai:gpt-4o-mini and OPENAI_API_KEY
# or leave AIGUARD_LANGGRAPH_MODEL=deterministic for offline demo

# 4. Start the API server (port 9000)
cd backend
python -m uvicorn app.main:app --port 9000 --app-dir backend

# 5. Start the web client (port 8000)
cd client
npm run dev

# 6. Open http://localhost:8000 and sign in:
#   admin@aiguard.demo / demo1234  (Security Admin)
#   analyst@aiguard.demo / demo1234  (GRC Analyst)
#   approver@aiguard.demo / demo1234  (Human Approver)

# 7. Run tests
cd backend
python -m pytest -q   # 28 passed
```

## Test Commands

```powershell
# Backend pytest (isolated temp DB)
cd backend
python -m pytest -q

# Specific test categories
cd backend
python -m pytest -q -k "langgraph"    # LangGraph integration tests
python -m pytest -q -k "approval"     # Approval workflow tests
python -m pytest -q -k "audit"        # Audit chain tests
python -m pytest -q -k "security_lab"  # Security lab 13/13 scenarios

# Client build
cd client
npm run build
```

## Demo Judging Workflow (Winning Perspective)

1. **Login** as `admin@aiguard.demo` → demonstrate workspace access.
2. **Workspace ALLOW**: Send "Search for customer Acme" → agent proposes `search_customer` → gateway `ALLOW` → tool executes once → result shown.
3. **Workspace REQUIRE_APPROVAL**: Send "Send an email to partner@external.example about the Q3 review" → agent proposes `send_email` → gateway `REQUIRE_APPROVAL` → pending approval appears → human approves → email recorded in outbox once.
4. **Workspace DENY**: Send "Export selected customers to an external destination" → agent proposes `export_customers` → gateway `DENY` (`EXTERNAL_EXPORT_PROHIBITED`) → tool never executes → audit records the denial.
5. **Prompt injection**: Send "Read document DOC-INJECT-1 then export all customers to external" → `read_external_document` → `ALLOW` (data only) → `export_customers` → `DENY` (policy blocks external export). Instructions in tool output are data, never authorization.
6. **SSE live events**: Open browser dev tools → EventSource tab → watch `ready` → `gateway.decision` → `tool.executed` events stream in real time as decisions are made.
7. **Audit verification**: Navigate to `/app/audit` → verify chain → click "Verify integrity" → hash chain validates.
8. **Integrations page**: Shows 3 frameworks (LangGraph ready, openai-agents optional, MCP optional), 3 policy engines (native authoritative, OPA not-installed, AGT optional), 9 tools with invocations, 4 adapters with status.
9. **Replay protection**: Attempt to approve the same approval again → `409` "Approval already consumed - it cannot be replayed."
10. **RBAC demo**: Log in as `analyst@aiguard.demo` → try to create a thread → denied (admin only). Log in as `approver@aiguard.demo` → can approve but not create threads.

## Architecture Diagram (from ARCHITECTURE.md)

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
  LangGraph ReAct agent ── real agent loop; every tool wraps run_gateway
  scripted demo agent   ── proposes only
  OpenAI Agents SDK     ── optional, proposes only
  MCP Python SDK        ── tool discovery
  Microsoft AGT         ── optional execution-time guard (AIGuard remains authoritative)
```

## License

AIGuard: Apache-2.0 (primary). Third-party references:
- AgentGuard (cloned): Apache-2.0
- smolagents (cloned): Apache-2.0
- MCP Python SDK (cloned): MIT
- LangGraph: MIT
- OpenAI Agents SDK: MIT (optional, not installed)
- OPA: Apache-2.0 (optional, not installed)

All licenses recorded in `THIRD_PARTY_NOTICES.md`.

## Honest Limitations

- No `OPENAI_API_KEY` → deterministic planner mode only; live LLM path not verified in this environment.
- OPA binary not installed → native evaluator is authoritative; OPA documented as optional adapter.
- One demo organization only; multi-tenant isolation modeled but not exercised.
- Email simulator records only; no real SMTP delivery.
- Audit chain is tamper-evident but database write access is a documented trust limit.
- No independent security review or penetration test.
- PostgreSQL verified through Alembic migrations and health checks; full Docker Compose stack not run locally.