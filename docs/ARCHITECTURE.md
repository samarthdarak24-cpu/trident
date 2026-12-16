# AIGuard — System Architecture

## 1. Problem Statement & Core Principle

Autonomous AI agents can search external APIs, read documents, and trigger multi-step workflows. Without an independent enforcement boundary, a compromised prompt, hallucinated argument, or over-privileged tool can leak data or perform unauthorized actions.

AIGuard enforces a strict architectural separation:
> **The AI proposes actions; AIGuard independently enforces whether those actions can execute.**

The LLM never executes a tool directly, never mutates policy or permissions, and never receives raw integration credentials.

---

## 2. System Architecture Diagram

```mermaid
flowchart LR
    UI["React + Vite Console<br/>(aiguard-web-gw5v.onrender.com)"] -->|HTTPS + HttpOnly Cookie / Bearer| API["FastAPI Backend<br/>(aiguard-api-6f3i.onrender.com)"]

    subgraph Backend["FastAPI Governance & Runtime"]
        MW["Middleware<br/>(CORS, Origin, Rate Limit, Correlation ID)"]
        AUTH["Auth & RBAC + Tenant Scoping<br/>(Argon2id, SHA-256 Sessions, org_id)"]
        ORCH["Agent Runtime<br/>(Planner -> Lifecycle -> Events -> Recovery)"]
        PM["Unified Provider Manager<br/>(FREE_ONLY_MODE=true)"]
        GW["Security Gateway (Fail-Closed)<br/>(Schema -> Policy -> Approval -> Execute Once -> Receipt)"]
        AUD["Append-Only Audit Chain<br/>(SHA-256 Hash Chain + HMAC Anchors)"]
    end

    API --> MW --> AUTH --> ORCH
    ORCH --> PM
    ORCH --> GW
    GW --> AUD

    PM -->|Cloud Default| OR["OpenRouter (openrouter/free)"]
    PM -->|Local Optional| OL["Ollama (qwen3.5:4b)<br/>via deploy/ollama_proxy.py + HTTPS Tunnel"]
    PM -->|Optional| GM["Google Gemini"]
    PM -->|No Key / Offline| SB["Labelled Sandbox Planner"]

    GW -->|ALLOW| TOOLS["Tool Registry<br/>(GitHub REST API, MCP, Synthetic Lab, Optional Browser)"]
    GW -->|REQUIRE_APPROVAL| APR["Human Approval Queue<br/>(Exact-Args Hash, Single-Use, TTL)"]
    API --> DB[("PostgreSQL (Render) / SQLite (Dev)")]
```

---

## 3. Component Responsibilities

### Frontend (`client/src/`)
- **Framework:** React 18, Vite 6, Tailwind CSS, React Router, Lucide Icons, Framer Motion.
- **API Client (`client/src/lib/api.js`):** Calls `/api/v1/*` using `credentials: 'include'` plus an in-memory/session Bearer token fallback for cross-site `*.onrender.com` deployments where third-party cookies are blocked.
- **Core Business Pages:** Overview Dashboard (`/app`), AI Agent Runs (`/app/runs`, `/app/runs/:id`), Agent Workspace (`/app/workspace`), Security Gateway (`/app/gateway`), Policies (`/app/policies`), Approvals (`/app/approvals`), Tools & Integrations (`/app/tools`, `/app/integrations`), Audit Logs (`/app/audit`), Security Test Lab (`/app/tests`), Reports (`/app/reports`), Settings & Providers (`/app/settings`, `/app/providers`).
- **Role-Scoped Pages:** Evaluator Workspace (`/app/evaluator`), User & Role Management (`/app/users`) gated by RBAC capabilities.

### Backend (`backend/app/`)
| Module | Responsibility |
|---|---|
| `main.py` | FastAPI app factory, lifespan (DB init, idempotent seed, evaluator bootstrap, run recovery), CORS, security middleware |
| `core/config.py` | Environment-driven configuration (`FREE_ONLY_MODE`, provider timeouts, DB URL, session/cookie settings) |
| `core/security.py` & `platform_security.py` | Argon2id password hashing, SHA-256 hashed opaque session tokens, RBAC capability matrix, `org_id`/`assert_tenant` isolation, Fernet credential encryption |
| `ai_agents/provider_manager.py` | Explicit provider selection (`openrouter`, `ollama`, `gemini`, `sandbox`), free-only enforcement, no silent paid fallback |
| `agent_runtime/` | `orchestrator.py`, `planner.py`, `lifecycle.py`, `events.py`, `memory.py`, `reliability.py` |
| `governance.py` & `services.py` | Deterministic policy evaluator, `run_gateway()`, approval binding/consumption, synthetic tools, Security Test Lab scenarios, audit hash chaining |
| `tools/` | Tool registry, GitHub REST API tools, local MCP client (admin-approved commands only), optional Playwright browser adapter (`ENABLE_BROWSER=false` by default) |
| `api/` | Modular routers for auth, runs, SSE events, gateway, policies, approvals, tools, integrations, providers, audit/reports, evaluations, security tests, and system health |

---

## 4. Agent Planning & Gateway Execution Flow (`POST /api/v1/runs`)

1. **Authentication & Tenant Isolation:** Request resolves session (cookie or Bearer token), checks `run_tasks` capability, and binds `org_id` from the authenticated user.
2. **Run Creation:** `AgentRun` is persisted as `CREATED` with a `RUN_CREATED` event (and idempotency deduplication if provided).
3. **Planning (`VALIDATING -> PLANNING`):** The active provider (`openrouter/free` on Render, or `ollama/qwen3.5:4b` when connected) generates a structured JSON plan. Tool names and arguments are validated against the Tool Registry's JSON schemas.
4. **Gateway Enforcement (`RUNNING`):** Every proposed tool call enters `run_gateway()`:
   - **Identity & Grants:** Checks agent status (`enabled`) and tool status (`is_enabled`).
   - **Policy Evaluation:** Evaluates active core rules and tenant-scoped custom policies. Hard `DENY` rules take precedence over `REQUIRE_APPROVAL`. Fail-closed on unknown tools or evaluator errors.
   - **Decision:**
     - `ALLOW` → Executes the registered tool handler once, generates an `ExecutionReceipt` (with re-fetch verification where applicable), and logs `TOOL_EXECUTED`.
     - `DENY` → Blocks execution before the tool handler runs (`0` side effects), records `GATEWAY_DENIED` and an audit event.
     - `REQUIRE_APPROVAL` → Pauses the run (`waiting_approval`), creates a single-use approval record bound to `SHA-256(tool_name + args)` with a 15-minute TTL.
5. **Approval Resume & Replay Protection:** Approving consumes the approval atomically; replaying a consumed approval returns `409 Conflict`, and modifying arguments invalidates the binding hash. Rejecting prevents tool execution permanently.
6. **Completion (`VERIFYING -> COMPLETED`):** Produces a factual final answer grounded in observed tool outputs and streams all events via AIGuard custom SSE (`/api/v1/events/stream`).

---

## 5. Audit Integrity & Multi-Tenancy

- **Audit Chain:** Every governance decision, login, policy change, and approval action appends an `AuditEvent` containing `prev_hash` and `event_hash` (SHA-256). `POST /api/v1/audit/verify` walks the chain and verifies integrity (`ok: true`), optionally checking HMAC-signed `AnchorRecord` checkpoints. *(Note: Internal hash chaining + HMAC anchors are implemented; external WORM/blockchain timestamping is a planned production enhancement.)*
- **Tenant Isolation:** All tenant-owned tables (`agents`, `policies`, `tools`, `agent_runs`, `approvals`, `audit_events`, `workspace_threads`, `connectors`) scope queries by `org_id`. Cross-tenant IDs return `404` or `403`.

---

## 6. Local vs. Deployed Infrastructure & Limitations

| Layer | Local Development | Live Deployment (Render) |
|---|---|---|
| **Frontend** | Vite dev server (`http://localhost:8000`) | Render Static Site (`https://aiguard-web-gw5v.onrender.com`) |
| **Backend** | Uvicorn (`http://127.0.0.1:9000`) | Render Docker Web Service (`https://aiguard-api-6f3i.onrender.com`) |
| **Database** | SQLite (`backend/data/aiguard.db`) | Render Managed PostgreSQL (`psycopg`) |
| **AI Provider** | Ollama (`qwen3.5:4b`) or OpenRouter | OpenRouter (`openrouter/free`) 24/7 default; local Ollama optional via `deploy/ollama_proxy.py` + HTTPS tunnel |

### Known Limitations & Planned Improvements
- **Local Ollama Availability:** Remote Ollama inference from Render depends on the developer's local machine, `deploy/ollama_proxy.py`, and temporary `localhost.run` tunnel remaining online.
- **External Credentials:** Gmail OAuth, Resend email, and SMTP require external credentials and remain `disconnected` until configured; Slack connector is not implemented.
- **AG-UI Protocol:** Event streaming uses AIGuard custom SSE (AG-UI-shaped, not full AG-UI 1.0 compliant).
- **Render Free-Tier Limits:** Free-tier PostgreSQL instances have a 90-day expiry/storage limit, and free web services spin down after inactivity (causing occasional cold-start latency).
