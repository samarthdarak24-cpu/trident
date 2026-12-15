# REMAINING WORK — EVIDENCE-BASED AUDIT

Date: 2026-12-15 (final live-verification update). Scope: the existing FastAPI + React AIGuard platform. No rebuild. This checklist was produced by
reading `FINAL_REPORT.md`, `IMPLEMENTATION_PLAN.md`, `AGENT_ARCHITECTURE.md`, `AGENT_RUNTIME.md`,
`MCP_INTEGRATIONS.md`, `SECURITY.md`, `EVALUATOR_GUIDE.md`, `DEPLOYMENT.md`, and the corresponding implementation.

## Environment probe (values not printed)

| Item | Observed |
|---|---|
| `GEMINI_API_KEY` | present in process config (structured probes rate-limited 429/504 free tier; final journey uses OpenRouter) |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | absent — Gmail OAuth blocked |
| `GOOGLE_REDIRECT_URI` | present locally (value not printed); `GOOGLE_API_KEY` present but is **not** OAuth |
| `GITHUB_TOKEN` | absent (public API works within unauthenticated limits: core 60/hour, search 10/min) |
| `MCP_SERVER_COMMAND` | set locally to the repository demo server with an exact `MCP_ALLOWED_COMMANDS` entry |
| `ENCRYPTION_KEY` / `ANCHOR_KEY` | configured locally (44/64 chars) |
| `SMTP_HOST` | absent |
| `OPENROUTER_API_KEY` | present; tenant-selected `openrouter/free` live-verified `connected_tested`, `FREE_ONLY_MODE=true` |
| Ollama | 0.40.22 running locally; `qwen3.5:4b` (3.3 GB) installed and live-verified via UI run `run-3fa80f42`; generation latency seconds–tens of seconds on this laptop |
| Python modules | `google-genai`, `google-auth`, `mcp`, `cryptography`, `httpx`, Playwright present in `.venv-agt`; `googleapiclient` absent; OPA binary absent from PATH |
| Browser | Google Chrome 158 launches headlessly and drove the real UI journey (login → providers → agent runs); Playwright installed in `.venv-agt` |

Absence of a variable is a genuine external dependency, not a reason to fake a connection.

## 1. What currently works (verified)

| Capability | Evidence |
|---|---|
| Auth, registration, tenants, roles, approvals, audit chain | **89 backend tests passed, 1 skipped** (final full suite); tenant-isolation regressions included |
| GitHub public REST tools + live OpenRouter planning | Real calls end-to-end in the browser: fresh UI task `run-cb3fa77a` COMPLETED (`openrouter/free`, live final answer, verified receipt, 6336 tokens, cost 0); API run `run-f01493d3`; honest rate-limit failure `run-4cf46485` |
| Governed MCP execution (local demo server) | Direct-gateway deny/allow/revoke with invocation deltas 0/+1/0 (`req-18e87939`/`req-4ffeaac4`/`req-94ff8125`); live-planner run `run-eaa371df` verified receipt |
| Agent lifecycle, sandbox planner, plan validation, retries, cancellation, recovery | Unit/integration tests and persisted run events |
| Approval-bound execution | Pause, approve once, reject, replay `409` tested |
| SSE audit and run event tails | Persisted rows, `Last-Event-ID` replay verified (`run-cb3fa77a`: ready frame `head:17`, `replayed_from:16`, then event 17; `ag_ui_compliant:false`) |
| Tenant-scoped gateway/reads/aggregates/catalogue/health | `/gateway/execute|evaluate`, action-request reads, audit verify/anchor/list, reports, dashboard aggregates, `/tools` + `/agents` (registry), `/integrations`, `/workspace` lists and `/system/health` all filter by the caller's org (derived server-side from the session); public health is service-only. Regressions: `test_gateway_execute_is_tenant_scoped`, `test_action_request_read_is_tenant_scoped`, `test_dashboard_reports_and_audit_are_tenant_scoped`, `test_tools_integrations_workspace_are_tenant_scoped`, `test_public_health_discloses_no_tenant_data` |
| Evaluator workspace | Isolated tenant, 5 scenarios, custom tasks, history, reset tested |
| Frontend build | Vite production build passes |
| Chrome headless launch | `--headless=new --dump-dom` rendered real DOM |

## 2. What works only in sandbox mode

* Default planning: `model_mode=sandbox`, planner `sandbox` or `sandbox-fallback`; clearly labelled and never called
  live Gemini.
* `send_email`, `export_customers`, `get_ticket`, `search_customer`, `get_customer_details`,
  `read_external_document` are **synthetic** tools backed by the original simulator. No real email is sent.
* The evaluator’s email-approval scenario proves the approval mechanism, not real Gmail delivery.
* Reset/verification email delivery is disabled; dev tokens are returned by the API.

## 3. What is a synthetic tool

`get_ticket`, `search_customer`, `get_customer_details`, `send_email`, `export_customers`, `read_external_document`
(`synthetic: true` in `app/tools/registry.py`). `create_report` is an internal AIGuard record, not an external
service. `browser_extract` is a real browser adapter but remains disabled until explicitly configured and tested.

## 4. Implemented but not live-tested

* Gemini adapter: `generate_plan`, structured JSON parsing and `final_answer` are implemented; the key is present
  but structured live probes were rate-limited (429/504 free tier), so no live Gemini plan is claimed. The verified
  live planner is the tenant-selected OpenRouter provider. Plan parser has unit coverage.
* MCP Python SDK discovery **and** governed execution: live-tested only against the repository's local demo server
  (discovery, approval, ALLOW/DENY proof, receipts). No third-party SaaS MCP server has been connected.
* Optional OpenTelemetry spans and webhook HMAC helper: code present, no live exporter/receiver test.
* `recover_stale_runs()`: implemented and test-covered; no OS-level kill during an active multi-step network task.
* `browser_fill_form`: implemented behind approval; not live-tested.
* Resend: adapter implemented; no verified sender/recipient, so no delivery is claimed.

## 5. Disconnected placeholders

* Google Workspace / Gmail: OAuth start/callback, encrypted token storage and Gmail tools are implemented;
  live consent/read/search/draft/send remains **BLOCKED BY CREDENTIALS** (no client id/secret, no test account).
  The Gmail integration test skips cleanly until credentials exist.
* Slack: provider row only; not implemented.
* MCP tools: discovery + admin-approved governed execution implemented and live-tested against the local demo
  server only.
* Browser tool: adapter implemented and **enabled locally** (`ENABLE_BROWSER=true`, allowlist
  `example.com`) and live-tested (probe/extract/screenshot/approval gate); keep disabled or narrowly
  allowlisted outside a safe test environment.
* Email delivery service (SMTP/Resend verification), external secret manager, external WORM audit anchor: not configured.
* Tool catalogue/assignment surfaces (`/tools`, `/agents`, `/integrations`, `/workspace` lists) and
  `/system/health` are tenant-scoped as of 2026-12-15; public health returns service checks only.

## 6. External credentials required

| Operation | Missing credentials/config |
|---|---|
| Live Gemini planning | `GEMINI_API_KEY` (`GEMINI_MODEL` optional) |
| Google OAuth / Gmail | OAuth client id + secret, redirect URI, test-account consent |
| Gmail token refresh | Refresh token from OAuth flow; encryption key in production |
| MCP | Trusted `MCP_SERVER_COMMAND` and exact tool allowlist |
| SMTP recovery emails | SMTP host/credentials |
| Production secrets | `ENCRYPTION_KEY`, `ANCHOR_KEY`, strict `CLIENT_ORIGIN`, HTTPS cookie settings |
| Edge rate limiting / WORM anchoring | Deployment infrastructure |

## 7. Security findings to address

1. `EVALUATOR_PASSWORD` has a code default; production must refuse weak/unset evaluator credentials.
2. `ALLOW_DEMO_LOGIN` can be forced true by explicit env value even in production (`config.py`); production should
   reject it outright.
3. `ANCHOR_KEY` also has a dev default; production should fail closed.
4. Reset/verification tokens are returned in API responses outside production — correct for dev, unsafe if deployed
   with `AIGUARD_ENV` misconfigured; needs startup warnings/guard.
5. MCP command comes from env and is parsed with `shlex`; needs explicit trusted-admin allowlisting and no shell.
6. Discovered MCP tools must never become executable without admin approval, tenant registration and risk assignment.
7. Gmail OAuth tokens must be encrypted, scoped minimally and revocable; secrets must stay out of prompts, logs, audit
   and model context.
8. Browser SSRF protection exists (`assert_public_url`) but Playwright launch/session/screenshot paths need live proof.
9. Event stream is **not** AG-UI 1.0 compliant. Official AG-UI uses `RUN_STARTED`, `RUN_FINISHED`, `RUN_ERROR`,
   `TOOL_CALL_START/ARGS/END/RESULT`, `STEP_STARTED/FINISHED`, `threadId`, `runId`, etc. Current code uses custom
   `RUN_CREATED`, `TOOL_CALL`, `TOOL_RESULT`, `eventId`, `sequence`, `data`. It must be documented as
   **AIGuard custom SSE**, not claimed as full AG-UI compliance.
10. No independent security review/penetration test; do not claim one.
11. FIXED 2026-12-15: `/tools`, `/agents`, `/integrations`, `/workspace` catalogue/status lists and
    `/system/health` were global. They are now tenant-scoped by the session principal (org derived
    server-side, never from caller input); public health returns service-level checks only, while
    authenticated callers see only their own tenant's counts/invocations. Regression:
    `test_tools_integrations_workspace_are_tenant_scoped` + `test_public_health_discloses_no_tenant_data`.
12. FIXED 2026-12-15 (audit): SQLite write lock held across provider network calls caused concurrent
    `database is locked` 500s. `build_plan`/`generate_final_response` commit before provider calls;
    busy timeout 30 s. **Restart the backend to apply live** (the running 9010 process predates it).
    Note: long provider calls still occupy a request thread; MOVE to Postgres for concurrent write load.

## Limitations classification (2026-12-15)

| Limitation | Class | Needed now? | Safest minimal approach | Verification |
|---|---|---|---|---|
| Official AG-UI 1.0 compatibility | Optional interoperability | No — custom SSE works and is honestly labelled `ag_ui_compliant:false` | Keep custom SSE; add a spec-tested AG-UI adapter only if a client/judging requirement demands it | Test against the official AG-UI spec before any compliance claim |
| Gmail OAuth + real send | Credential-dependent | No for the core demo (simulator clearly labelled) | Configure OAuth client + dedicated test account; least-privilege scopes; approval bound to exact recipient/subject/body/action | Callback + encrypted-token check, real read/search/draft, provider message ID |
| GitHub API rate limits (no `GITHUB_TOKEN`) | Operational | No — public API works within limits | Honest failure + Retry (already); set `GITHUB_TOKEN` to raise limits; OpenRouter 429s similarly surface explicitly with no paid fallback | Rate-limited run fails honestly (`run-4cf46485`); successful runs after reset |
| OPA adapter | Deferred | No — native evaluator is authoritative; OPA binary absent | Document Rego mapping only; never claim OPA decisions | Install binary + adapter tests before enabling |
| OS-kill recovery during active run | Deferred (chaos test) | No for demo | Stale-run recovery already test-covered; run a kill test in staging | Kill backend mid-run; assert no duplicate execution after restart |
| Frontend bundle >500 kB warning | Deferred (performance) | No | Code-split later if needed; build passes | Build size check after splitting |
| External tamper-resistant audit anchoring | Infrastructure | No for local demo | In-DB signed anchors exist; ship anchors to WORM/object-lock storage in production | Verify anchor chain after external anchoring |
| OpenRouter free-model 429 | Operational (not a code defect) | No | Explicit UI error + retry; never auto-switch to a paid model (`FREE_ONLY_MODE`) | Provider page shows rate-limit state honestly |

## 8. Work checklist (updated after implementation pass)

| # | Item | Status |
|---|---|---|
| 1 | Audit and this checklist | DONE |
| 2 | Honest AI provider status page (connected+tested / configured untested / disconnected / auth failure / rate limit / unavailable / sandbox) | IMPLEMENTED (`/app/providers`, `/providers`); tested in sandbox/disconnected states |
| 3 | Gemini live configuration instructions + credential-gated live test | IMPLEMENTED; structured probes RATE-LIMITED (429/504 free tier) — live Gemini plan not claimed; verified live planner is OpenRouter |
| 4 | Google OAuth connect/callback/refresh/revoke/disconnect + encrypted tokens | IMPLEMENTED; live consent/refresh BLOCKED BY CREDENTIALS |
| 5 | Gmail tools: list/get/search/create draft/send + approval-bound send + provider verification | IMPLEMENTED (official REST, approval policy, re-fetch verification); live delivery BLOCKED BY CREDENTIALS |
| 6 | MCP server allowlist, discovery persistence, admin tool approval, governed execution, receipts | IMPLEMENTED AND LIVE-TESTED against local MCP server |
| 7 | Evaluator groups A–H and richer evidence labels | IMPLEMENTED; evidence endpoint + UI labels |
| 8 | Integration Centre provider status detail (auth, scopes, tools, health, errors) | IMPLEMENTED |
| 9 | Event protocol documentation + reconnection test | DONE (`docs/EVENT_PROTOCOL.md`, reconnect test passes) |
| 10 | Playwright install, safe browser launch proof, screenshots/logs | IMPLEMENTED AND LIVE-TESTED with system Chrome 158 (probe + example.com extraction/screenshot) |
| 11 | Production secret/evaluator/demo/CORS hardening and revocation | IMPLEMENTED (startup guard, logout-all, password-change revocation, SMTP, retention script) |
| 12 | Integration tests marked `integration`; live workflow checklist with BLOCKED markers | DONE (`docs/LIVE_WORKFLOWS.md` final-code section; full suite **89 passed / 1 skipped**, Gmail test skips cleanly without credentials) |
| 13 | Final report with required per-feature statuses | DONE (`docs/FINAL_REPORT.md`) |

## Do not claim

No live Gemini structured plan, Gmail delivery, OAuth token refresh, Resend/SMTP delivery, OPA decision or
official AG-UI 1.0 compliance may be reported as tested until the corresponding credential/config probe and
live test actually pass. MCP execution is live-tested **only** against the repository's local demo server.
Synthetic sandbox results must never be presented as real company operations.

---

## Update — 2026-12-15 ordered live verification

Verified in this order (details and timestamps in `docs/LIVE_WORKFLOWS.md`):

1. **Provider UI test** — OpenRouter `openrouter/free` returned `connected_tested` from the website with a persisted live test (`checked_at=2026-12-15T11:56:12.803Z`); `FREE_ONLY_MODE=true`.
2. **GitHub task via UI** — `run-cc2d58ef` COMPLETED: live OpenRouter plan → `github_research_readme` `ALLOW / WITHIN_ASSIGNED_SCOPE` → real GitHub README → `verified` receipt → grounded live final answer (6183 tokens, cost 0, 11690 ms).
3. **Policy enforcement** — approved `echo_ticket` executed through the gateway (`run-bf6008f7`); unapproved `customer_lookup` denied `UNKNOWN_TOOL` (audit #79, zero invocations); revoked `echo_ticket` denied `TOOL_DISABLED` (audit #80, zero invocations) and a live-model run naming it failed without execution (`run-6f743ced`). Tool restored afterwards.
4. **Live UI events** — ordered 13-event lifecycle observed; deep link `/app/runs?run=run-96b3b789`; hard refresh and Reconnect kept exactly 13 persisted events (no duplicates); SSE replay `?last=10` returned only 11–13. Custom SSE only; no AG-UI 1.0 claim.
5. **Gmail** — still **BLOCKED BY CREDENTIALS** (`google_workspace` `disconnected`; OAuth start returns the exact missing-variable message). Scopes `gmail.readonly` + `gmail.compose` are configured; setup steps are in `docs/PROVIDER_CONFIGURATION.md` and `docs/LIVE_WORKFLOWS.md`. No simulated delivery is presented as Gmail.

No new implementation gaps were found in this pass; no paid fallback, fabricated event or fake success was used.


## Ultimate audit update

Verified remaining items: Gmail OAuth (BLOCKED BY CREDENTIALS), Resend sender/recipient (BLOCKED BY CONFIGURATION), GITHUB_TOKEN (rate limit 403), Gemini quota (429), owned HTTPS form page for browser_fill_form, PostgreSQL deployment, OPA, external WORM anchor, official AG-UI 1.0, independent security review. Fixed: browser multi-match selector, dashboard and approvals mobile overflow. No FAIL statuses remain in the final suite.
