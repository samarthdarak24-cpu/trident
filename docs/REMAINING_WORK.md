# REMAINING WORK — EVIDENCE-BASED AUDIT

Date: 2026-12-14. Scope: the existing FastAPI + React AIGuard platform. No rebuild. This checklist was produced by
reading `FINAL_REPORT.md`, `IMPLEMENTATION_PLAN.md`, `AGENT_ARCHITECTURE.md`, `AGENT_RUNTIME.md`,
`MCP_INTEGRATIONS.md`, `SECURITY.md`, `EVALUATOR_GUIDE.md`, `DEPLOYMENT.md`, and the corresponding implementation.

## Environment probe (values not printed)

| Item | Observed |
|---|---|
| `GEMINI_API_KEY` | absent |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI` / `GOOGLE_REFRESH_TOKEN` | absent |
| `GITHUB_TOKEN` | absent (public API still works) |
| `MCP_SERVER_COMMAND` | absent |
| `ENCRYPTION_KEY` / `ANCHOR_KEY` | absent (dev fallback key in use) |
| `SMTP_HOST` | absent |
| Python modules | `google-genai`, `google-auth`, `mcp`, `cryptography`, `httpx` present; `googleapiclient` absent; Playwright Python absent in `.venv-agt` |
| Browser | Google Chrome 158 launches headlessly and rendered a DOM probe; Playwright Python still needs installing. Older Application Control blocker did **not** prevent this probe |

Absence of a variable is a genuine external dependency, not a reason to fake a connection.

## 1. What currently works (verified)

| Capability | Evidence |
|---|---|
| Auth, registration, tenants, roles, approvals, audit chain | 48 backend tests pass; tenant-isolation regression included |
| GitHub public REST tools | Real API calls, re-fetch verification, receipts and evidence in tests |
| Agent lifecycle, sandbox planner, plan validation, retries, cancellation, recovery | Unit/integration tests and persisted run events |
| Approval-bound execution | Pause, approve once, reject, replay `409` tested |
| SSE audit and run event tails | Persisted rows, `Last-Event-ID`, heartbeats; reconnection logic present, dedicated reconnect test still to add |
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

* Gemini adapter: `generate_plan`, structured JSON parsing and `final_answer` are implemented; no key exists, so no
  real request was sent. Plan parser has unit coverage.
* MCP Python SDK discovery: tested against a local server; no invocation or admin approval workflow exists.
* Optional OpenTelemetry spans and webhook HMAC helper: code present, no live exporter/receiver test.
* `recover_stale_runs()`: implemented, no restart-during-long-task workflow test yet.

## 5. Disconnected placeholders

* Google Workspace / Gmail: provider row and status text exist; no OAuth flow, token storage or Gmail tools.
* Slack: provider row only.
* MCP tools: status/discovery only; approved execution is missing.
* Browser tool: adapter exists but is not registered unless `ENABLE_BROWSER=true`; Playwright Python missing.
* Email delivery service, external secret manager, external WORM audit anchor: not configured.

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

## 8. Work checklist (updated after implementation pass)

| # | Item | Status |
|---|---|---|
| 1 | Audit and this checklist | DONE |
| 2 | Honest AI provider status page (connected+tested / configured untested / disconnected / auth failure / rate limit / unavailable / sandbox) | IMPLEMENTED (`/app/providers`, `/providers`); tested in sandbox/disconnected states |
| 3 | Gemini live configuration instructions + credential-gated live test | IMPLEMENTED; live test BLOCKED BY CREDENTIALS (`GEMINI_API_KEY` absent) |
| 4 | Google OAuth connect/callback/refresh/revoke/disconnect + encrypted tokens | IMPLEMENTED; live consent/refresh BLOCKED BY CREDENTIALS |
| 5 | Gmail tools: list/get/search/create draft/send + approval-bound send + provider verification | IMPLEMENTED (official REST, approval policy, re-fetch verification); live delivery BLOCKED BY CREDENTIALS |
| 6 | MCP server allowlist, discovery persistence, admin tool approval, governed execution, receipts | IMPLEMENTED AND LIVE-TESTED against local MCP server |
| 7 | Evaluator groups A–H and richer evidence labels | IMPLEMENTED; evidence endpoint + UI labels |
| 8 | Integration Centre provider status detail (auth, scopes, tools, health, errors) | IMPLEMENTED |
| 9 | Event protocol documentation + reconnection test | DONE (`docs/EVENT_PROTOCOL.md`, reconnect test passes) |
| 10 | Playwright install, safe browser launch proof, screenshots/logs | IMPLEMENTED AND LIVE-TESTED with system Chrome 158 (probe + example.com extraction/screenshot) |
| 11 | Production secret/evaluator/demo/CORS hardening and revocation | IMPLEMENTED (startup guard, logout-all, password-change revocation, SMTP, retention script) |
| 12 | Integration tests marked `integration`; live workflow checklist with BLOCKED markers | DONE (`docs/LIVE_WORKFLOWS.md`, 65 passed / 1 skipped) |
| 13 | Final report with required per-feature statuses | DONE (`docs/FINAL_REPORT.md`) |

## Do not claim

No live Gemini run, Gmail delivery, OAuth token refresh, MCP execution or Playwright browser automation may be
reported as tested until the corresponding credential/config probe and live test actually pass. Synthetic sandbox
results must never be presented as real company operations.
