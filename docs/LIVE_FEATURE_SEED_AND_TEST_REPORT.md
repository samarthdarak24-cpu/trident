# AIGuard — Live Feature, Seed Data & Test Report

**Date:** 2026-12-16  
**Live Frontend:** `https://aiguard-web-gw5v.onrender.com`  
**Live Backend:** `https://aiguard-api-6f3i.onrender.com`  
**Database:** Render PostgreSQL 18.7 (`fastapi-sqlalchemy-postgresql`)

---

## 1. Seeded Data Verification (`org-1` & `org-8349edb2`)

- **Demo & Evaluator Accounts**:
  - `admin@aiguard.demo` (`org-1`, `admin`) — `POST /api/v1/auth/demo-login` → `200 OK`
  - `analyst@aiguard.demo` (`org-1`, `analyst`) — `POST /api/v1/auth/demo-login` → `200 OK`
  - `approver@aiguard.demo` (`org-1`, `approver`) — `POST /api/v1/auth/demo-login` → `200 OK`
  - `evaluator@aiguard.eval` (`org-8349edb2`, `evaluator`) — `POST /api/v1/auth/evaluator-login` → `200 OK`
- **Seeded Agents (`7`)**: `SupportBot`, `OpsBot`, `FinanceBot`, `LegacyBot`, `LangGraphBot`, `WorkspaceBot`, `AIGuardAgent`.
- **Seeded Tools (`14`)**: `get_ticket`, `search_customer`, `export_customer_records`, `update_credit_limit`, `delete_user`, `get_customer_details`, `send_email`, `export_customers`, `read_external_document`, `github_repo_info`, `github_search_repos`, `github_get_readme`, `github_research_readme`, `create_report`.
- **Seeded Scenarios**: `13` Security Test Lab scenarios (`sc-allow` … `sc-tamper`); `9` Evaluator scenarios (`live-ai-planning` … `tool-failure`).
- **Idempotency**: Verified by `backend/tests/test_crud_and_seed.py` (`seed_database`, `ensure_agent_workspace`, `ensure_org_agent`, `ensure_evaluator_workspace`).

---

## 2. Live CRUD Verification (`AIGUARD-QA-` Synthetic Records)

| Feature | Create | Read | Update | Delete / Archive | Persistence | Status |
|---|---|---|---|---|---|---|
| **Policies** (`/app/policies`) | `pol-a9bc9766` (`AIGUARD-QA-Policy`) `201` | List + History (`v1`–`v3`) `200` | Rationale `AIGUARD-QA-Updated` `200` (`v3`) | Deactivated (`v4`, Inactive) `200` | Reload persisted | **PASSED** |
| **Agents** (`/app/agents`) | `agt-7463cc65` (`AIGUARD-QA-Bot`) `201` | List + Detail `200` | Description updated `200` | Disabled `200` | Reload persisted | **PASSED** |
| **Tools** (`/app/tools`) | `tool-a9ef9e3d` (`aiguard_qa_tool`) `201` | List `200` | Toggled disabled `200` | Disabled `200` (N/A hard delete) | Reload persisted | **FIXED_AND_RETESTED** |
| **Workspace Threads** (`/app/workspace`) | `thr-5a5db637` (`Read ticket T-1001`) `201` | Thread + step card `200` | N/A (no rename UI) | Deleted `DELETE` `200` | Reload persisted | **PASSED** |
| **Approvals** (`/app/approvals`) | Created via gateway (`apr-626755d3`, `apr-cbe3f0b4`) | Queue + History `200` | Reject `200` (0 exec) / Approve `200` (1 exec) | N/A (immutable states) | Reload persisted | **FIXED_AND_RETESTED** |
| **Agent Runs** (`/app/runs`) | `run-f73eb868` (`openrouter/free`), `run-3bc8403f` (`ollama/qwen3.5:4b`) `201` | Detail + 13–17 events `200` | Lifecycle transitions (`COMPLETED`/`FAILED`) | N/A (immutable runs) | Reload persisted | **PASSED** |
| **Audit Logs** (`/app/audit`) | Appended by gateway/auth/CRUD | Search + filter + `Verify chain` `200` | N/A (immutable hash chain) | N/A (immutable) | Reload persisted | **PASSED** |
| **Reports** (`/app/reports`) | N/A (read/export) | Summary `200` | N/A | Export JSON (`151,123 B`) & CSV (`39,460 B`) `200` | Reload persisted | **PASSED** |
| **Security Test Lab** (`/app/tests`) | `run-68ae3bf3` (`13/13` passed, `7540 ms`) `200` | Scenarios + history `200` | N/A | N/A | Reload persisted | **PASSED** |
| **Evaluator** (`/app/evaluator`) | `run-b3133be5` (`deny-export` `DENY`) `201` | 9 scenarios `200` | N/A | **Reset workspace** `200` | Reload persisted | **PASSED** |
| **Settings** (`/app/settings`) | N/A | Profile + Health `200` (`Operational`) | Theme toggle | N/A | Reload persisted | **FIXED_AND_RETESTED** |
