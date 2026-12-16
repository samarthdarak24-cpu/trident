# AIGuard — Manual Feature Test Guide

Every test below uses synthetic data and verifies: `User Action -> API -> Business Rule -> DB -> Response -> UI -> Reload Persistence`.

## 1. Authentication (`/login`, `/register`)
- **Action**: Open `/login`, sign in with `admin@aiguard.demo` / `demo1234` (or register a new company at `/register`).
- **API**: `POST /api/v1/auth/login` (`200 OK`, sets `HttpOnly` `ag_session` cookie). Invalid password -> `401`.
- **Persistence**: Reload `/app` -> `GET /api/v1/auth/me` returns `200 OK`.

## 2. Dashboard (`/app`)
- **Action**: Navigate to `/app`.
- **API**: `GET /api/v1/dashboard/summary`, `GET /api/v1/dashboard/trends` (`200 OK`).
- **Expected**: Displays active agents, enforcing policies, audit events, decision mix, and action trends.

## 3. AI Agent Runs (`/app/runs`)
- **Action**: Submit `"List public GitHub repositories for octocat and summarize security posture"`.
- **API**: `POST /api/v1/runs` (`201 Created`). Empty query test (`"Find README for nonexistent xyzzy repo 999999"`) -> `201 Created`, `Completed` with `verification: "no-results"`.
- **DB & Persistence**: `agent_runs`, `execution_steps`, `tool_calls`, `tool_results`, `audit_events`. Reload `/app/runs` -> run persists.

## 4. Agent Workspace (`/app/workspace` via More)
- **Action**: Select `SupportBot`, submit `"Check ticket T-101"`.
- **API**: `POST /api/v1/workspace/threads` (`201`), `POST /api/v1/workspace/threads/{id}/messages` (`201`).
- **Expected**: Displays `Live model · openrouter/openrouter/free` (`Unified Provider Manager`), `ALLOW` step for `get_ticket`, and live response. Under `WorkspaceBot`, `get_ticket` returns `DENY` (`TOOL_NOT_ASSIGNED`).
- **Cleanup**: Delete test thread via trash icon (`DELETE /api/v1/workspace/threads/{id}` -> `200`).

## 5. Policies (`/app/policies`)
- **Action**: Create a policy (`POST /api/v1/policies`), toggle enable/disable (`PATCH /api/v1/policies/{id}`), reload page.
- **Validation**: Empty name -> `400`/`422`. Non-admin -> `403`.

## 6. Approvals (`/app/approvals`)
- **Action**: Trigger high-risk task (`"Send an email to security@example.com with subject Test and body Hello"` in `/app/runs`) -> `REQUIRE_APPROVAL`. Open `/app/approvals`, click **Reject**, enter reason, confirm (`POST /api/v1/approvals/{id}/reject` -> `200`).
- **Expected**: Tool invocation count does not increment; replay returns `409 Conflict`.

## 7. Security Test Lab (`/app/tests`)
- **Action**: Click **Run all scenarios** (`POST /api/v1/security-tests/run` -> `200`).
- **Expected**: `13/13 passed`; persisted in test history across reload.

## 8. Audit Logs (`/app/audit`)
- **Action**: Click **Verify chain** (`POST /api/v1/audit/verify` -> `200`).
- **Expected**: `Chain valid` (`sha256(prev || event)`). Records are immutable (no update/delete).

## 9. AI Providers (`/app/providers` via More, Admin only)
- **Action**: Click **Test connection** on OpenRouter (`POST /api/v1/providers/openrouter/test` -> `200`, `connected_tested`) or Gemini (`gemini-3.5-flash-lite` -> `200`, `connected_tested`).
