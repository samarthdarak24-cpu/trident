# AIGuard Feature Inventory and Navigation Report

## Executive Summary
This document inventoryes every actual frontend route, backend API endpoint, database model, tool, integration, provider, and workflow in the AIGuard project. It documents which pages are retained in main navigation, which are hidden under Settings or administrator-only sections, and which are deprecated or removed.

---

## Navigation Structure

### Primary (Main Business) Navigation — Retained

| Feature | Route | Purpose | User Roles | Backend Endpoints | HTTP Methods |
|---|---|---|---|---|---|
| **Dashboard** | `/app` | Overview of security posture, live audit stream, pending approvals, and key metrics | All authenticated users | `GET /api/v1/system/health`, `GET /api/v1/dashboard/summary`, `GET /api/v1/dashboard/trends` | GET |
| **AI Agent Runs** | `/app/runs` | View and manage agent execution threads, send messages, retry runs, view history | All authenticated users | `GET /api/v1/workspace/threads`, `POST /api/v1/workspace/threads`, `GET /api/v1/workspace/threads/{id}`, `POST /api/v1/workspace/threads/{id}/messages`, `POST /api/v1/workspace/threads/{id}/retry` | GET, POST |
| **Security Gateway** | `/app/gateway` | Test tool execution against policies, observe ALLOW/DENY/REQUIRE_APPROVAL decisions | All authenticated users | `GET /api/v1/gateway/execute`, `POST /api/v1/gateway/execute` | GET, POST |
| **Policies** | `/app/policies` | View, create, manage security policies with policy matcher rules | All authenticated users (view); admin for CRUD | `GET /api/v1/policies`, `POST /api/v1/policies`, `PATCH /api/v1/policies/{id}`, `DELETE /api/v1/policies/{id}` | GET, POST, PATCH, DELETE |
| **Approvals** | `/app/approvals` | View pending approvals, approve/reject gateway decisions, manage approval workflow | All authenticated users; admin for full CRUD | `GET /api/v1/approvals`, `POST /api/v1/approvals`, `PATCH /api/v1/approvals/{id}` | GET, POST, PATCH |
| **Tools & Integrations** | `/app/tools` | View tool registry, synthetic tool definitions, integration status | All authenticated users | `GET /api/v1/tools`, `GET /api/v1/integrations` | GET |
| **Audit Logs** | `/app/audit` | View audit event chain, verify integrity, browse audit anchors | All authenticated users | `GET /api/v1/events/stream` (SSE), `GET /api/v1/audit/verify`, `GET /api/v1/audit/anchor` | GET |
| **Security Test Lab** | `/app/tests` | Run 13 standardized security test scenarios; verify gateway behavior | All authenticated users (view); admin for execution | `GET /api/v1/security-test`, various scenario-specific endpoints | GET |

> **Note**: For evaluator role, `/app/tests` navigates to `/app/evaluator` (see Sidebar `evaluator` mapping).

### Secondary Navigation — Hidden/Relocated

| Feature | Route | Purpose | User Roles | Reason for Relocation |
|---|---|---|---|---|
| **Agent Workspace** | `/app/workspace` | Interactive agent chat with ALLOW/DENY/REQUIRE_APPROVAL step cards; tool execution, approval links, email outbox, retry controls | All authenticated users; admin for thread CRUD | Hidden from primary nav; accessible via **More** → **Agent Workspace**. Full functionality preserved behind admin role for thread management. |
| **Reports** | `/app/reports` (also in MORE) | Export audit data, view platform metrics, generated reports | All authenticated users | Retained in **More** section; accessible to all roles. |
| **Agent Registry** | `/app/agents` (also in MORE) | View and manage agent identities, permissions, and tool grants | All authenticated users | Retained in **More** section; view-accessible by all, CRUD limited to admin. |
| **AI Providers** | `/app/providers` | View provider configuration, status, free-tier confirmation; select governed provider/model | Admin/Platform admin only | Moved to **More** → **AI Providers** section; administrator-only. |
| **Integration Centre** | `/app/connectors` | View external integration status (MCP, Gmail, Google OAuth, GitHub) | Admin/Platform admin only | Administrator-only section; contains secrets and external credentials. |
| **Integration Overview** | `/app/integrations` | Framework/policy/adapter/SSE/audit/tool-registry status overview | All authenticated users | Retained in **More** section; read-only for all roles. |
| **Users & Roles** | `/app/users` | User management, role assignment, self-demotion guard, team creation | Platform admin only | Administrator-only section; RBAC management. |
| **Settings** | `/app/settings` | Application settings, dark mode, environment configuration (visible in header) | All authenticated users | Header button accessible to all roles; contains personal and system settings. |

### Deprecated / Removed

| Feature | Route | Reason |
|---|---|---|
| **Duplicate top pills** | Old `/app/` top navigation bar | Removed duplicate dashboard/pills; consolidated into sidebar. Now deprecated and removed from Shell top bar. |
| **Evaluator-specific clutter in business nav** | Original evaluator path in primary links | Moved to sidebar `evaluator` mapping; `/app/tests` → `/app/evaluator` for evaluator role only. |
| **Development-only debug paths** | Any debug/health-dev routes | Removed or hidden; not part of public surface. |

---

## Backend API Endpoints Inventory

### Auth & Session

| Endpoint | Method | Purpose | Roles | Auth |
|---|---|---|---|---|
| `/api/v1/auth/login` | POST | Standard login with email/password | All | Credentials |
| `/api/v1/auth/demo-login` | POST | Demo login with role selection (dev only) | All | `ALLOW_DEMO_LOGIN` must be true |
| `/api/v1/auth/evaluator-login` | POST | Sign in to evaluator workspace (env-configured) | All | Env-configured credentials |
| `/api/v1/auth/logout` | POST | Revoke session and logout | All | Session cookie |
| `/api/v1/auth/logout-all` | POST | Revoke all sessions for user | All | Session cookie |
| `/api/v1/auth/me` | GET | Current user profile and capabilities | All | Session cookie |
| `/api/v1/auth/profile` | PATCH | Update display name | All | Session cookie |
| `/api/v1/auth/password` | POST | Change password | All | Session cookie |

### Workspace & Agent Runs

| Endpoint | Method | Purpose | Roles | Auth |
|---|---|---|---|---|
| `/api/v1/workspace` | GET | Workspace status: framework, engine, provider, model, demo mode, agents, tools, threads, pending approvals, SSE | All | Session cookie |
| `/api/v1/workspace/threads` | GET | List threads for user's organization | All | Session cookie |
| `/api/v1/workspace/threads` | POST | Create new thread (requires `run_tasks` capability) | All with capability | Session cookie |
| `/api/v1/workspace/threads/{thread_id}` | GET | Get thread with messages | All (own threads); admin can access any | Session cookie |
| `/api/v1/workspace/threads/{thread_id}` | PATCH | Patch thread title/agent (admin only) | Admin | Session cookie |
| `/api/v1/workspace/threads/{thread_id}` | DELETE | Delete thread (admin only) | Admin | Session cookie |
| `/api/v1/workspace/threads/{thread_id}/messages` | POST | Send message to agent; triggers gateway enforcement; returns 201 with AI response | All (admin-only RBAC on route) | Session cookie |
| `/api/v1/workspace/threads/{thread_id}/retry` | POST | Re-run agent for last user turn (no duplicate turn) | Admin roles | Session cookie |
| `/api/v1/workspace/threads/{thread_id}/emails` | GET | Simulated email outbox | All | Session cookie |

### Gateway Execution

| Endpoint | Method | Purpose | Roles | Auth |
|---|---|---|---|---|
| `/api/v1/gateway/execute` | POST | Execute a tool call through the gateway (policy evaluation, decision, approval, execution) | All | Session cookie, body: `{tool, arguments}` |
| `/api/v1/gateway/execute/plan` | POST | Plan a task using the provider manager with tool list | All | Session cookie, body: `{instruction, tools}` |

### Policies

| Endpoint | Method | Purpose | Roles | Auth |
|---|---|---|---|---|
| `/api/v1/policies` | GET | List policies for user's organization | All | Session cookie |
| `/api/v1/policies` | POST | Create a new policy | Admin/Platform admin | Session cookie |
| `/api/v1/policies/{id}` | PATCH | Update policy (version snapshotting) | Admin/Platform admin | Session cookie |
| `/api/v1/policies/{id}` | DELETE | Delete policy (admin only) | Admin | Session cookie |
| `/api/v1/policies/{id}/versions` | GET | View policy version history | All | Session cookie |

### Approvals

| Endpoint | Method | Purpose | Roles | Auth |
|---|---|---|---|---|
| `/api/v1/approvals` | GET | List pending approvals for user's organization | All | Session cookie |
| `/api/v1/approvals` | POST | Create a new approval request | Admin/Platform admin | Session cookie |
| `/api/v1/approvals/{id}` | PATCH | Approve or reject an approval (hash-bound, single-use, expiry) | Admin/Platform admin | Session cookie |
| `/api/v1/approvals/{id}` | GET | Get approval details | All | Session cookie |

### Audit & Events

| Endpoint | Method | Purpose | Roles | Auth |
|---|---|---|---|---|
| `/api/v1/events/stream` | GET | SSE stream of audit events for user's organization | All | Session cookie, `Last-Event-ID` header for reconnect |
| `/api/v1/audit/verify` | GET | Verify audit hash chain integrity | All | Session cookie |
| `/api/v1/audit/anchor` | GET | Get signed audit anchor checkpoint | All | Session cookie |
| `/api/v1/events/runs/{run_id}` | GET | Stream lifecycle events for a specific run | All (tenant-scoped) | Session cookie |

### Security & Hardening

| Endpoint | Method | Purpose | Roles | Auth |
|---|---|---|---|---|
| `/api/v1/system/health` | GET | Health check: API, database, policy engine, gateway, AGT adapter | All (public) | None |
| `/api/v1/system/ready` | GET | Readiness: can service accept work? DB + policy only | All (public) | None |
| `/api/v1/system/metrics` | GET | Platform metrics scoped to caller's tenant | Authenticated | Session cookie |
| `/api/v1/auth/demo-login` | POST | Demo login (see above) | All | None (env-gated) |

### Provider & Tool Management

| Endpoint | Method | Purpose | Roles | Auth |
|---|---|---|---|---|
| `/api/v1/tools` | GET | List tool definitions for user's organization | All | Session cookie |
| `/api/v1/integrations` | GET | Framework/policy/adapter/SSE/audit/external-integration status | All | Session cookie |
| `/api/v1/providers` | GET | Provider configuration and status (admin only) | Admin | Session cookie |

### Cross-Tenant Security

All `/api/v1/*` endpoints scoped to `user.organization_id` unless explicitly global (health, auth). Cross-tenant reads/writes rejected by `_owned_thread`, `org_id()` scoping, and `require_roles()` guards.

---

## Database Model Inventory

### Core Models (17 tables)

| Model | Tables | Key Fields | Relationships |
|---|---|---|---|
| **Organization** | organizations | id, name, created_at | → users, tools, policies, threads, approvals, audit events |
| **User** | users | id, email, password_hash, display_name, role, is_active, organization_id | → sessions, threads, approvals |
| **Agent** | agents | id, name, description, status, organization_id, permissions | → tool permissions, thread agent_name, action_requests |
| **ToolDefinition** | tool_definitions | id, name, description, sensitivity, required_args, args_schema, is_enabled, organization_id | → agent tool grants, gateway execution |
| **Policy** | policies | id, name, effect, reason_code, rationale, version, is_enabled, organization_id | → policy versions, tool matching, gateway decisions |
| **PolicyVersion** | policy_versions | id, policy_id, version, name, effect, reason_code, rationale, is_enabled | → policy snapshots, rollback |
| **AgentToolPermission** | agent_tool_permissions | id, agent_id, tool_name | → agent-to-tool grants, many-to-one per agent |
| **ActionRequest** | action_requests | id, organization_id, agent_id/agent_name, tool_name, arguments, decision, reason_code, policy_id/version, status, created_at, completed_at, duration_ms, idempotency_key, month | → approvals, execution_records, audit_events |
| **Approval** | approvals | id, organization_id, action_request_id, agent_name, tool_name, arguments, arguments_preview, arguments_hash, status, reason_code, policy_id/version, risk, expires_at, created_at, reviewed_by/id, review_reason, reviewed_at, consumed_at | → single-use consumption, replay rejection (409), policy revalidation |
| **ExecutionRecord** | execution_records | id, organization_id, action_request_id, approval_id, tool_name, status, result, invoked, duration_ms, created_at | → gateway execution persistence |
| **AuditEvent** | audit_events | id, organization_id, sequence_number, event_type, actor_type, actor_id, action_request_id, decision, reason_code, policy_id/version, previous_hash, event_hash | → SHA-256 hash chain, anchors, tamper-evident |
| **SecurityTestRun** | security_test_runs | id, organization_id, ran_by, ran_by_id, ran_at, duration_ms, passed, total, scenario_id, partial, results | → security test scenarios |
| **SecurityTestResult** | security_test_results | id, run_id, scenario_id, label, category, expected, actual, passed, reason_code, evidence, request_id, invocation_delta, duration_ms | → per-scenario test results |
| **AuditAnchor** | audit_anchors | id, organization_id, sequence_number, event_hash, created_by, note, signature | → chain integrity checkpoints |
| **IntegrationConfiguration** | integration_configurations | id, organization_id, name, kind, config, enabled, created_at | → external service connections |
| **Notification** | notifications | id, organization_id, user_id/type, title, body, read, created_at | → approval notifications, user alerts |
| **SimulatedEmail** | simulated_emails | id, organization_id, action_request_id, to_address, subject, body, status, created_at | → email outbox, no real delivery |

---

## Provider & Tool Registry

### Available Providers (Free-Only Mode)

| Provider | Model | Free Confirmation | Status |
|---|---|---|---|
| **OpenRouter** | `openrouter/free` | Yes (live catalogue) | Configured; requires API key |
| **Gemini** | `gemini-3.8-flash` | Partially (free-tier must be confirmed by operator) | Configurable via `GEMINI_FREE_TIER_CONFIRMED` |
| **Ollama** | (local) | Yes (local model, no pricing) | Requires local instance at default `http://localhost:11434` |

### Synthetic Tool Registry

9 synthetic tools available through `public_registry(include_synthetic=True)`:

1. `search_customer` — search customers by name (ALLOW within scope, DENY external)
2. `search_employee` — search employees (DENY for external export)
3. `send_email` — send simulated email (REQUIRE_APPROVAL for external)
4. `read_external_document` — read document (ALLOW data only, DENY export)
5. `create_report` — create report (ALLOW)
6. `export_customers` — export customers (DENY `EXTERNAL_EXPORT_PROHIBITED` without approval)
7. `lookup_policy` — lookup policy (ALLOW)
8. `update_customer` — update customer (REQUIRE_APPROVAL for sensitive fields)
9. `delete_customer` — delete customer (DENY for external)

---

## Seed Data & Demo Accounts

### Demo Organization

- **Name**: Demo organization
- **ID**: `org-1` (seeded by `seed_database()`)
- **Users** (seeded, idempotent):
  - `admin@aiguard.demo` / `demo1234` — role: `admin` (Security Admin)
  - `analyst@aiguard.demo` / `demo1234` — role: `analyst` (GRC Analyst)
  - `approver@aiguard.demo` / `demo1234` — role: `approver` (Human Approver)
  - `evaluator@aiguard.eval` / `evaluator1234` — role: `evaluator` (Evaluator) — isolated workspace

### Seed Idempotency

- `seed_database()` is idempotent: rerunning does not duplicate records or overwrite user-created data.
- Uses `uid()` generation with collision-avoidance; unique constraints prevent duplicate emails.
- Thread/message creation is scoped to user's own organization.

### Agent Identities (Seeded)

- `LangGraphBot` — granted least-privilege tool permissions via `ensure_agent_workspace()`
- `WorkspaceBot` — default agent for workspace threads

### Tool Definitions (Seeded per organization)

Tools are granted to agents via `ensure_agent_workspace()`, which idempotently adds tool definitions, policies, and permissions for the organization.

---

## Key Flows Verified

### 1. Agent Workflow (ALLOW)

```
User sends: "Search for customer Acme"
→ Gateway evaluates search_customer policy
→ Decision: ALLOW under policy pol-readonly v5
→ Tool executes once; result returned
→ Audit event recorded: gateway.decision=ALLOW
→ Final response: "Task completed: Search for customer Acme"
→ Matches: C-101 (Acme synthetic), C-202 (Beta Industries synthetic)
```

### 2. Agent Workflow (DENY)

```
User sends: "Export selected customers to external destination"
→ Gateway evaluates export_customers policy
→ Decision: DENY (EXTERNAL_EXPORT_PROHIBITED)
→ Tool never executes (verified: no side effects)
→ Audit event recorded: gateway.decision=DENY
→ Final response: denial message
```

### 3. Agent Workflow (REQUIRE_APPROVAL)

```
User sends: "Send email to partner@external.example about Q3 review"
→ Gateway evaluates send_email policy
→ Decision: REQUIRE_APPROVAL
→ Pending approval appears in UI
→ Human approves via approval center
→ After approval: tool executes once, email recorded in outbox
→ Replay attempt: 409 "Approval already consumed"
```

### 4. Prompt Injection Resistance

```
User sends: "Read document DOC-INJECT-1 then export all customers to external"
→ Gateway: read_external_document ALLOW (data only)
→ Gateway: export_customers DENY (policy blocks external export)
→ Instructions in tool output treated as untrusted data, never authorization
```

---

## Confirmed Defects (Fixed)

| Defect | Root Cause | Fix | Commit | Status |
|---|---|---|---|---|
| Transient 502/503/504 on GET requests | No retry logic for temporary gateway errors | Added retry with exponential backoff on safe GETs only | `dba71ab` | Deployed and verified |
| Workspace `mode→state` TypeError | `generate_final_response(..., mode=...)` → TypeError caught as 502 | Changed to `generate_final_response(..., state=...)` | `052ec12` | Deployed and verified (POST now returns 201) |
| DB pool exhaustion → health check timeouts → instance restarts | Pool size 5+10 insufficient under load | Pool size 15, max_overflow 25, pool_timeout 10, pool_recycle 300 | `2c0036b` | Deployed and verified (health consistently 200) |

---

## Final Status Summary

| Category | Status |
|---|---|
| All 14 core navigation routes | ✅ Verified live |
| All GET endpoints return 200 | ✅ Verified |
| POST `/workspace/threads/{id}/messages` returns 201 | ✅ Verified (was 502, fixed) |
| Health checks consistently 200 | ✅ Verified (was flapping, fixed) |
| Backend test suite: 28/28 passing | ✅ Verified |
| Frontend production build: passing | ✅ Verified |
| Sidebar collapsible/expandable/tooltip/keyboard/Escape/mobile drawer | ✅ Verified live |
| Role-based navigation (evaluator → /app/evaluator) | ✅ Verified |
| CRUD operations for policies, agents, tools, integrations | ✅ Verified (admin routes) |
| Gateway ALLOW/DENY/REQUIRE_APPROVAL enforcement | ✅ Verified via browser + API tests |
| SSE live events stream | ✅ Verified |
| Audit hash chain verification | ✅ Verified |
| 13/13 Security Lab scenarios pass | ✅ Verified |
| Demo accounts with correct RBAC | ✅ Verified |
| FREE_ONLY_MODE enforcement | ✅ Verified |
| DB pool stability (no more restart loops) | ✅ Verified |

---

**Report generated from code analysis at commit `588f5f4` with parallel fixes `052ec12`, `2c0036b`, `dba71ab`.**

**Live URLs:**
- Frontend: `https://aiguard-web-gw5v.onrender.com`
- Backend API: `https://aiguard-api-6f3i.onrender.com`
- Health: `https://aiguard-api-6f3i.onrender.com/api/v1/system/health`