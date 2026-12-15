# AIGuard — Complete Audit Baseline

Date: 2026-12-15  
Project root: `c:\Users\darak\Downloads\trident`  
Git branch & commit: `master` @ `6de77df` (uncommitted: `client/src/pages/Approvals.jsx` responsive grid fix)

## 1. Runtime & Active Services

| Component | Observed State |
|---|---|
| Python | `3.12.10` (`.venv-agt\Scripts\python.exe`) |
| Node / npm | `v24.19.0` / Vite `6.4.6` |
| Frontend origin | `http://localhost:8000` (HTTP `200`) |
| Backend origin | `http://localhost:9010` (`/api/v1/system/health` → `ok`) |
| Database | SQLite `backend/data/aiguard.db` (`journal_mode=wal`, `busy_timeout=30000`, `foreign_keys=1`, `42` tables) |
| Ollama | `0.40.22` on `127.0.0.1:11434`, installed model `qwen3.5:4b` (`d8b0f5e9760c`, 3.3 GB) |

## 2. Discovered Inventory

- **Frontend routes (24)**: 7 public (`/`, `/login`, `/register`, `/forgot-password`, `/how-it-works`, `/platform`, `/faq`) + 17 authenticated under `/app` (`/app`, `/app/workspace`, `/app/runs`, `/app/evaluator`, `/app/gateway`, `/app/agents`, `/app/tools`, `/app/policies`, `/app/approvals`, `/app/tests`, `/app/audit`, `/app/integrations`, `/app/connectors`, `/app/providers`, `/app/reports`, `/app/users`, `/app/settings`).
- **Backend OpenAPI operations (116)** across 22 routers (`accounts`, `agent-runs`, `agent-workspace`, `ai-agents`, `approvals`, `audit`, `auth`, `dashboard`, `evaluator`, `events`, `gateway`, `health`, `integrations`, `notifications`, `platform-admin`, `policies`, `providers`, `registry`, `reports`, `security-tests`, `users`) plus 4 root/docs routes.
- **Static tools (11)**: `create_report`, `export_customers`, `get_customer_details`, `get_ticket`, `github_get_readme`, `github_repo_info`, `github_research_readme`, `github_search_repos`, `read_external_document`, `search_customer`, `send_email` (plus dynamic MCP `echo_ticket` / `customer_lookup`, `browser_extract` when `ENABLE_BROWSER=true`, and Gmail tools when OAuth connected).

## 3. Initial Unknowns to Verify in This Audit

1. Exhaustive endpoint-by-endpoint auth, RBAC, validation, and tenant-isolation behavior across all 116 OpenAPI operations.
2. SQLite concurrency under simultaneous Ollama inference, dashboard reads, login, and audit writes.
3. Browser automation (`browser_extract` and `browser_fill_form` approval gating) against a safe local/allowlisted target.
4. Agent 10 test cases (simple answer, one-tool, multi-step, invalid task, malformed output, tool failure, provider failure, long task, concurrent tasks, retry).
5. Full frontend form/button/modal/filter/export/error-state matrix across all 24 routes and 6 viewports.
