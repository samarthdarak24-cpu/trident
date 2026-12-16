# AIGuard Render Manual Verification Report

- **Audit window:** 2026-12-16 07:06–07:21 GMT+5:30 (01:36–01:51 UTC)
- **Deployed source commit:** `cfed234a843a353622ba1ec92f53bcabc09ac02f` (`docs: mark Gemini as CONFIGURED_NOT_VERIFIED requiring inference retest`)
- **Branch / local HEAD:** `master` / `cfed234a843a353622ba1ec92f53bcabc09ac02f`; local working tree was clean before this report file was created.
- **Live URLs:** frontend `https://aiguard-web-gw5v.onrender.com`, API `https://aiguard-api-6f3i.onrender.com`, health `https://aiguard-api-6f3i.onrender.com/api/v1/system/health`
- **Method:** manual verification through live public URLs, the Render dashboard (Blueprints, services, environment, logs, database), live authenticated API calls from the browser session, UI route checks, and local terminal probes. No secret values are reproduced in this report. No real email was sent. No destructive database, service, billing, or code changes were made; all writes during testing were synthetic test runs, provider health checks, gateway test requests, approvals, and audit events.

## Overall status

| Area | Final status | Short result |
|---|---|---|
| GitHub / source | **PASSED** | `cfed234` deployed from `master`; local HEAD matches remote. |
| Render Blueprint | **PASSED** | `aiguard-trident` has 3 healthy resources. |
| FastAPI backend | **PASSED** | Health 200, database/policy/gateway healthy; latest deploys succeeded. |
| Frontend | **PASSED** | Live UI routes load; bundle is clean of localhost/tunnel/secret material. |
| PostgreSQL | **PASSED WITH RISKS** | Available, PostgreSQL 18.7, persisted writes verified; expires Jan 14 2027; public inbound rule. |
| OpenRouter | **PASSED — CONNECTED_TESTED** | Persisted live provider test plus completed live agent run. |
| Gemini | **PASSED — CONNECTED_TESTED** | Live Gemini inference succeeded with `gemini-3.5-flash-lite`. |
| GitHub API provider | **PASSED — CONNECTED_TESTED** | Live REST call succeeded; used by live agent runs. |
| Google API / Google Workspace | **BLOCKED_BY_CREDENTIALS / DISCONNECTED** | `GOOGLE_API_KEY` exists but is unused; OAuth client vars absent. |
| Resend / SMTP | **CONFIGURED_NOT_VERIFIED** | Resend key valid, no verified sender domain, no real email sent; SMTP unset. |
| Ollama | **PASSED — CONNECTED_TESTED (FRAGILE)** | Live probe and completed run via `qwen3.5:4b`; depends on local host + temporary tunnel. Unavailable when local host is offline. |
| Agent workflow | **PASSED WITH CAVEATS** | OpenRouter and Ollama runs persisted; one Ollama planner failure surfaced honestly. |
| Security gateway | **PASSED** | Allow/deny/approval/reject/replay controls verified; 13/13 Test Lab scenarios passed. |
| Audit chain / reports | **PASSED** | Hash chain verified; export returned 200. |
| Tenant security | **PASSED** | Evaluator tenant received 404 for company resources; own resources 200. |
| Browser UI | **PASSED WITH NOTED DEFECT** | Admin + evaluator flows load; Workspace demo-mode label is misleading. |
| Slack | **NOT_IMPLEMENTED** | Placeholder row only; no Slack adapter. |
| MCP | **DISCONNECTED** | `MCP_SERVER_COMMAND` not configured. |
| Browser automation | **DISCONNECTED** | `ENABLE_BROWSER=false`. |

## Evidence table

| Check | Evidence observed | Result |
|---|---|---|
| GitHub | Remote/source commit `cfed234a843a353622ba1ec92f53bcabc09ac02f` on `master`; Render API deploy logs checked out `cfed234`; local `git status` clean before report creation. | PASSED |
| Blueprint | Render Blueprint `aiguard-trident` (`exs-dcglskg473hc73aqg0dg`) contains 3 resources: API `srv-dcgmd6g473hc73as9dvg`, Web `srv-dcgmcr0473hc73as89lg`, DB `dpg-dcgmcr0473hc73as89mg-a`. | PASSED |
| API deploy / health | First env redeploy `dep-dcgulh2vcj2c7398kjn0` succeeded 07:05:00 (30.7 s); second `dep-dcgunumq1p3s73fi12r0` succeeded 07:10:10 (42.4 s), both source `cfed234`. Health at 01:50:42Z returned HTTP 200: `api=healthy`, `database=healthy`, `policy_engine=healthy`, `gateway=ready`, `protected_tools=synthetic`, `agt_adapter=optional (not installed)`. | PASSED |
| Frontend | Home, login, and all `/app/*` routes loaded under Security Admin with zero console errors and no failed fetches. JavaScript bundle `/assets/index-zb6-1-Rg.js` (426,880 bytes) contains only `https://aiguard-api-6f3i.onrender.com`; no `localhost`, `127.0.0.1`, tunnel hostnames, or key-like secret patterns. | PASSED |
| PostgreSQL | Render dashboard: PostgreSQL 18.7, Free, Oregon, **Available**; 7 open connections; 7.06% of 1 GB used; inbound rule `0.0.0.0/0`; expiry **January 14, 2027** (deleted unless upgraded). Live runs and approvals persisted and remained visible after reload. | PASSED WITH RISKS |
| OpenRouter | Provider `openrouter` persisted status `connected_tested`, model `openrouter/free`, detail `Live free-model request succeeded.` Live run `run-1546067f` **COMPLETED**: provider `openrouter`, model `openrouter/free`, 2 steps, 3,152 tokens, cost 0, tools `github_search_repos` + `create_report` both `ALLOW`, receipts `exe-54af0d94` / `exe-9116c5a8`, 17 events ending `VERIFICATION_STARTED` / `RUN_COMPLETED` / `VERIFICATION_RESULT`; persisted after reload. | PASSED |
| Gemini | Provider `gemini` persisted status `connected_tested`, model `gemini-3.5-flash-lite`, detail `Live Gemini request succeeded.` Direct API probes with the configured key returned `pong` for `gemini-3.5-flash-lite`, `gemini-3-flash-preview`, and `gemini-3.1-flash-lite`. `gemini-3.8-flash` timed out / 504; `gemini-2.5-flash` returned 404 (retired); `gemini-flash-latest` returned 503. | PASSED (provider test; no full Gemini agent run performed) |
| GitHub API provider | Persisted `connected_tested`; detail `Live GitHub REST call succeeded.` Used successfully by live OpenRouter and Ollama agent runs (`github_search_repos` receipts). | PASSED |
| Google API / Workspace | `GOOGLE_API_KEY` is present in Render but unused in application source; `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` are absent. Provider status `disconnected`. | BLOCKED_BY_CREDENTIALS |
| Resend / SMTP | Resend provider persisted `configured_untested`; detail `Resend key configured; sender domain and recipient must be verified with a real send.` and `Resend key verified; domain list available.` Direct `GET /domains` returned 200 with empty `data: []`. `RESEND_FROM_EMAIL` set to Resend test sender `onboarding@resend.dev`; no verified domain, no real email sent. SMTP variables are unset. | CONFIGURED_NOT_VERIFIED |
| Ollama | Render env now points to a temporary localhost.run tunnel in front of the authenticated local proxy (`127.0.0.1:11435`) and local Ollama (`127.0.0.1:11434`, `qwen3.5:4b`). Persisted provider status `connected_tested`; detail `Local Ollama model responded to a live probe request.` Run `run-e6179d72` **COMPLETED** with provider `ollama`, model `qwen3.5:4b`, 1,483 tokens, cost 0, tools `github_search_repos` + `create_report` both `ALLOW`, receipts `exe-52ea1895` / `exe-1da5559c`. | PASSED (FRAGILE) |
| Ollama failure honesty | Run `run-ea85f16f` used `ollama/qwen3.5:4b` with 1,246 tokens, cost 0, gateway `ALLOW` on both calls, and ended **FAILED** with the surfaced error `Tool execution failed for github_research_readme: RuntimeError: No public GitHub repositories matched the query: ...`. The UI persisted and displayed the failure rather than hiding it. | PASSED (honest failure state) |
| Agent workspace note | Active provider restored to `openrouter` after tests (`active_provider: openrouter`; `openrouter`, `gemini`, `ollama` all `connected_tested`). | PASSED |
| Security gateway | Test Lab run `run-22ff4a07`: **13/13 passed, 100%, 3,749 ms**, all 11 risk categories. Dry-run `/gateway/evaluate`: SupportBot `get_ticket` → `ALLOW` (`within_assigned_scope`); OpsBot bulk export all 500 records → `DENY`; SupportBot `delete_user` → `DENY`; FinanceBot `update_credit_limit` → `REQUIRE_APPROVAL`; unassigned SupportBot export → `DENY`. All `dry_run: true`, `tool_invoked: false`. | PASSED |
| Approval reject / replay | Live `/gateway/execute` FinanceBot `update_credit_limit` (`customer_id=C-909`, `new_limit=5000`) returned `REQUIRE_APPROVAL`, action request `req-92e214a8`, approval `apr-ca803579`; tool was not invoked. Reject returned HTTP 200 with approval `status: rejected`; action request ended `status: denied` with `execution: null` and `result: null`. Subsequent approve of the same approval returned **HTTP 409**: `Approval already rejected — it cannot be replayed.` Test Lab also independently passed `sc-replay` and `sc-expired`. | PASSED |
| Audit chain / reports | `POST /audit/verify` returned 200: `ok: true`, `checked: 77`, range `[1,77]`, head hash recorded, `anchors.checked: 0` (signed checkpoints none). Audit UI `Verify chain` showed **80 events verified**, then appended the verification event (81 events). `GET /reports/summary` returned 200 (672 evaluated; 389 ALLOW, 171 DENY, 112 REQUIRE_APPROVAL). `POST /reports/export` returned 200 JSON, 39,501 bytes. | PASSED |
| Tenant security | Evaluator login (`evaluator@aiguard.eval`) entered tenant `org-8349edb2`; own `/evaluations/scenarios` and `/evaluations/runs` returned 200 and the Evaluator UI loaded. Cross-tenant reads for org-1 run `run-1546067f`, approval `apr-ca803579`, and action request `req-92e214a8` each returned **404**; org-1 lists were not exposed. Restored Security Admin session afterward. | PASSED |
| Logs | Render API logs after tests showed no 5xx responses and no tracebacks in the inspected window. Observed 401s were unauthenticated frontend polling from logged-out tabs; 403s on `/evaluations/runs` occurred when the admin session still had the evaluator page open and were expected role gating. | PASSED (no app errors) |

## Final lists

### Deployed / healthy services

- `aiguard-api` — `srv-dcgmd6g473hc73as9dvg` — Docker Web Service, Free, Oregon, Live, source `cfed234`.
- `aiguard-web` — `srv-dcgmcr0473hc73as89lg` — Static Site, Deployed.
- `aiguard-db` — `dpg-dcgmcr0473hc73as89mg-a` — PostgreSQL 18.7, Free, Oregon, Available.

### Commits

- Current deployed commit: `cfed234a843a353622ba1ec92f53bcabc09ac02f` (matches `origin/master`).
- Recent history: `72fd83f`, `694686c`, `1636caf`, `babed7a`, `d91c084`, `a64f658`, `784b7ca`, `8d84f70`, `11e2b55`, `b1e3c68`, `f28c43b`, `154496e`, `6de77df`, `7a745ae`, `6321ba6`, `9636818`.
- No code commit or push was made during this audit; this report was written locally only.

### Missing environment variables (not currently set in Render)

- Google Workspace OAuth: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` (currently Google Workspace is disconnected).
- SMTP fallback: `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` (and optional `SMTP_PORT`, `SMTP_USE_TLS`; Resend is configured instead).
- MCP: `MCP_SERVER_COMMAND` (MCP disconnected).
- Optional browser automation: `BROWSER_EXECUTABLE` (and `ENABLE_BROWSER` is explicitly false).
- Optional live LangGraph workspace planner: `langchain_core`/LangGraph Python dependency (not an env var) and optional `AIGUARD_LANGGRAPH_MODEL` / `OPENAI_API_KEY` (workspace currently falls back to deterministic planner).
- Not missing but unused: `GOOGLE_API_KEY` is present in Render environment but is not referenced by application code.
- `RESEND_FROM_EMAIL` and `GITHUB_TOKEN` were added during this audit; `RESEND_FROM_EMAIL` currently uses the Resend test sender `onboarding@resend.dev`.

### Providers passing inference

- **OpenRouter** — `connected_tested`; live model `openrouter/free`; completed agent run `run-1546067f`.
- **Gemini** — `connected_tested`; live model `gemini-3.5-flash-lite`; provider live call and direct inference probe succeeded.
- **GitHub** — `connected_tested`; live REST call succeeded and used in live runs.
- **Ollama** — `connected_tested`; local `qwen3.5:4b` via authenticated proxy + temporary tunnel; completed run `run-e6179d72`. Conditionally available only while the local machine, proxy, and tunnel stay online.

### Providers failing / not passing full verification

- **Resend** — key verified, but `configured_untested` because no verified sender domain exists and no real email was sent. Delivery is not proven.
- **Google Workspace / Google API** — `disconnected`; missing OAuth client credentials. `GOOGLE_API_KEY` alone does not enable it.
- **Slack** — `disconnected` / `NOT_IMPLEMENTED`; no adapter exists.
- **MCP** — `disconnected`; `MCP_SERVER_COMMAND` unset.
- **Browser automation** — `disconnected`; `ENABLE_BROWSER=false`.
- **Ollama failure mode** — returns `502` / `service_unavailable` when the local host or tunnel is offline; one live run also failed due to a poor model-generated query.

### Errors / notables observed

1. **Workspace demo-mode labeling defect (NOT FIXED):** `/app/workspace` shows `Demo planner · no API key` and `Demo mode: no LLM key is configured`, while `/app/providers` shows `openrouter` active and `connected_tested`, and `/app/runs` shows live `openrouter/openrouter/free`. `/api/v1/workspace` reports `framework.available: false` with `ModuleNotFoundError: No module named 'langchain_core'`, `model: deterministic`, `demo_mode: true`. The workspace page is falling back to a deterministic planner due to a missing optional LangGraph dependency, and its wording incorrectly blames a missing LLM key. This is a UI/dependency issue, not a provider outage.
2. **Legacy Ollama run failure:** `run-ea85f16f` failed at tool execution because the local model produced a bad GitHub search query; the failure was shown honestly and a retry (`run-e6179d72`) completed.
3. **Gemini model drift:** `gemini-3.8-flash` timed out / returned 504; `gemini-2.5-flash` is retired (404); `gemini-flash-latest` returned 503 during testing. The deployment was moved to working `gemini-3.5-flash-lite`.
4. **Ollama tunnel fragility:** earlier tunnel hosts were dead or failed (502); the current localhost.run tunnel worked during the audit. Its hostname is temporary and is intentionally not reproduced in this report.
5. **Resend account state:** `GET /domains` returned 200 with an empty domain list; only the Resend test sender is configured.
6. **Audit anchors:** hash-chain verification passed, but `anchors.checked` was 0; no signed checkpoint anchor had been created.
7. **Frontend auth-boundary console noise:** `/app/evaluator` loaded under Security Admin produced 403 console responses (`Evaluator access is required.`). This is expected role gating; the evaluator tenant UI loaded correctly when signed in as the evaluator.
8. **Render logs:** observed 401s were from unauthenticated/old frontend polling; 403s were evaluator polling while an admin session was on that page. No 5xx or traceback was observed in the inspected API log window.

### Database expiry / infrastructure risks

- **PostgreSQL expiry:** `aiguard-db` expires **January 14, 2027** and is deleted unless upgraded to a paid compute plan.
- **Public inbound rule:** database inbound rule is `0.0.0.0/0` (credential-protected, but broader than ideal).
- **Free tier limits:** 1 GB storage (7.06% used at audit), 7 open connections, no storage autoscaling, connection pool disabled.
- **API cold starts:** Render free web service spins down with inactivity; cold starts can add roughly 50 seconds or more before the demo.
- **Ollama dependency:** live Ollama requires this local machine, local proxy process, and temporary tunnel to remain up; otherwise Render will show Ollama `502` / `service_unavailable`.
- **Temporary tunnel host:** temporary localhost.run hostname can change; Render `OLLAMA_BASE_URL` must be updated if the tunnel restarts.

### Security failures / risks

- **No authorization bypass found in tested controls:** gateway allow/deny/approval/reject/replay checks and tenant isolation checks passed; Test Lab 13/13 passed.
- **Keys exposed in chat:** the user-supplied GitHub PAT, Resend key, Gemini key, and Ollama Cloud key were pasted into the conversation and should be rotated after the demo. They were applied to Render environment only, not written to this repo/report, and were not echoed here.
- **Demo login enabled:** `ALLOW_DEMO_LOGIN=true` with known demo accounts is live on the public deployment; acceptable for a demo, but disable or rotate after the demo.
- **`GOOGLE_API_KEY` unused:** present in Render environment but not consumed by code; avoid assuming it enables Gemini/Google Workspace.
- **Ollama Cloud key vs local proxy token:** the supplied Ollama key authenticates against Ollama Cloud, not the local proxy; the local proxy retains its own `OLLAMA_AUTH_TOKEN`. The local proxy enforces bearer auth and rejects unauthenticated calls (verified 401).
- **No real email delivered:** Resend is not fully verified; do not claim email delivery until a domain is verified and a real send is explicitly performed.
- **Audit external anchoring:** hash chain is valid but no signed anchors exist yet (`anchors.checked: 0`), so verification is internal to the app database.

### Pre-demo actions (recommended)

1. Keep the local Ollama host, authenticated proxy (`127.0.0.1:11435`), and localhost.run tunnel running if Ollama will be shown; otherwise demo OpenRouter + Gemini only. Re-test Ollama shortly before the demo.
2. Decide whether to keep `RESEND_FROM_EMAIL=onboarding@resend.dev`; verify a sender domain in Resend before showing real email delivery, or present Resend honestly as `configured_untested`.
3. Fix or explain the Workspace page: either install the LangGraph dependency / configure a live workspace planner, or align the demo-mode notice with the active live provider so it does not say "no API key" while OpenRouter is live.
4. Warm the Render API before the demo to avoid free-tier cold start delay; confirm `/api/v1/system/health` is 200.
5. Rotate the exposed GitHub, Resend, Gemini, Ollama Cloud, and OpenRouter keys after the demo; do not commit secrets.
6. Disable demo login or restrict access after the demo; review the database `0.0.0.0/0` inbound rule and plan for PostgreSQL expiry on January 14, 2027.
7. Optionally create a signed audit anchor checkpoint before the demo if external-anchor verification will be demonstrated.

### Limitations of this audit

- No real outbound email was sent; Resend delivery and SMTP fallback remain unverified.
- Google Workspace OAuth flow was not tested end-to-end because client credentials are absent.
- Slack, MCP, and browser automation were verified only as disconnected/not implemented.
- Gemini was verified by persisted provider live call and direct inference probes; no full Gemini-planned agent run was executed in this audit window.
- Ollama verification is point-in-time and depends on a temporary local tunnel; it is not durable cloud availability.
- Audit log inspection used the Render dashboard "last hour" view; only the visible window was checked.
- This report is a local file and was not committed or pushed.
