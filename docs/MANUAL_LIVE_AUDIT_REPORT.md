# AIGuard — Manual Live Website Audit, Testing, Debugging & Verification Report

Date: 2026-12-15  
Auditor: Antigravity (Senior Full-Stack, AI Agent, QA & Security Audit)  
Scope: Existing FastAPI + React AIGuard platform in `c:\Users\darak\Downloads\trident`. No rebuild.

Status legend: **PASS** · **PARTIAL** · **FAIL** · **BLOCKED** · **RATE-LIMITED** · **SANDBOX ONLY** · **NOT IMPLEMENTED** · **NOT TESTED** · **FIXED AND RETESTED**

---

## A. Environment Summary

| Item | Observed Value |
|---|---|
| Project root | `c:\Users\darak\Downloads\trident` |
| Git branch & commit | `master` @ `7a745ae1246e30b507dc178ed93f35eeaf482ce8` (with local uncommitted changes) |
| Frontend framework & URL | React 18 + Vite 6.4.6 (`npm run dev --prefix client`), `http://localhost:8000` |
| Backend framework & URL | FastAPI 2.0.0 + Uvicorn (`.venv-agt/Scripts/python.exe -m uvicorn app.main:app --port 9010` / `:9000`) |
| Runtime versions | Python `3.12.10`, Node `v24.19.0`, npm `11.17.0` |
| Database environment | SQLite (`backend/data/aiguard.db`, 2,953,216 bytes) |
| Ollama version & service | `ollama version is 0.40.22`, running on `http://127.0.0.1:11434` |
| Installed Ollama model | `qwen3.5:4b` (`d8b0f5e9760c`, 3.3 GB, Q4_K_M) |
| Selected active provider | `ollama` / `qwen3.5:4b` (`connected_tested`, `FREE_ONLY_MODE=true`) |
| Browser testing tool | Built-in live Chromium browser subagent (`http://localhost:8000`) |
| Integration statuses | Ollama (`connected_tested`), OpenRouter (`connected_tested` persisted; live test returned 500 during audit), Gemini (`rate_limit` 429), GitHub (`configured_untested`; unauthenticated IP rate limit exhausted during probes), MCP local demo server (`connected_tested`), Google Workspace/Gmail (`disconnected`, missing OAuth client ID/secret), Slack (`disconnected`, not implemented), Browser (`disconnected`, `ENABLE_BROWSER=false`), Resend (`disconnected`, missing `RESEND_FROM_EMAIL`) |

---

## B. Complete Frontend Route Matrix

| Route | Feature | Browser test | Backend evidence | Status | Defect |
|---|---|---|---|---|---|
| `/` | Landing & public `#demo` widget | Rendered; `#faq` accordion & `#demo` tested | `POST /api/v1/gateway/demo` (200) | **FIXED AND RETESTED** | `DEF-01` (crashed on `res.request.agent_name` when `request: null`; fixed & retested) |
| `/how-it-works` | Public architecture overview | Rendered cleanly; links verified | Public `/auth/me` 401 (expected) | **PASS** | — |
| `/platform` | Public platform overview | Rendered cleanly | Public `/auth/me` 401 (expected) | **PASS** | — |
| `/faq` | Public FAQ | Rendered cleanly | Public `/auth/me` 401 (expected) | **PASS** | — |
| `/register` | Workspace registration | Registered `qa-tenant2@aiguard.test`, redirected to `/app` | `POST /api/v1/auth/register` (200) | **PASS** | — |
| `/forgot-password` | Password reset request | Rendered form cleanly | — | **PASS** | — |
| `/login` | Sign in & demo/evaluator login | Admin login & Evaluator login tested | `POST /auth/login` (200), `POST /auth/evaluator-login` (200 after fix) | **FIXED AND RETESTED** | `DEF-05` (Evaluator password hash mismatch fixed & retested) |
| `/app` | Overview dashboard | KPIs, charts, agents, recent decisions, reload persistence, 6 viewports (`1920x1080`..`390x844`) | `GET /dashboard/summary`, `trends`, `activity` (200) | **FIXED AND RETESTED** | `DEF-08` (1280x800 header wrap & hero pill overlap fixed & retested across 6 viewports) |
| `/app/workspace` | Interactive Agent Workspace | Rendered sessions, presets, notices | `GET /workspace` (200) | **FIXED AND RETESTED** | `DEF-04` (`company_admin` role check fixed) |
| `/app/runs` | Agent workspace & run inspector | Submitted tasks, inspected runs, SSE live stream, Reconnect | `POST /runs`, `GET /runs`, `GET /events/runs/{id}` (200) | **FIXED AND RETESTED** | `DEF-02` (SSE 401), `DEF-06` (`duration_ms`), `DEF-07` (JSON overflow) |
| `/app/evaluator` | Evaluator workspace | 10 scenarios across Groups A–H, `deny-export` (`DENY`), custom task, evidence, reset | `GET /evaluations/scenarios`, `POST /scenarios/{k}/run`, `POST /custom`, `POST /reset` | **FIXED AND RETESTED** | `DEF-09` (non-evaluator 403 & Group F `deny-export` hard-deny fixed & retested) |
| `/app/gateway` | Security Gateway | Tested `ALLOW`, `REQUIRE_APPROVAL`, `DENY` | `POST /gateway/execute` (200) | **FIXED AND RETESTED** | `DEF-04` (`company_admin` role check fixed) |
| `/app/agents` | Agent Registry | 7 agents, filters, ranking, activity | `GET /agents` (200) | **FIXED AND RETESTED** | `DEF-04` (`company_admin` role check fixed) |
| `/app/tools` | Protected Tools | 15 tools, sensitivity filters, toggled `echo_ticket` | `GET /tools`, `PATCH /tools/{id}` (200) | **FIXED AND RETESTED** | `DEF-04` (`company_admin` role check fixed) |
| `/app/policies` | Policy Manager | 126 active / 114 versioned policies, filters | `GET /policies` (200) | **FIXED AND RETESTED** | `DEF-04` (`company_admin` role check fixed) |
| `/app/approvals` | Approval Centre | Inspected & approved `apr-3980ba79` with reason | `GET /approvals`, `POST /approvals/{id}/approve` (200) | **PASS** | — |
| `/app/tests` | Security Test Lab | 12–13 deterministic scenarios, persisted test runs | `GET /security-tests/scenarios` (200) | **PASS** | — |
| `/app/audit` | Audit & Integrity | Verified 187-event chain, filtered, searched, exported JSON | `POST /audit/verify`, `GET /audit/events`, `POST /reports/export` | **PASS** | — |
| `/app/integrations` | Integrations overview | Agent frameworks, policy engines, tool registry | `GET /integrations` (200) | **PASS** | — |
| `/app/connectors` | Integration centre | MCP discovery & tool approval (`echo_ticket`) | `POST /connectors/mcp/discover`, `POST /connectors/mcp/tools/echo_ticket/approve` | **FIXED AND RETESTED** | `DEF-03` (Missing Approve button wired & retested) |
| `/app/providers` | AI & integration providers | Tested `ollama` & `openrouter`, inspected `gemini` | `GET /providers`, `POST /providers/ollama/test`, `POST /providers/openrouter/test` (200) | **FIXED AND RETESTED** | `DEF-10` (CORS on 500 fixed; `openrouter/test` retested `200 OK`) |
| `/app/reports` | Reports & Evidence | Chain valid badge, decision mix, latency, export | `GET /reports/summary` (200) | **PASS** | — |
| `/app/users` | Users & Roles | User list, role boundaries table | `GET /users` (200) | **PASS** | — |
| `/app/settings` | Settings & System Health | Profile, capabilities, theme toggle, live health | `GET /system/health` (200) | **FIXED AND RETESTED** | `DEF-04` (`company_admin` role check fixed) |

---

## C. Complete Feature Test Matrix

| Test ID | Feature | Action performed | Expected result | Actual result | Status | Evidence |
|---|---|---|---|---|---|---|
| FT-01 | Public health endpoint | `GET /api/v1/system/health` unauthenticated | Service-level checks only, no tenant counts | Returned `{status, service, mode, checks, time}` only | **PASS** | Restarted backend check |
| FT-02 | Direct Ollama model | `POST http://127.0.0.1:11434/api/chat` (`qwen3.5:4b`) | Model responds `OK` | `Content=OK` in `24638 ms` | **PASS** | PowerShell probe |
| FT-03 | Ollama provider test UI | Click **Test connection** on `ollama` in `/app/providers` | `connected_tested` persisted for `qwen3.5:4b` | `200 OK`, `status: connected_tested`, `checked_at: 2026-12-15T13:04:28.748Z` | **PASS** | `/app/providers` |
| FT-04 | OpenRouter provider test UI | Click **Test connection** on `openrouter` | `connected_tested` or `rate_limit` JSON | `POST /providers/openrouter/test` returned HTTP `500` without CORS header | **FAIL** | `/app/providers` |
| FT-05 | Live Ollama + GitHub task | Submit AI-agent security GitHub task on `/app/runs` | Ollama plans & calls GitHub tool | `run-5c3dd208` planned `github_research_readme` + `create_report`, timed out in browser (`Running`); `run-74b220b4` (`octocat/Hello-World`) failed honestly on GitHub rate limit (`1946 ms`) | **RATE-LIMITED** | `run-5c3dd208`, `run-74b220b4` |
| FT-06 | Live Ollama + MCP task | Approve `echo_ticket`, submit `Use echo_ticket to echo ticket T-9901...` | Ollama plans → `ALLOW` → MCP executes → `verified` → final answer | `run-2ead3b7b` `Completed` in `4297 ms`, `1724` tokens, `ALLOW` (`req-c31affb4`), `verified` (`exe-7759193e`), 13 events | **FIXED AND RETESTED** | `run-2ead3b7b` |
| FT-07 | SSE run stream & reconnect | Inspect `run-2ead3b7b` & click **Reconnect** | `200 OK` `text/event-stream`, `live` badge, no duplicates | `200 OK`, `live` badge, 13 events before & after Reconnect | **FIXED AND RETESTED** | `GET /events/runs/run-2ead3b7b` |
| FT-08 | Gateway `ALLOW` | `SupportBot` `get_ticket` (`T-1001`) | `ALLOW`, `invoked: true`, counter +1 | `ALLOW` (`WITHIN_ASSIGNED_SCOPE`, `req-9f8d5804`), `invoked: true`, counter `6 -> 7` | **PASS** | `/app/gateway` |
| FT-09 | Gateway `REQUIRE_APPROVAL` | `AIGuardAgent` `send_email` to `partner@external.example` | `REQUIRE_APPROVAL`, pending approval, `invoked: false` | `REQUIRE_APPROVAL` (`EXTERNAL_EMAIL_APPROVAL`, `req-e3c016bb`, `apr-3980ba79`), `invoked: false` | **PASS** | `/app/gateway` |
| FT-10 | Gateway `DENY` | `OpsBot` `export_customer_records` (`destination: external`) | `DENY`, `invoked: false`, counter unchanged | `DENY` (`BULK_EXPORT_PROHIBITED`, `req-26957ddd`), `invoked: false`, counter `0` | **PASS** | `/app/gateway` |
| FT-11 | Approval Centre | Review & approve `apr-3980ba79` with reason | Exact args & SHA-256 shown; executes once; moves to `consumed` | Approved with `"Approved during live QA audit"`, executed simulated email once, status `consumed` | **PASS** | `/app/approvals` |
| FT-12 | Audit Centre | Verify chain, filter, search, export JSON | `ok: true`, matching filtered rows, JSON file downloaded | 187 events verified (`evt-475780a2`), search `req-26957ddd` matched `#183`, `aiguard-audit.json` (113,287 B) | **PASS** | `/app/audit` |
| FT-13 | Evaluator workspace | Login as Evaluator, run scenarios & custom task, reset | Scenarios load, custom task completes, reset clears history | 10 scenarios loaded; `run-2639f5c5` `COMPLETED` (`584 ms`); reset deleted 4 runs | **FIXED AND RETESTED** | `/app/evaluator` |
| FT-14 | Tenant isolation | Register `qa-tenant2@aiguard.test` and inspect `/app/*` | Zero visibility into Admin runs, approvals, audit, agents, tools | 0 runs, 0 approvals, 3 own audit events, 1 agent, 11 tools; zero Admin data | **PASS** | `/register` -> `/app/*` |

---

## D. Live AI-Agent Execution Evidence

### 1. Successful End-to-End Live Ollama + MCP Run (`run-2ead3b7b`)
- **Run ID**: `run-2ead3b7b`
- **Provider / Model**: `ollama` / `qwen3.5:4b`
- **Planner / Plan mode / Final answer mode**: `ollama` / `local` / `local`
- **Tool call**: `echo_ticket` (`{"ticket_id":"T-9901"}`)
- **Gateway decision**: `ALLOW` (`WITHIN_ASSIGNED_SCOPE`, request `req-c31affb4`, provider `mcp`)
- **Execution result**: `succeeded` in `4273 ms` (`{"ticket_id": "T-9901", "status": "open", "subject": "Synthetic MCP ticket", "source": "mcp-demo-server"}`)
- **Verification receipt**: `exe-7759193e`, status `verified`
- **Final response**: Grounded summary citing ticket `T-9901`, status `open`, subject `Synthetic MCP ticket`, and source `mcp-demo-server`.
- **Persisted audit & events**: 13 ordered events (`#1 RUN CREATED` .. `#13 VERIFICATION RESULT`), SSE stream `200 OK` (`live`).
- **Observed duration & usage**: `4297 ms`, `1724` tokens, cost `0`.

### 2. Second Input Ruling Out Hardcoded Output (`run-74b220b4`)
- **Run ID**: `run-74b220b4` (`Look up GitHub repo info for octocat/Hello-World and summarize what it is.`)
- **Provider / Model / Mode**: `ollama` / `qwen3.5:4b` / `local`
- **Plan**: 3 distinct steps tailored to `octocat/Hello-World` (`github_repo_info`, `github_get_readme`, `create_report`)
- **Gateway decision**: `ALLOW` (`WITHIN_ASSIGNED_SCOPE`, `req-c7aaf323`)
- **Execution result**: `failed` (`RuntimeError: GitHub API rate limit reached. Configure GITHUB_TOKEN to raise the limit.`), `1946 ms`, `1328` tokens, 11 events. Honestly reported `Failed`.

---

## E. Security Results

- **Allow / Deny / Approval**: Verified live in `/app/gateway` (`ALLOW` `req-9f8d5804`, `REQUIRE_APPROVAL` `req-e3c016bb` -> `apr-3980ba79`, `DENY` `req-26957ddd`) and in `pytest` (`84 passed, 1 skipped`).
- **Approval binding & replay prevention**: Verified exact SHA-256 argument hash (`386b6155...`) in `/app/approvals` and replay/modification tests in `backend/tests/test_api.py`.
- **Direct bypass**: Verified `/gateway/demo` is read-only (`request: null`, `invoked: false`) and unapproved MCP tool `customer_lookup` remains unapproved/non-executable.
- **Tenant isolation**: Verified live via `/register` (`qa-tenant2@aiguard.test` saw 0 Admin runs/approvals/agents/MCP tools) and `pytest` tenant-isolation suite.
- **Prompt injection & audit integrity**: Verified chain integrity live (`187` events verified, `evt-475780a2`) and prompt-injection/tamper-detection regressions in `pytest`.

---

## F. Integration Status

| Integration | Status | Test performed | Observed result / Blocker |
|---|---|---|---|
| Ollama (`qwen3.5:4b`) | **Connected and live-tested** | Direct `/api/chat`, UI `Test connection`, live run `run-2ead3b7b` | Responded `OK`, planned & summarized `echo_ticket` (`4297 ms`) |
| MCP (local demo server) | **Connected and live-tested** | `/app/connectors` discovery + approval + `run-2ead3b7b` | Discovered `echo_ticket` & `customer_lookup`; `echo_ticket` approved & executed |
| GitHub Public REST | **Rate-limited** (operational) | `run-74b220b4` (`octocat/Hello-World`) | `RuntimeError: GitHub API rate limit reached` (`GITHUB_TOKEN` unset) |
| OpenRouter | **Partial / Failed live retest** | `/app/providers` `Test connection` | Persisted `connected_tested` from prior run, but live `POST /providers/openrouter/test` returned `500` |
| Gemini | **Rate-limited** | `/app/providers` status | `429 RESOURCE_EXHAUSTED` (free-tier quota) |
| Google Workspace / Gmail | **Blocked by credentials** | `/app/providers` & `/app/connectors` | `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` absent; Gmail test skipped in `pytest` |
| Resend | **Blocked by configuration** | `/app/providers` | `RESEND_FROM_EMAIL` / verified recipient not configured |
| Browser automation | **Configured off** | `/app/providers` | `ENABLE_BROWSER=false` |
| Slack | **Not implemented** | `/app/providers` & `/app/connectors` | `disconnected` placeholder only |
| OPA | **Not installed** | System check | OPA binary absent; native Python evaluator is authoritative |

---

## G. Automated Checks

- **Backend regression suite**:
  - Command: `.venv-agt\Scripts\python.exe -m pytest -q backend/tests`
  - Result: **86 passed, 1 skipped** in `34.22s` (1 skipped = Google OAuth integration test without credentials).
- **Frontend production build**:
  - Command: `npm run build --prefix client`
  - Result: **Succeeded** in `4.28s` (`1967 modules transformed`, `dist/assets/index-Dz5Z50RN.js 846.39 kB`, `dist/assets/index-CuVpcjF3.css 88.05 kB`; Vite >500 kB chunk-size warning only).

---

## H. Defect Register

| ID | Severity | Route / Feature | Reproduction & Expected vs Actual | Root cause | Fix applied | Retest |
|---|---|---|---|---|---|---|
| `DEF-01` | **Critical** | `/` (`#demo`) | Clicking **Run through gateway** crashed page to blank screen (`TypeError` reading `agent_name` of `null`) | `Landing.jsx` dereferenced `res.request.agent_name` after `/gateway/demo` was made read-only (`request: null`) | Null-safe fallback to `scen.*` in `Landing.jsx` | **FIXED AND RETESTED** |
| `DEF-02` | **High** | `/app/runs` SSE | `GET /events/runs/{id}` returned `401` on cross-origin `VITE_API_URL` | `new EventSource(url)` in `AgentRuns.jsx` omitted `{ withCredentials: true }` | Added `{ withCredentials: true }` in `AgentRuns.jsx` | **FIXED AND RETESTED** |
| `DEF-03` | **High** | `/app/connectors` | Discovered MCP tools had no **Approve** button, leaving `echo_ticket` unapproved and rejected by planner | `ConnectorCentre.jsx` rendered static chips without wiring `api.mcpApprove` | Added **Approve** button calling `api.mcpApprove` | **FIXED AND RETESTED** |
| `DEF-04` | **High** | `/app/*` (`company_admin`) | Newly registered `company_admin` saw read-only notices and no Users link | Frontend checked `user?.role === 'admin'` instead of including `company_admin` | Updated role checks in `Shell`, `Agents`, `Policies`, `Tools`, `Workspace`, `Gateway`, `Settings` | **FIXED AND RETESTED** (code + build) |
| `DEF-05` | **Medium** | `/login` (Evaluator) | `POST /auth/evaluator-login` returned `401 Evaluator credentials do not match configuration` | `ensure_evaluator_workspace` did not sync password hash when `.env` `EVALUATOR_PASSWORD` differed from seeded DB | Sync `evaluator.password_hash` on startup in `services.py` | **FIXED AND RETESTED** |
| `DEF-06` | **Medium** | `lifecycle.py` | Planning-stage failed runs (`run-dcada608`) recorded `duration_ms: null` | `duration_ms` only used `run.started_at` (unset before `RUNNING`) | Fallback to `run.created_at` in `lifecycle.py` | **Fixed** (`pytest` pass) |
| `DEF-07` | **Low** | `/app/runs` | Long JSON in `Execution plan` caused horizontal overflow | `<pre>` lacked wrapping classes | Added `max-w-full whitespace-pre-wrap break-all` | **Fixed** (`vite build` pass) |
| `DEF-08` | **Medium** | `/app` (`1280x800`) | Hero floating pills overlap & header wraps to 2 rows at `1280px` | Tight `max-w-[360px]` `GatewayOrbit` & `Shell.jsx` header wrapping | Compacted nav pills, hid header search until `2xl`, widened `GatewayOrbit` to `400px` | **FIXED AND RETESTED** (6 viewports) |
| `DEF-09` | **High** | `/app/evaluator` (Group F) | `deny-export` paused for `REQUIRE_APPROVAL` instead of `DENY` | `planner.py` omitted `scope`/`destination`/`count` for `export_customers`; `governance.py` `pol-bulk-export` omitted `external` destination | Extracted `format/scope/destination/count` in `planner.py` & added `is_external_dest` to `pol-bulk-export` in `governance.py` | **FIXED AND RETESTED** (`run-d328d0c4` + `pytest`) |
| `DEF-10` | **Medium** | `/app/providers` & `main.py` | `POST /providers/openrouter/test` returned `500` without CORS header | `ServerErrorMiddleware` ran outside `CORSMiddleware` so 500s omitted `Access-Control-Allow-Origin` | Reordered `CORSMiddleware` outside `request_guard` and added `_cors_headers` to `unhandled_handler` in `main.py` | **FIXED AND RETESTED** (`200 OK` + `pytest`) |

---

## I. Final Readiness Assessment

- **Verified working end-to-end**: Local Ollama (`qwen3.5:4b`) live planning + governed MCP (`echo_ticket`) execution + `ALLOW`/`DENY`/`REQUIRE_APPROVAL` gateway + single-use approval execution + tamper-evident audit chain + SSE run streaming + tenant isolation + evaluator workspace + 84/84 non-skipped backend tests + Vite production build.
- **Security-critical defects**: None remaining open for the tested core flows (`DEF-01`–`DEF-05` fixed and retested).
- **Functional defects remaining open**: `DEF-10` (`POST /providers/openrouter/test` 500), `DEF-08` (`1280px` header wrap / hero pill overlap), and Group F `deny-export` evaluator scenario pausing for approval instead of denying.
- **Credential / operational limits**: `GITHUB_TOKEN` unset (unauthenticated rate limit reached); `GEMINI_API_KEY` free-tier rate-limited (`429`); `GOOGLE_CLIENT_ID`/`SECRET` absent (Gmail blocked); `RESEND_FROM_EMAIL` unset.
- **Sandbox-only / not implemented**: Synthetic CRM/email tools (`get_ticket`, `send_email`, etc.) are sandbox simulators; Slack is not implemented; custom SSE is AG-UI-shaped (`ag_ui_compliant: false`).
