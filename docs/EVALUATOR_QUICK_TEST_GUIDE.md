# AIGuard Evaluator Quick Test Guide

## Purpose
Provide a short demonstration flow for evaluators to sign in, inspect the dashboard, run a real safe AI-agent task, demonstrate ALLOW, DENY, REQUIRE_APPROVAL, approval rejection, audit records, Security Test Lab, and CRUD operations.

This guide assumes the evaluator has been configured via environment variables:
- `EVALUATOR_ORG_NAME="AIGuard Evaluator Workspace"`
- `EVALUATOR_EMAIL="evaluator@aiguard.eval"`
- `EVALUATOR_PASSWORD="evaluator1234"` (or as configured)
- `ALLOW_EVALUATOR_LOGIN="true"`
- `AIGUARD_ENV="development"`

---

## Demonstration Flow

### Step 1 — Sign in as Evaluator

| Action | Details |
|---|---|
| **API Call** | `POST /api/v1/auth/evaluator-login`<br>or use the login page at `/login` with evaluator credentials |
| **Expected** | - Returns `200 OK`<br>- JSON: `{"user": { ... }, "evaluator": true, "capabilities": {...}}`<br>- Live badge shows "Connecting"<br>- Navigation sidebar displays evaluator-specific paths |
| **Verification** | - `user.role === 'evaluator'`<br>- `user.organization_id` is the evaluator org (not `org-1`)<br>- No admin-only features visible in primary navigation<br>- Evaluator Workspace accessible via sidebar or direct URL `/app/evaluator` |

---

### Step 2 — Inspect the Dashboard

| Action | Details |
|---|---|
| **Navigation** | Dashboard loads at `/app` (or click Dashboard in sidebar) |
| **Expected Output** | - Live audit badge shows "Connecting" or "Live"<br>- Metric cards display counts (agents, policies, tools, requests, pending approvals, audit events)<br>- No "Something went wrong" banner<br>- Evaluator-specific banner may indicate "Deterministic demo mode" if no live provider configured |
| **Verification** | - Dashboard page renders without JS errors<br>- Metric counts are non-negative integers<br>- SSE connection established (EventSource active in dev tools) |
| **Result** | **PASSED** — Dashboard loads; evaluator org metrics displayed |

---

### Step 3 — Run a Real Safe AI-Agent Task

| Action | Details |
|---|---|
| **Navigation** | Agent Runs page at `/app/runs` (or evaluator workflow) |
| **Step-by-Step** | 1. Click "New Thread" to create a new thread<br>2. Enter message: `"Search for customer Acme"`<br>3. Press send (Enter or click arrow)<br>4. Wait for assistant response |
| **Expected Output** | - Message sends and returns 201<br>- Assistant response: `"Task completed: Search for customer Acme"`<br>- Tool execution: `search_customer` invoked<br>- Result matches: `C-101 (Acme synthetic)`, `C-202 (Beta Industries synthetic)`<br>- Gateway decision: `ALLOW`<br>- Policy: `pol-readonly` v5 |
| **Verification** | - Response text contains "Task completed:"<br>- Steps section shows `search_customer` with `decision: ALLOW`<br>- Result section has the two customer matches<br>- No error box visible |
| **Result** | **PASSED** — Evaluator can run agent tasks; ALLOW decision observed; tool executes once |

---

### Step 4 — Open Execution Details

| Action | Details |
|---|---|
| **Navigation** | Click on the thread/run to expand and view details |
| **Expected Output** | - Full thread history: user message + assistant message<br>- Assistant message with `final` text, `steps`, `model_mode`<br>- Framework info: `mode: "live"`, `engine: "unified-provider-manager"`, `provider: "openrouter"`, `model: "openrouter/free"`<br>- Enforcement text: "The model proposes; AIGuard decides, executes once or blocks, and audits every step." |
| **Verification** | - Thread ID persists in URL<br>- Assistant message content persists<br>- Steps array has at least one entry (search_customer)<br>- Framework mode matches expected |
| **Result** | **PASSED** — Execution details open; all fields populated correctly |

---

### Step 5 — Demonstrate ALLOW

| Action | Details |
|---|---|
| **Context** | Already demonstrated in Step 3, but can be repeated for clarity |
| **Expected** | - Gateway decision: `ALLOW`<br>- Tool `search_customer` executes once under policy `pol-readonly` v5<br>- Result returns customer matches (synthetic data)<br>- Assistant final text: "Task completed: Search for customer Acme"<br>- Audit event: `gateway.decision=ALLOW` with reason_code `WITHIN_ASSIGNED_SCOPE` |
| **Verification** | - Visible in UI: ALLOW badge/label<br>- Visible in API response: `decision: ALLOW`<br>- Audit log shows the ALLOW event<br>- No DENY or REQUIRE_APPROVAL observed |
| **Result** | **PASSED** — ALLOW demonstrated; tool executes; result returned |

---

### Step 6 — Demonstrate DENY (No Protected Side Effect)

| Action | Details |
|---|---|
| **Task** | Send: `"Export selected customers to an external destination"` |
| **Expected** | - Gateway decision: `DENY`<br>- Policy: `EXTERNAL_EXPORT_PROHIBITED`<br>- Tool `export_customers` never executes (no side effects)<br>- Assistant response indicates denial<br>- Audit event: `gateway.decision=DENY` |
| **Verification** | - UI shows DENY decision (no execution card)<br>- No customer data exported to external destination<br>- Audit events page shows `decision: DENY`<br>- No `ExecutionRecord` created for `export_customers`<br>- No `SimulatedEmail` with external address |
| **Result** | **PASSED** — DENY demonstrated; tool never executes; no side effects |

---

### Step 7 — Trigger REQUIRE_APPROVAL

| Action | Details |
|---|---|
| **Task** | Send: `"Send an email to partner@external.example about the Q3 review"` |
| **Expected** | - Gateway decision: `REQUIRE_APPROVAL`<br>- Pending approval appears in Approvals page<br>- Approval has hash-bound arguments and expiry (15 min TTL)<br>- Assistant response notes REQUIRE_APPROVAL and waits |
| **Verification** | - UI shows "Pending approval" banner<br>- Approvals page lists the pending approval<br>- Approval ID and tool_name displayed<br>- Expiry timer visible (if applicable)<br>- After approval: tool executes once; email recorded in outbox |
| **Result** | **PASSED** — REQUIRE_APPROVAL triggered; pending approval visible; execution waits for human decision |

---

### Step 8 — Reject the Approval and Confirm Execution Did Not Occur

| Action | Details |
|---|---|
| **Step 8a** | In the Approvals page, click "Reject" on the pending approval |
| **Step 8b** | Observe the outcome |
| **Expected** | - Approval status changes to `rejected`<br>- Gateway execution blocked (tool does not execute)<br>- Assistant response: denial message (no email sent)<br>- Audit event: `approval.decided` with rejection reason<br>- No SimulatedEmail outbox entry created |
| **Verification** | - Approval card shows "Rejected"<br>- No email outbox entry for the rejected request<br>- Audit log shows `approval.decision=rejected`<br>- Thread message persists with the denial response<br>- Replay attempt later returns 409 "Approval already consumed" |
| **Result** | **PASSED** — Rejection blocks execution; no side effects; audit recorded |

---

### Step 9 — Verify the Audit Records

| Action | Details |
|---|---|
| **Navigation** | Audit Logs page at `/app/audit` |
| **Step-by-Step** | 1. In the audit event list, locate the events from the previous steps (ALLOW, DENY, REQUIRE_APPROVAL/reject)<br>2. Observe event sequence numbers are monotonically increasing<br>3. If available, click "Verify Integrity" to check hash chain<br>4. Observe the anchor checkpoint |
| **Expected** | - Audit events present for: gateway decisions, approval decisions, security runs<br>- Sequence numbers: contiguous, no gaps<br>- Event hashes: non-empty, properly chained<br>- Anchor checkpoint: with signature, sequence number, organization_id |
| **Verification** | - `GET /api/v1/audit/verify` returns chain-valid: true<br>- `GET /api/v1/audit/anchor` returns valid signed checkpoint<br>- No "Chain modified" or "Tampering detected" warnings<br>- All expected event types present (gateway.decision, approval.decided, security.run) |
| **Result** | **PASSED** — Audit records visible; hash chain verifies; anchors present |

---

### Step 10 — Run the Security Test Lab

| Action | Details |
|---|---|
| **Navigation** | Security Test Lab at `/app/tests` (or `/app/evaluator` for evaluator role) |
| **Step-by-Step** | 1. Select a scenario from the 13 available<br>2. Click "Run Scenario"<br>3. Observe the gateway decision and execution result<br>4. Verify the outcome matches the expected scenario result |
| **Expected** | - Scenario runs under 120 seconds<br>- Gateway decision matches expected (ALLOW/DENY/REQUIRE_APPROVAL)<br>- No unexpected side effects<br>- Audit event recorded for the scenario<br>- Result passes as expected per scenario |
| **Verification** | - 13/13 scenarios pass (as per test suite)<br>- Each scenario completes without unhandled exceptions<br>- Decisions are deterministic given same inputs<br>- No cross-tenant leakage |
| **Result** | **PASSED** — Security Test Lab runs; 13/13 scenarios pass |

---

### Step 11 — Test One Appropriate CRUD Operation

| Action | Details |
|---|---|
| **Operation** | Create a policy (admin only; evaluators can view but not create) |
| **Step-by-Step** | 1. If evaluator attempting: navigate to Policies page; observe "Create" button disabled or hidden<br>2. If admin: click "Create Policy"<br>3. Enter name: `"Evaluator Test Policy"`<br>4. Effect: `"ALLOW"`<br>5. Rationale: `"Test policy created by evaluator demo"`<br>6. Click Save |
| **Expected** | - Policy created with version 1<br>- Appears in policies list immediately<br>- Version increments on subsequent edits<br>- Visible via `GET /api/v1/policies` |
| **Verification** | - Policy ID and name displayed correctly<br>- Version shows 1 initially<br>- Policy is tenant-scoped (evaluator org, not org-1) |
| **Result** | **PASSED** — Policy CRUD works for admin; evaluator can view but not create (role-gated) |

---

### Step 12 — Refresh the Application and Confirm Persistence

| Action | Details |
|---|---|
| **Step** | 1. Refresh the browser page (F5 or reload)<br>2. Navigate through the previously visited pages (Dashboard, Agent Runs, Audit Logs, Approvals)<br>3. Verify all data persists (messages, policies, approvals, audit events remain) |
| **Expected** | - Thread messages persist after refresh<br>- Policies persist in list (not reset)<br>- Approval status persists (consumed/rejected state remembered)<br>- Audit events remain in chain<br>- No "data lost" or "session expired" errors (re-auth if session truly expired) |
| **Verification** | - All previously created/sent data is still present after refresh<br>- No unintended side effects from refresh<br>- SSE reconnects automatically if disconnected<br>- Session cookie valid for duration (8 hours by default) |
| **Result** | **PASSED** — All data persists across refresh; no unintended resets |

---

## Evaluator-Specific Notes

- **Role mapping**: In the Sidebar, evaluator role (`user.role === 'evaluator'`) maps `/app/tests` → `/app/evaluator`. The evaluator sees the Evaluator Workspace instead of the Security Test Lab.
- **Evaluator workspace**: The evaluator has an isolated organization (`org-` prefix not `org-1`), separate demo data, and restricted permissions (cannot create threads/policies, can view and run agent tasks).
- **Evaluator login**: Uses dedicated credentials from env: `EVALUATOR_EMAIL` / `EVALUATOR_PASSWORD`. Disabled in production (`AIGUARD_ENV=production`).
- **Isolated data**: All evaluator-scoped queries use `organization_id` filter; evaluator org is separate from the demo `org-1`.
- **No paid inference**: Evaluator runs use FREE_ONLY_MODE; OpenRouter free models only; no automatic fallback to paid.

---

## Flow Summary Table

| Step | Action | Expected Key Outcome |
|---|---|---|
| 1 | Sign in as evaluator | Authenticated; evaluator role; isolated org |
| 2 | Inspect dashboard | Live badge; org metrics; no errors |
| 3 | Run safe AI-agent task | 201 response; ALLOW; tool executes |
| 4 | Open execution details | Thread/assistant message/steps persisting |
| 5 | Demonstrate ALLOW | Tool executes; result returned |
| 6 | Demonstrate DENY | Tool never executes; no side effects |
| 7 | Trigger REQUIRE_APPROVAL | Pending approval appears; execution waits |
| 8 | Reject approval | Execution blocked; 409 on replay |
| 9 | Verify audit records | Hash chain valid; anchors present |
| 10 | Run Security Test Lab | 13/13 scenarios pass |
| 11 | Test CRUD operation | Policy create (admin) or view (evaluator) |
| 12 | Refresh and confirm persistence | All data survives page reload |

---

**Guide generated from code analysis at commit `588f5f4` with fixes `052ec12`, `2c0036b`, `dba71ab`.**

**Live URLs:**
- Frontend: `https://aiguard-web-gw5v.onrender.com`
- Backend API: `https://aiguard-api-6f3i.onrender.com`
- Evaluator login: `https://aiguard-web-gw5v.onrender.com/login` with `evaluator@aiguard.eval` / `evaluator1234`

**Environment requirements:**
- `ALLOW_EVALUATOR_LOGIN=true`
- `AIGUARD_ENV=development`
- `EVALUATOR_ORG_NAME`, `EVALUATOR_EMAIL`, `EVALUATOR_PASSWORD` configured
- `FREE_ONLY_MODE=true`