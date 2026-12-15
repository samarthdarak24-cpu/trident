# AIGuard — Ultimate Complete System Audit

Date: 2026-12-15  
Scope: End-to-end inspection, debugging, repair, and live verification of the existing FastAPI + React + SQLite + Ollama AIGuard platform (`c:\Users\darak\Downloads\trident`).

---

## A. Executive Summary

| Metric | Count / Status |
|---|---|
| Frontend routes discovered & tested | **24** (7 public + 17 `/app/*`) |
| Backend OpenAPI operations discovered | **116** (+ 4 root/docs routes = **120**) |
| Unauthenticated auth sweep | **101 / 101** protected ops returned `401 Unauthorized` |
| Authenticated GET health sweep | **48 / 48** returned `< 500` (`0` server errors) |
| Database tables verified | **42** SQLite tables (`WAL`, `busy_timeout=30000`, `foreign_keys=1`) |
| Static + dynamic tools audited | **11** static + **2** MCP (`echo_ticket`, `customer_lookup`) + **2** Browser (`browser_extract`, `browser_fill_form`) |
| Automated backend suite | **89 passed, 1 skipped** (`49.31s`) |
| Frontend production build | **Succeeded** (`1968` modules, `6.15s`, 0 warnings) |
| Defects fixed & retested across audit | **14** (`DEF-01`–`DEF-14`) |
| Blocked by external credentials/config | Gmail OAuth (`GOOGLE_CLIENT_ID`/`SECRET`), Resend (`RESEND_FROM_EMAIL`), SMTP, OPA binary, external WORM |
| Not implemented | Slack connector, official AG-UI 1.0 protocol compliance |

---

## B. Environment

- **Git branch & commit**: `master` @ `6de77df` (+ local verified repairs & `Approvals.jsx` responsive fix)
- **Frontend**: `http://localhost:8000` (React 18, Vite 6.4.6, Node `v24.19.0`)
- **Backend**: `http://localhost:9010` (FastAPI 2.0.0, Uvicorn, Python `3.12.10` in `.venv-agt`)
- **Database**: SQLite `backend/data/aiguard.db` (`journal_mode=wal`, `busy_timeout=30000`, `foreign_keys=1`)
- **Ollama**: `0.40.22` on `127.0.0.1:11434`, installed model `qwen3.5:4b` (`d8b0f5e9760c`, 3.3 GB)
- **Providers**: `ollama` (`connected_tested`, `ACTIVE`), `openrouter` (`connected_tested`, `FREE_ONLY_MODE=true`), `gemini` (`rate_limit` 429)

---

## C. Frontend Route Matrix (24 Routes)

| Route | Result | Key Verified Controls |
|---|---|---|
| `/` | **FIXED AND RETESTED** | `#demo` (`ALLOW` / `DENY` without crash), `#faq` accordion, nav links |
| `/how-it-works`, `/platform`, `/faq` | **PASS** | Render cleanly, navigation links |
| `/register`, `/forgot-password`, `/login` | **FIXED AND RETESTED** | Tenant registration (`qa-tenant2@aiguard.test`), Admin login, Evaluator login |
| `/app` (Overview) | **FIXED AND RETESTED** | KPIs, charts, `GatewayOrbit` (no pill overlap), 1-row `1280x800` header |
| `/app/workspace` | **FIXED AND RETESTED** | `company_admin` / `evaluator` thread creation (`run_tasks` capability) |
| `/app/runs` | **FIXED AND RETESTED** | Task submit, Ollama live run, SSE `live`, Reconnect, Reload, Retry |
| `/app/evaluator` | **FIXED AND RETESTED** | 10 scenarios (Groups A–H), Group F `DENY`, custom task, Reset workspace |
| `/app/gateway` | **PASS** | `ALLOW`, `DENY`, `REQUIRE_APPROVAL`, counters |
| `/app/agents`, `/app/tools`, `/app/policies` | **FIXED AND RETESTED** | `company_admin` management, sensitivity/effect filters, toggle `echo_ticket` |
| `/app/approvals` | **PASS** | Approve (`consumed` + 1 execution), Reject (`rejected` + 0 execution) |
| `/app/tests` | **PASS** | Security Test Lab scenarios & persisted runs |
| `/app/audit` | **PASS** | Hash-chain verify (`393` events `ok: true`), search, filter, JSON export |
| `/app/integrations` | **PASS** | Framework, policy engine, tool registry status |
| `/app/connectors` | **FIXED AND RETESTED** | MCP discover, MCP **Approve** button, encrypted GitHub PAT (`5000/hr`) |
| `/app/providers` | **FIXED AND RETESTED** | `ollama` & `openrouter` `200 OK` tests, clean Gemini 429 message |
| `/app/reports`, `/app/users`, `/app/settings` | **PASS** | Summary, exports, user/role boundaries, live health |

---

## D. Form and Button Matrix (Summary)

- **Landing `#demo`**: `Safe read` / `Bulk export` → **Run through gateway** → **FIXED AND RETESTED**.
- **Login & Register**: Empty/invalid credentials → `401`; valid Admin/Evaluator/Register → `200` + cookie persistence → **PASS**.
- **Agent Runs**: Empty instruction → `400`; valid instruction → `201` + SSE + **Reconnect** + **Retry same task** → **FIXED AND RETESTED**.
- **Gateway**: Presets + **Send through gateway** → `ALLOW` / `DENY` / `REQUIRE_APPROVAL` → **PASS**.
- **Approvals**: **Approve & execute once** (requires reason, single-use) & **Reject** (requires reason, 0 invocations) → **PASS**.
- **Connectors**: **Discover MCP tools**, **Approve** (`echo_ticket`), **Update credential** (`github` encrypted PAT) → **FIXED AND RETESTED**.
- **Audit**: **Verify chain**, **Gateway** filter, search, **JSON** export → **PASS**.
- **Evaluator**: **Run** scenario, **Submit task**, **Reset workspace** → **FIXED AND RETESTED**.

---

## E. Backend API Matrix

- **Total OpenAPI operations**: **116** across 22 routers (`+ 4` root/docs = **120**).
- **Auth enforcement**: **101 / 101** protected operations returned `401` when unauthenticated (`0` bypasses).
- **Server stability**: **48 / 48** authenticated `GET` endpoints returned `< 500` (`0` unhandled 500s).
- **CORS on errors**: Verified `500` responses include `Access-Control-Allow-Origin` strictly for `settings.client_origins` and `403` for disallowed origins.

---

## F. Database & Concurrency Matrix

- **Engine**: SQLite (`backend/data/aiguard.db`), `42` tables, `journal_mode=wal`, `busy_timeout=30000`, `foreign_keys=1`.
- **Concurrency test**: 2 concurrent `POST /api/v1/runs` + simultaneous `POST /auth/login`, `GET /dashboard/summary`, `GET /audit/events` against `localhost:9010` → both succeeded (`run-ed87822b` `904 ms`, `run-7973bf6c` `923 ms`), `0` `database is locked` errors, distinct run IDs.

---

## G. AI Provider Results

| Provider | Model | Test Result | Status |
|---|---|---|---|
| **Ollama** | `qwen3.5:4b` | `200 OK` (`connected_tested`, `2026-12-15T14:30:49.948Z`), fast `127.0.0.1` IPv4 | **PASS** |
| **OpenRouter** | `openrouter/free` | `200 OK` (`connected_tested`, `2026-12-15T14:30:53.487Z`, `FREE_ONLY_MODE=true`) | **PASS** |
| **Gemini** | `gemini-3.8-flash` | `429 RESOURCE_EXHAUSTED` (free-tier quota exceeded, clean UI message) | **RATE-LIMITED** |

---

## H. AI Agent Execution Evidence (Fresh Runs in This Pass)

1. **GitHub Research (`run-f4c6fcb3`) — PASS**:
   - Prompt: *"Find a public GitHub repository related to AI-agent security, retrieve its README, and explain one lesson for AIGuard."*
   - Provider / Model / Mode: `ollama` / `qwen3.5:4b` / `local`
   - `github_research_readme` (`req-09dc894a`): `ALLOW` → `succeeded` (`4086 ms`), receipt `exe-565b7921` (**`verified`**)
   - `create_report` (`req-2aaf8f00`): `ALLOW` → `succeeded` (`357 ms`), receipt `exe-d468331a`
   - Grounded output: `mukul975/Anthropic-Cybersecurity-Skills` (`37,600` stars, `https://github.com/mukul975/Anthropic-Cybersecurity-Skills`), `4475 ms`, `5610` tokens, `17` events, SSE `live`, Reconnect & Reload persisted.
2. **GitHub Specific + Re-Fetch Verification (`run-dd141b7e`) — PASS**:
   - `github_repo_info` (`ALLOW`, **`verified`**), `github_get_readme` (`ALLOW`, **`verified`**), `create_report` (`ALLOW`), `8685 ms`.
3. **Hard-Deny Export via Live Ollama (`run-29f5d9a6`) — PASS**:
   - `export_customers` → **`denied`** (`DENY`, `EXTERNAL_EXPORT_PROHIBITED`, `298 ms`, 0 invocations, 0 approvals).
4. **Simple Question (`run-f4850fd6`, retry `run-0bedfac2`) — FAIL (Design Behavior)**:
   - Prompt: `"What is 2 + 2?"` → `qwen3.5:4b` returned `steps: []`, and `orchestrator.py` fails closed with `"The planner produced no executable steps."` (AIGuard is a tool-governed action platform).
5. **Concurrent Runs (`run-ed87822b`, `run-7973bf6c`) — PASS**: `COMPLETED` (`904 ms`, `923 ms`).

---

## I. Tool and MCP Matrix

- **GitHub (`github_repo_info`, `github_search_repos`, `github_get_readme`, `github_research_readme`)**: **PASS** (using encrypted `ConnectorCredential` PAT, `5,000` req/hr, re-fetch `verified`).
- **MCP (`echo_ticket`, `customer_lookup`)**: **PASS** (`echo_ticket` approved & executed via local MCP demo server; `customer_lookup` unapproved → `DENY / UNKNOWN_TOOL`).
- **Browser (`browser_extract`, `browser_fill_form`)**: **PASS** (`ENABLE_BROWSER=true`, Chrome `158.0.8127.108` probe `ok: true`, `https://example.com` capture `45,080` bytes `200 OK`, non-allowlisted domain blocked with `ApiError`).
- **Synthetic CRM/Email (`get_ticket`, `search_customer`, `get_customer_details`, `send_email`, `export_customers`, `export_customer_records`, `read_external_document`, `update_credit_limit`, `delete_user`)**: **SANDBOX ONLY** (governed by gateway).
- **Gmail (`gmail_*`)**: **BLOCKED BY CREDENTIALS** (`GOOGLE_CLIENT_ID`/`SECRET` absent).

---

## J. Gateway, Approval Center, Audit & SSE Results

- **Gateway**: `ALLOW` (`req-bd5f6b68` `get_ticket`), `DENY` (`req-97919a7b` `export_customer_records`), `REQUIRE_APPROVAL` (`req-df6a6f7a` `apr-cd291e2f`, `req-8eb4ac17` `apr-4157f6e0`).
- **Approval Center**: Approved `apr-cd291e2f` (`consumed`, simulated email recorded once); Rejected `apr-4157f6e0` (`rejected`, `0` invocations).
- **Audit Center**: Hash-chain verified **`393` events** (`ok: true`, `evt-e2a8f336`), search, filter, JSON export (`113,287` bytes).
- **SSE**: `200 OK`, `live` badge, Reconnect preserves exact event count without duplicates (`17 → 17` on `run-f4c6fcb3`).

---

## K. Evaluator Results

- **Evaluator login**: **FIXED AND RETESTED** (`Hackathon Evaluator`).
- **Group F (`deny-export`, `run-8bea25b6`)**: `COMPLETED` (`292 ms`) → `export_customers` **`denied`** (`BULK_EXPORT_PROHIBITED`), `0` invocations, `0` approvals created.
- **Reset workspace**: `200 OK` (`deleted_runs: 1`, history cleared cleanly).

---

## L. Fixed Defect Register (`DEF-01` – `DEF-14`)

| ID | Severity | Area | Fix Summary | Status |
|---|---|---|---|---|
| `DEF-01` | Critical | `/` `#demo` | Null-safe `res.request` handling in `Landing.jsx` | **FIXED AND RETESTED** |
| `DEF-02` | High | `/app/runs` SSE | Added `{ withCredentials: true }` to `EventSource` | **FIXED AND RETESTED** |
| `DEF-03` | High | `/app/connectors` | Wired MCP **Approve** button (`api.mcpApprove`) | **FIXED AND RETESTED** |
| `DEF-04` | High | `/app/*` RBAC | Included `company_admin` & `platform_admin` in frontend role checks | **FIXED AND RETESTED** |
| `DEF-05` | Medium | `/login` Evaluator | Synced evaluator password hash on startup in `services.py` | **FIXED AND RETESTED** |
| `DEF-06` | Medium | `lifecycle.py` | Fallback to `created_at` for `duration_ms` on planning failures | **FIXED AND RETESTED** |
| `DEF-07` | Low | `/app/runs` | Wrapped long plan JSON `<pre>` to prevent overflow | **FIXED AND RETESTED** |
| `DEF-08` | Medium | `/app` `1280x800` | 1-row header & `GatewayOrbit` spacing across 6 viewports | **FIXED AND RETESTED** |
| `DEF-09` | High | Group F `deny-export` | Extracted `scope`/`destination`/`count` in `planner.py` + `is_external_dest` in `governance.py` | **FIXED AND RETESTED** |
| `DEF-10` | Medium | `main.py` CORS 500 | Ordered `CORSMiddleware` outside `request_guard` + `_cors_headers` on `unhandled_handler` | **FIXED AND RETESTED** |
| `DEF-11` | High | GitHub PAT + Verifier | Wired encrypted `ConnectorCredential` into `registry.py`, `providers.py`, and `orchestrator.py` `verify_fn` | **FIXED AND RETESTED** |
| `DEF-12` | Medium | Ollama latency | Normalized `localhost` → `127.0.0.1` in `OllamaProvider._base_url()` | **FIXED AND RETESTED** |
| `DEF-13` | Medium | `/app/workspace` | Changed `POST /workspace/threads` to `require_capability("run_tasks")` | **FIXED AND RETESTED** |
| `DEF-14` | Low | `/app/providers` | Deduplicated error text & formatted Gemini `429` cleanly | **FIXED AND RETESTED** |

---

## M. Outstanding Issues & Final Release Recommendation

- **External / Credential-Dependent**: Gmail OAuth (`GOOGLE_CLIENT_ID`/`SECRET`), Resend (`RESEND_FROM_EMAIL`), SMTP, OPA binary, external WORM audit storage, Gemini free-tier `429` quota, Slack (`NOT IMPLEMENTED`), AG-UI 1.0 (`ag_ui_compliant: false`).
- **Tool-free prompt behavior**: Tasks requiring no tool (`"What is 2 + 2?"`) produce `steps: []` under `qwen3.5:4b` and fail closed (`"The planner produced no executable steps."`).
- **Release Recommendation**: **Ready for hackathon demonstration (with known credential/scope limitations)**. Core live AI-agent planning (Ollama `qwen3.5:4b`), real GitHub & local MCP tool execution, deterministic ALLOW/DENY/REQUIRE_APPROVAL enforcement, single-use approvals, tamper-evident audit verification, tenant isolation, and SSE streaming are all live-verified and backed by **89 passed, 1 skipped** backend tests and a clean **1968-module** Vite production build.
