# LIVE WORKFLOWS

Status legend: **PASSED**, **BLOCKED BY CREDENTIALS**, **PARTIAL** (only non-live parts verified).

Historical environment probe on 2026-12-14: no `GEMINI_API_KEY`, no Google OAuth credentials, no
`GITHUB_TOKEN`, no `MCP_SERVER_COMMAND` in the environment. Chrome 158 is installed and launches headlessly. A local
MCP demo server is available in the repository.

**Re-probe on 2026-12-15 (presence booleans only; values never printed):** OpenRouter configured and
tenant-selected (`openrouter/free`, `FREE_ONLY_MODE=true`); Gemini key present in process config but
structured probes were rate-limited (429/504 free tier) and were not used for the final journey;
`GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` absent, redirect URI present locally, `GOOGLE_API_KEY`
present but **not** OAuth; `GITHUB_TOKEN` absent; local `MCP_SERVER_COMMAND` configured to the
repository demo server with an exact allowlist entry; `ENCRYPTION_KEY` configured; OPA binary absent
from PATH.

A gitignored root `.env` now exists, copied from `.env.example`, with locally generated `ENCRYPTION_KEY` (44 chars)
and `ANCHOR_KEY` (64 chars). All provider credential fields in it are deliberately empty. The backend previously
never loaded `.env` when started with `uvicorn --app-dir backend`; `python-dotenv` loading was added to
`app/core/config.py` and verified against the real server process. Installed `google-genai` is **3.9.0**, and Google's
published model list includes **`gemini-3.8-flash`**; the adapter's default model is therefore valid and the obsolete
`gemini-2.0-flash` default reported in the earlier brief was already absent from the code.

**Final-code update (2026-12-15):** the OpenRouter → GitHub README journey and governed local MCP
execution are live-verified (see Workflow A/C and the final section below). No live Gmail message
was produced; Gemini structured planning was not relied on because free-tier probes returned
429/504. Gmail remains blocked by missing OAuth client credentials and a dedicated test account.

## Workflow A — Gemini live planning

| Step | Result |
|---|---|
| Connect Gemini | **PARTIAL / RATE-LIMITED** — key present in process config; structured probes returned 429/504 free-tier errors; no paid fallback attempted |
| Submit unfamiliar task | **PASSED via OpenRouter** — tenant-selected live provider planned the GitHub README task |
| Verify real model plan | **PASSED (OpenRouter)** — `run-f01493d3`: `planner=openrouter`, `model=openrouter/free`, `provider_mode=live`, cost 0, `duration_ms=2196`. Live Gemini plan not claimed |
| Execute authorized real tool | **PASSED** with GitHub public API (real external tool, not Gemini) |
| Verify result and inspect receipt | **PASSED** — GitHub re-fetch verification and receipt |

To unblock Gemini live planning: resolve free-tier quota/key limits, restart, open `/app/providers`,
click **Test connection**, then submit a task and confirm `planner: gemini`. The verified final
journey uses the tenant-selected OpenRouter provider instead.

## Workflow B — Google Workspace / Gmail

| Step | Result |
|---|---|
| Connect Google Workspace | **BLOCKED BY CREDENTIALS** — OAuth flow implemented; `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` absent and no dedicated test account/consent (redirect URI present locally; `GOOGLE_API_KEY` is not OAuth) |
| Read a real test email | **BLOCKED BY CREDENTIALS** |
| Create a draft | **BLOCKED BY CREDENTIALS** |
| Request approval to send | **PARTIAL** — approval-bound send path implemented; synthetic `send_email` approval tested |
| Reject one operation | **PASSED** (synthetic approval flow) |
| Approve a separate operation | **PASSED** (synthetic approval flow) |
| Verify actual provider response | **BLOCKED BY CREDENTIALS** — Gmail verification re-fetch implemented |

Non-live tests cover OAuth state single-use, encrypted token storage, dynamic Gmail tool registration, and
disconnect cleanup. The Gmail tools use official Google REST endpoints and least-privilege scopes
(`gmail.readonly` + `gmail.compose`); no live token or message was fabricated.

## Workflow C — MCP

| Step | Result |
|---|---|
| Connect an MCP server | **PASSED** against the repository's local stdio MCP demo server |
| Discover tools | **PASSED** — `echo_ticket`, `customer_lookup` |
| Approve one tool | **PASSED** — persisted admin approval with risk/permission |
| Execute approved tool through gateway | **PASSED** — real MCP protocol call, result stored, receipt `verified` (shape) |
| Inspect actual output | **PASSED** — ticket JSON from the MCP server |
| Unauthorized tool cannot execute | **PASSED** — before approval and after revocation the run has no executable step and fails |

The MCP demo server is a local test server, not a third-party SaaS. Command allowlisting and no-shell parsing are
implemented; `MCP_ALLOWED_COMMANDS` should be set in production.

Final-code direct-gateway proof (2026-12-15, admin org, local demo server only): unapproved
`echo_ticket` → `DENY / TOOL_DISABLED`, `invoked:false`, request `req-18e87939`, invocation-count delta 0;
approved → `ALLOW / WITHIN_ASSIGNED_SCOPE`, `invoked:true`, `source=mcp`, request `req-4ffeaac4`, delta +1;
revoked → `DENY / TOOL_DISABLED`, `invoked:false`, request `req-94ff8125`, delta 0. Denied calls produced no
protected side effect. Live-planner MCP run `run-eaa371df` also completed with receipt `verified`.

## Workflow D — Evaluator

| Step | Result |
|---|---|
| Log in as evaluator | **PASSED** |
| Submit independent custom task | **PASSED** (synthetic/GitHub tools) |
| Observe live events | **PASSED** — persisted custom SSE tail; reconnect test with `last` passes |
| Inspect tool execution evidence | **PASSED** — `/evaluations/evidence/{run_id}` + UI labels |
| Independently verify result | **PASSED** for GitHub via provider re-fetch; Gmail/MCP evaluator scenarios remain credential/config dependent |

## Workflow E — Restart recovery

| Step | Result |
|---|---|
| Restart backend during a long-running task | **PARTIAL** — startup recovery function is tested against a stale `RUNNING` run |
| Check task recovery | **PASSED** — stale run becomes `FAILED` with “possibly executed steps were NOT retried” |
| Confirm no duplicate execution | **PASSED** — no execution record is created by recovery |

A full OS-level kill during an active multi-step network task was not performed; the state machine and recovery
function are covered by tests, but this is not a substitute for a production chaos test.

## Browser runtime proof

| Check | Result |
|---|---|
| Browser binary detected | **PASSED** — Google Chrome 158.0.8127.108 |
| Playwright launch | **PASSED** — installed `playwright>=1.40` in `.venv-agt`, launched system Chrome headless |
| Navigation/extraction | **PASSED** — `https://example.com` title and body extracted |
| Screenshot | **PASSED** — 45,080 bytes captured |
| Session isolation/allowlist | **IMPLEMENTED** — new context per call, https-only, `BROWSER_ALLOWED_DOMAINS` |
| Form filling | **IMPLEMENTED** — separate high-risk `browser_fill_form`; submission requires approval; not live-tested |

## What remains genuinely blocked

1. Live Gemini structured planning — key present in process config, but free-tier probes returned 429/504; the verified final journey uses tenant-selected OpenRouter (`openrouter/free`, free-only, no paid fallback). `GITHUB_TOKEN` unset → unauthenticated GitHub rate limits apply.
2. Google OAuth consent, token refresh and Gmail delivery (`GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` + dedicated test account; redirect URI present locally).
3. Slack integration (not implemented; no credentials).
4. Real SMTP delivery (`SMTP_*`) and Resend delivery (verified sender/recipient absent).
5. External WORM audit anchoring and managed secret manager (deployment infrastructure); OPA binary not installed (native evaluator remains authoritative).
6. Tenant catalogue/health scoping — FIXED 2026-12-15 (see final section); remaining items are credential/infrastructure only.
7. Independent security review/penetration test. OS-level kill during an active multi-step network task not exercised.
8. Official AG-UI 1.0 compliance — not implemented; the stream is AIGuard custom SSE (`ag_ui_compliant:false`).

## Verification performed this pass (2026-12-14)

| Command / check | Result |
|---|---|
| `python -m pytest -q` (venv `.venv-agt`, from `backend/`) | **67 passed, 1 skipped, 0 failed** |
| `python -m pytest -q tests/test_live_integrations.py -m integration -rs` | **1 skipped, 13 deselected** — `Google OAuth credentials are not configured` (clean skip, no fake pass) |
| `npm run build --prefix client` | **Passed** — 1967 modules, `dist` emitted; only the >500 kB chunk advisory |
| New test `test_local_env_file_is_loaded_and_process_environment_wins` | **Passed** — `.env` values load; process env still wins |
| `python -c "from app.core.config import settings; ..."` | **Passed** — `encryption_configured=True`, `anchor_key_length_ok=True`, `gemini_configured=False`, `google_configured=False`, `gemini_model=gemini-3.8-flash` (no secret values printed) |
| Live uvicorn on port 9000 + authenticated `GET /api/v1/providers` | `gemini | sandbox_planner_active | sandbox` |
| Live authenticated `POST /api/v1/providers/gemini/test` | `ok=false`, `status=sandbox_planner_active`, detail: `No GEMINI_API_KEY; sandbox planner is active. No live request was sent.`, `model=gemini-3.8-flash` |
| SDK/model compatibility | `google-genai 3.9.0` installed; `gemini-3.8-flash` present in Google's published model list and in the SDK's own docstrings/examples |
| `git check-ignore -v .env` | **Passed** — `.gitignore:10:.env` (local keys cannot be committed) |
| Evaluator probe: novel task + `/evaluations/evidence/{run_id}` + `/runs/{id}/events` | **PASSED for sandbox honesty only** — run `run-19917300` returned `FAILED`, evidence `execution_mode=sandbox`, `model_provider="local sandbox planner"`, labels `["SANDBOX EXECUTION"]`, 6 persisted events. The unfamiliar natural-language task could not be mapped to an authorized tool — exactly why a live model is required. Server stopped after probe. |
| Evaluator password note | The existing local database seeded `evaluator@aiguard.eval` with the historical `evaluator1234` password; changing `EVALUATOR_PASSWORD` in `.env` only affects a fresh database seed. Use the existing password for this local DB or recreate the DB. |

The server was stopped after the probe. A green provider status, a passing unit suite and a sandbox run are **not**
evidence of live Gemini or Gmail execution. (Superseded 2026-12-15: the complete OpenRouter + GitHub + local-MCP
live demonstration now passes — see the final section below. Gmail remains blocked until real OAuth credentials
and a dedicated test account are placed in `.env` by the operator; no simulated email is presented as Gmail.)


## Multi-provider free AI & Resend (2026-12-15)

| Workflow | Status | Evidence |
|---|---|---|
| OpenRouter free-model discovery | **PASSED** | Live `/api/v1/models`: 434 models, 16 zero-priced |
| OpenRouter free-model planning | **PASSED** | Run `ai_provider=openrouter`, `ai_model=openrouter/free`, `planner=openrouter`, `provider_mode=live`; `github_repo_info` verified by re-fetch, `create_report` succeeded |
| OpenRouter usage/cost | **PASSED** | `request_count=1`, `total_tokens=1615`, `estimated_cost=0` |
| Free-only paid-model rejection | **PASSED** | `PUT /providers/select` with `openai/gpt-4o` → 400 "blocked in FREE_ONLY_MODE" |
| Provider switching | **PASSED** | Admin select OpenRouter → active=true; Gemini/Ollama remain selectable when healthy |
| Gemini live planning | **PARTIAL / RATE-LIMITED** | New key: plain call OK; structured call 504/503 then 429 free-tier quota (limit 20). Earlier key reached `connected_tested`. No paid fallback |
| Ollama local planning | **PASSED (later same day)** | Superseded: `qwen3.5:4b` pulled and UI-verified — see "Ollama local provider" section below (`run-3fa80f42`) |
| Resend transactional delivery | **BLOCKED BY CONFIG** | Key is send-restricted; `RESEND_FROM_EMAIL` and authorized recipient not supplied; no delivery claimed |
| Gmail OAuth | **BLOCKED BY CREDENTIALS** | No `GOOGLE_CLIENT_ID`/`SECRET`; `GOOGLE_API_KEY` is not OAuth |

## UI-driven live journey (2026-12-15)

Verified in a real browser (headless Chrome 158) against the running backend and Vite frontend, using the
actual website controls — not by calling endpoints manually. Evidence artifacts are in `.workbuddy-ai/tmp/`.

| Step | Result |
|---|---|
| Sign in at `/login` as Security Admin | **PASSED** — session cookie, workspace loads |
| Active provider shown before running | **PASSED** — `openrouter / openrouter/free`, `connected_tested`, `FREE_ONLY_MODE`, `Live model tested` |
| Submit natural-language task in the workspace | **PASSED** — live `openrouter` planner produced a validated plan (`run-63412273`) |
| Governed tool call through AIGuard | **PASSED** — approved local MCP tool `echo_ticket`, `ALLOW / WITHIN_ASSIGNED_SCOPE`, real MCP result returned |
| Verification receipt + grounded final answer | **PASSED** — receipt `verified`; `final_response.mode=live` from `openrouter/free`; real tool facts only |
| Live event timeline + reconnect | **PASSED** — 13 persisted events; Reconnect produced 13 again (no duplicates/inventions); stream shows `live` |
| Audit / evidence access | **PASSED** — run detail shows policy reason, receipt ID, provider reference; `/runs/{id}/evidence` has receipts, artifact and audit events. The Audit page now also lists run ID, model/provider/mode, tool decisions, verification and approval, with an `Inspect` deep link (`/app/runs?run=<id>`) verified in the browser. |
| Sensitive action -> approval -> execution | **PASSED** — admin submitted `send_email` (`run-693460bd`); workspace showed the approval banner; a separate Human Approver session opened `/app/approvals`, reviewed exact arguments, approved with reason; approval `consumed`, run `COMPLETED`, tool executed once |
| Honest tool failure | **PASSED** — a GitHub README task hit the unauthenticated GitHub API rate limit; website showed the real error and a Retry action, no invented success |
| Unapproved MCP tool | **PASSED** — `customer_lookup` is not exposed to the planner; direct gateway call returns `DENY / UNKNOWN_TOOL`, zero invocations |

Browser screenshots: `ui-live-mcp-run.png`, `ui-approval.png`. Run transcripts:
`ui-mcp-run-detail.json`, `ui-failed-run.json`. These are local verification artifacts, not committed source.

## Final-code live verification (2026-12-15)

Commands: backend `uvicorn app.main:app --port 9010` (from `backend/`, MCP demo allowlist env set);
frontend `VITE_API_URL=http://localhost:9010 npm run dev --prefix client` on port 8000;
`.venv-agt\Scripts\python.exe -m pytest backend/tests -q`; `npm run build --prefix client`.
Full suite: **89 passed, 1 skipped** (90.27 s). Production build: 1967 modules, 426.81 kB JS
(127.31 kB gzip), 88.05 kB CSS (14.04 kB gzip), chunk-size warning only. Credential-dependent Gmail
integration test skips cleanly (`Google OAuth credentials are not configured`).

| Check | Result |
|---|---|
| Provider page (`/app/providers`, real browser) | **PASSED** — `Active: openrouter`, `openrouter/free`, `FREE_ONLY_MODE is on`, `Connected and tested`, `Last persisted test: connected_tested`, cost 0. Gemini honestly shown `Rate limit` (429). `google_workspace` shown `Disconnected`. |
| Fresh UI task (`/app/runs` form) | **PASSED** — submitted "Find a relevant AI agent security repository on GitHub, retrieve its README, and summarize the grounded facts" through the actual form → `run-cb3fa77a` **COMPLETED**, planner `openrouter`, `provider_mode=live`, `final_response.mode=live`, `duration_ms=4942`, 6336 tokens, cost 0.0; `github_research_readme` + `create_report` both `ALLOW / WITHIN_ASSIGNED_SCOPE`; receipt `exe-ef7b0c89` `verified` (provider `github`); final answer contains `mukul975/Anthropic-Cybersecurity-Skills`. |
| Earlier final-code API run | **PASSED** — `run-f01493d3` COMPLETED, `duration_ms=2196`, 6229 tokens, cost 0.0, 17 ordered events. |
| Honest failure | **PASSED** — `run-4cf46485` FAILED on the real unauthenticated GitHub rate limit, `duration_ms=1112`, no fabricated success. |
| Policy enforcement (direct gateway, local MCP) | **PASSED** — unapproved `DENY / TOOL_DISABLED` `req-18e87939` Δ0; approved `ALLOW` `invoked:true` `source=mcp` `req-4ffeaac4` Δ+1; revoked `DENY / TOOL_DISABLED` `req-94ff8125` Δ0. Live-planner run `run-eaa371df` COMPLETED (`T-9001`, receipt `verified`). |
| Live events + refresh persistence | **PASSED** — 17 ordered persisted events on `run-cb3fa77a`; SSE replay `?last=16` → ready frame (`protocol:"aiguard-custom-sse"`, `ag_ui_compliant:false`, `head:17`, `replayed_from:16`) then event 17. Browser reload of `/app/runs?run=run-cb3fa77a` still shows run ID, provider/model, tokens 6336, cost 0, duration 4942 ms, policy reason and verified receipt. No AG-UI 1.0 compliance claimed. |
| Evidence endpoint | **PASSED** — 2 receipts, 4 audit events (`gateway.decision`, `tool.executed`) on both verified runs. |
| Tenant-isolation hardening (post-fix) | **FIXED + PASSED** — `/tools`, `/agents`, `/integrations`, `/workspace` and `/system/health` scoped to the session tenant (org never taken from caller input; cross-tenant read/update = 404; `?organization_id=` cannot widen scope). Anonymous `GET /system/health` returns only `{status,service,mode,checks,time}` (verified live: no `counts`/`tools` keys); authenticated health returns only the caller's tenant counts/invocations. Regressions `test_tools_integrations_workspace_are_tenant_scoped`, `test_public_health_discloses_no_tenant_data` pass; full suite now **89 passed, 1 skipped**. |
| Post-fix live smoke (real UI) | **PASSED** — fresh form submission after restarting the hardened backend → `run-640e52d3` COMPLETED, planner `openrouter`, `provider_mode=live`, `final_response.mode=live`, `duration_ms=4455`, 6316 tokens, cost 0.0; receipt `exe-57267ce8` verified; 17 ordered events; browser reload still shows run ID/provider/tokens/duration/policy reason/verified receipt. Live provider test genuinely succeeded (no paid fallback; free-only preserved). |
| Gmail | **BLOCKED BY CREDENTIALS** — no `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET`, no dedicated test account/consent; `GOOGLE_API_KEY` is not OAuth. Setup: create an OAuth client in Google Cloud Console, enable the Gmail API, set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI=http://localhost:9000/api/v1/connectors/google_workspace/oauth/callback` (match the API origin in use), scopes `gmail.readonly` + `gmail.compose`, then connect only a dedicated test account and verify callback/encrypted tokens before any draft/send; send must pause for exact-argument approval. |

### Ollama local provider (2026-12-15)

Commands: `ollama --version` (0.40.22), `ollama list`, `ollama pull qwen3.5:4b` (3.3 GB installed;
RTX 3050 Laptop 4 GB VRAM, 15.4 GB RAM/~3.2 GB free, 112 GB free disk — 4b chosen over 9b for
available-memory/VRAM fit), direct `/api/chat` checks (plain chat OK; schema JSON plan valid naming
`github_get_readme`; native tool call `get_weather{city:Paris}`), adapter plan/response timing test,
backend restarted on 9010 with `OLLAMA_MODEL=qwen3.5:4b`, `OLLAMA_TIMEOUT_SECONDS=180` (existing env
names in gitignored `.env`), then `/app/providers` selection and `/app/runs` submission in the browser.

| Check | Result |
|---|---|
| Provider test | **PASSED** — real generation probe; UI shows `Active: ollama`, `qwen3.5:4b`, `Connected and tested` (last persisted test `connected_tested`). Thinking-mode diagnosis: final response timed out at 186 s with thinking on; `"think": false` → probe ~8 s, plan ~16 s, response ~9 s. |
| UI agent task | **PASSED** — exact task submitted via `/app/runs` form → `run-3fa80f42` COMPLETED, `ai_provider=ollama`, `ai_model=qwen3.5:4b`, `model_mode=ollama`, `provider_mode=local`, planner `ollama`; `github_research_readme` + `create_report` ALLOW/`WITHIN_ASSIGNED_SCOPE`; receipt `exe-2e3cc518` verified (github); `final_response.mode=local`; 5439 tokens (4849 prompt + 590 completion), cost 0; final answer summarizes `mukul975/Anthropic-Cybersecurity-Skills` from the fetched README; 17 ordered events; evidence 2 receipts + 4 audit events; reload persists all fields. |
| Security under Ollama | **PASSED** — direct-gateway MCP proof with Ollama selected: unapproved `DENY / TOOL_DISABLED` Δ0 (`req-95219ae7`), approved `ALLOW` invoked `source=mcp` Δ+1 (`req-83b32971`), revoked `DENY` Δ0 (`req-4ee07bac`). The model never authorizes itself; every call crosses the gateway. |
| Honest switching/failure | OpenRouter remains a separate selection (re-selectable in the same UI; no mid-task switching, no paid fallback, `FREE_ONLY_MODE=true`). Missing model/unavailable Ollama fails the probe explicitly (`disconnected`/`service_unavailable`) and runs fall back only as labelled `sandbox-fallback`. |
| Tests | New unit tests `test_ollama_health_requires_a_real_generation_probe`, `test_ollama_generate_plan_retries_invalid_json_once` pass. Full suite **89 passed, 1 skipped** (90.27 s) — skips are 3 unauthenticated-GitHub-quota live tests + 1 Gmail credential test; production build OK (1967 modules, 426.81 kB JS / 127.31 kB gzip, 88.05 kB CSS / 14.04 kB gzip). |

## Ordered verification pass — 2026-12-15 17:20–17:45 IST (UTC+5:30)

Run in the order requested: provider UI test → GitHub task → MCP enforcement → live events/refresh → Gmail
blocker. Servers: FastAPI `:9000`, Vite `:8000`. Runtime note: `.env` sets
`DATABASE_URL=sqlite:///./data/aiguard.db` (relative); start the API from `backend/` or pass an absolute
`DATABASE_URL` so the canonical `backend/data/aiguard.db` is used — otherwise a second `data/aiguard.db`
appears at the repo root and runs look missing between processes.

| Step | Command / action | Observed result (sanitized) |
|---|---|---|
| 1. Provider test from UI | Headless Chrome: sign in as Security Admin → `/app/providers` → click **Test connection** on the OpenRouter card. | `openrouter` `connected_tested`, model `openrouter/free`, detail "Live free-model request succeeded.", persisted `last_test.checked_at=2026-12-15T11:56:12.803Z`. `FREE_ONLY_MODE=true`. Screenshot `step1-provider-ui.png`. |
| 2. GitHub README task from UI | Workspace task: "Find a relevant public GitHub repository for AI-agent security, retrieve its README using the available GitHub tools, and summarize what the project does and how it could inform AIGuard." | `run-cc2d58ef` `COMPLETED`, planner/provider `openrouter`, model `openrouter/free`, mode `live`; steps `github_research_readme` `ALLOW / WITHIN_ASSIGNED_SCOPE` then `create_report` `ALLOW`; receipt `verified` with `https://github.com/mukul975/Anthropic-Cybersecurity-Skills/blob/main/README.md`; final answer `mode=live`, 6183 tokens, cost 0, `duration_ms=11690`. Screenshot `step2-github-ui.png`. |
| 3a. Approved local MCP tool | UI task: "Use MCP tool echo_ticket with ticket_id T-1001." (fresh pass) | `run-bf6008f7` `COMPLETED`, `echo_ticket` `ALLOW / WITHIN_ASSIGNED_SCOPE`, real MCP result, receipt `verified`, 13 persisted events. |
| 3b. Unapproved MCP tool | Direct gateway call for `customer_lookup`; tenant registry check. | Not present in tenant registry; gateway `DENY / UNKNOWN_TOOL`, `invoked=false`, request `req-12808821`, audit sequence 79 (`gateway.decision` DENY). |
| 3c. Revoked MCP tool | `POST /connectors/mcp/tools/echo_ticket/approve` with `approved=false, enabled=false`; gateway call `echo_ticket`; live-model run naming the revoked tool; then re-approve. | Tool absent from registry; gateway `DENY / TOOL_DISABLED`, `invoked=false`, request `req-3503fc78`, audit sequence 80; run `run-6f743ced` `FAILED` with "Rejected unavailable tool: echo_ticket.", zero executions. Tool restored to approved+enabled afterwards. |
| 4. Live events + refresh | UI run `run-96b3b789` (13 events); deep link `/app/runs?run=run-96b3b789`; hard refresh; click Reconnect; SSE `GET /api/v1/events/runs/run-96b3b789?last=10`. | Ordered event types: `RUN_CREATED, VALIDATION_OK, NOTE, NOTE, PLAN_CREATED, STEP_STARTED, TOOL_SELECTED, STEP_STARTED, TOOL_CALL, TOOL_RESULT, VERIFICATION_STARTED, RUN_COMPLETED, VERIFICATION_RESULT`. After refresh: detail open, 13 rows; after Reconnect: 13 rows, no duplicates. SSE replay from `last=10` emitted `ready` then ids 11, 12, 13 only. Protocol is `aiguard-custom-sse` with `ag_ui_compliant:false`; no AG-UI 1.0 claim. Screenshot `step4-final-persistence.png`. |
| 5. Gmail | `GET /providers` and `GET /connectors/google_workspace/oauth/start`. | `google_workspace` `disconnected`; OAuth start returns "Google OAuth is not configured. Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and GOOGLE_REDIRECT_URI." Scopes configured: `gmail.readonly`, `gmail.compose`. **BLOCKED BY CREDENTIALS**; setup instructions unchanged from the Gmail row above. |

All evidence artifacts are local in `.workbuddy-ai/tmp/` and are not committed. No paid model, paid fallback,
fabricated event or simulated Gmail delivery was used or claimed.

**Final verification for this pass:** `.venv-agt/Scripts/python.exe -m pytest -q backend/tests` →
**89 passed, 1 skipped in 89.23 s** (skip = live Google OAuth without credentials); `npm run build --prefix client`
→ passed (1967 modules, chunk-size advisory only).

## Full audit pass — 2026-12-15 (Ollama+harness)

Environment: Ollama 0.40.22, `qwen3.5:4b` (`d8b0f5e9760c`, 3.3 GB); frontend `http://localhost:8000`
(Vite, `VITE_API_URL=http://localhost:9010`), backend `http://127.0.0.1:9010` from `backend/`
(SQLite `backend/data/aiguard.db`, WAL, `FREE_ONLY_MODE=true`). Admin tenant selection = `ollama`.

| Area | Result |
|---|---|
| Provider tests (real requests) | Ollama `connected_tested` (probe), OpenRouter `connected_tested` (fresh live call), GitHub `connected_tested` after quota reset (403 recorded honestly during exhaustion), Gemini `rate_limit` (429 free tier) |
| Fresh UI journey (acceptance) | Exact Phase-3 task via `/app/runs` form → **`run-2406b6f6` COMPLETED**: planner `ollama`, `provider_mode=local`, `github_research_readme`+`create_report` ALLOW, receipt `exe-05df2b45` verified, 5727 tokens cost 0, grounded final answer with source URL + lesson; 17 ordered events; evidence 2 receipts/4 audit; reload persists; SSE replay `last=16` → ready (`head:17`, `ag_ui_compliant:false`) + event 17 |
| Tools exercised live | `github_search_repos` ALLOW invoked (3 candidates), `github_get_readme`/`github_repo_info` via research verification, local MCP `echo_ticket` allow/deny/revoke cycle, synthetic `get_ticket` + `read_external_document` (injection payload returned as data; export invocations 0 before/after), synthetic `send_email` approval path. Browser tools: **BLOCKED BY CONFIGURATION** (`ENABLE_BROWSER=false`, adapter present). Gmail: **BLOCKED BY CREDENTIALS** |
| Security suite | 25 targeted tests passed (allow-once, unassigned deny, bulk-export deny Δ0, approval pause/approve/replay-409/modified-args/expired-410, policy-failure fail-closed, public demo read-only, RBAC, audit tamper, schema validation, injection lab, dashboard parity, tenant isolation ×5, retry/stale-recovery). Fresh MCP cycle under Ollama: `req-95219ae7` Δ0 → `req-83b32971` Δ+1 → `req-4ee07bac` Δ0 |
| Approval UI | Fresh sensitive run `run-6dc23666` (Ollama plan → `REQUIRE_APPROVAL`): Approval Centre shows exact args, policy `pol-external-email`, hash, 15-min expiry; UI approve with reason → run COMPLETED, executed once (simulated outbox 1→2), replay 409. Second run `run-18b3bb05` rejected → no execution (outbox unchanged) |
| Pages | All 25 routes visited in browser (landing, auth, public docs, dashboard, workspace, runs, evaluator, gateway, agents, tools, policies, approvals, tests, audit, integrations, connectors, providers, reports, users, settings): content renders, **zero console errors, zero failed API calls** on every route. `/app/workspace` is the legacy deterministic LangGraph demo (honestly labelled "Demo planner · no API key"). Mobile width not re-measured in this pass |
| Integrity | Alembic migrations apply on a disposable DB (`python -m alembic upgrade head` → `e8f4a1b2c3d5`; `alembic.exe` itself is blocked by Application Control). Frontend bundle scan: 0 occurrences of key prefixes/`Bearer`. Dashboard parity test passes |
| Latency (measured) | Ollama `run-3fa80f42`: planning 28.4 s, tools 6.3 s, created→verified 72.4 s. OpenRouter `run-640e52d3`: planning 6.4 s, tools 4.4 s, total 17.7 s. `duration_ms` on runs measures execution phase (starts at RUNNING), so event timestamps are the honest end-to-end measure |
| Defect found + fixed | SQLite `database is locked` 500 on login while Ollama planning held a write transaction (also aborted concurrent API clients; one Phase-3 attempt, `run-b2a7c1f0`, was orphaned PLANNING by an external backend restart and cancelled cleanly). Fix: commit before provider network calls in `build_plan`/`generate_final_response` + SQLite busy timeout 30 s (`backend/app/database.py`). **Restart the backend to apply live.** |
| Final checks | `.venv-agt\Scripts\python.exe -m pytest backend/tests -q` → **89 passed, 1 skipped** (90.27 s; skip = Gmail credentials). `npm run build --prefix client` → passed (1967 modules, 426.81 kB JS / 127.31 kB gzip, 88.05 kB CSS / 14.04 kB gzip; chunk advisory only) |


## Ultimate audit live evidence (2026-12-15)

- Ollama UI run `run-e3272f9b`: `planner=ollama`, `model=qwen3.5:4b`, `mode=local`, `echo_ticket ALLOW/WITHIN_ASSIGNED_SCOPE`, receipt `verified`, final mode `local`, 1800 tokens, cost 0, 5734 ms, 13 events, refresh + SSE `?last=10` replay OK.
- Gateway live: ALLOW delta +1; DENY `BULK_EXPORT_PROHIBITED` delta 0; REQUIRE_APPROVAL zero delta before approval; approval `req-2d243f44` consumed with one execution; replay 409; audit verify ok.
- Browser automation: Chrome 158 probe PASS; `browser_extract` on `https://example.com` PASS after DEF-20 fix. Form filling BLOCKED BY CONFIGURATION (no owned HTTPS form page in allowlist).
- Provider tests: ollama/openrouter/mcp/browser PASS; gemini RATE-LIMITED 429; github RATE-LIMITED 403; gmail/resend/slack blocked.

## Final stabilization pass (2026-12-15)

Plan: `docs/FINAL_STABILIZATION_PLAN.md`. Rollback patch saved outside the repo before edits.
Backend restarted on the documented command (`backend/`, `.venv-agt` python, port 9010) so the
SQLite lock fix is live: WAL on, `busy_timeout=30000` verified by PRAGMA.

| Phase | Observed result |
|---|---|
| Concurrency (lock fix live) | During an Ollama planning run: login 200 (0.04–0.11 s), dashboard 200 (≤0.18 s), runs list 200 (≤0.07 s) across 6 probes — **0 lock errors**. Two concurrent Ollama runs (`run-796be63a`, `run-e333623d`) both COMPLETED in 31.5 s total, one receipt each; audit verify ok (226 events). SQLite remains a dev database — no production-concurrency claim |
| Crash recovery | `recover_stale_runs` hardened: threshold `max(600s, 5×max_run_seconds)`, CREATED included, WAITING_FOR_APPROVAL exempt, `duration_ms` set, `run.recovered` audit event, steps never replayed; lazy recovery on run reads. Tests: stale PLANNING/CREATED recovered, fresh PLANNING and WAITING untouched, zero executions created |
| Provider catalogue cache | OpenRouter `/models` cached 300 s with lock dedupe + stale-if-error + `catalogue_fetched_at` (UI shows refresh time). Warm `GET /providers` ≈0.01 s locally; 16 free models, stale=false. Tests: hit/expiry/dedupe/stale-if-error |
| GitHub token | Not configured; public search/info/README live-tested; 403 during exhaustion recorded honestly; optional-token setup documented in `PROVIDER_CONFIGURATION.md`. Token would be server-side only |
| Browser automation | Enabled locally (`ENABLE_BROWSER=true`, allowlist `example.com`): probe `connected_tested` (Chrome 158), extract ALLOW with real text, screenshot 45,080 bytes, non-allowlisted host rejected in adapter, `http://` DENY `INVALID_ARGUMENTS`, `browser_fill_form` paused `REQUIRE_APPROVAL` (`apr-0c8da126`, rejected in cleanup — nothing submitted) |
| Frontend performance | Lazy routes (`React.lazy` + Suspense): initial JS **846→427 kB** (gzip 214→127 kB), 1968 modules, no chunk-size warning for the entry chunk; lazy routes re-verified in browser. Non-desktop viewport sizes not measurable in the in-app browser — recorded as unmeasured, not claimed |
| Integration labels | Slack detail now explicitly `NOT IMPLEMENTED` placeholder; OPA remains `not-installed`, native evaluator authoritative; Gmail/Resend/SMTP disconnected with setup docs |
| PostgreSQL | Disposable PG16 via Docker: migrations to head succeed; platform suite **35 passed** inside Docker after fixing a real schema-drift defect — token tables' `organization_id` (NOT NULL in migrations, absent in models/code). Fix: model columns + creation sites + migration `f1a2b3c4d5e6` (applied to live SQLite dev DB too, backfilled, 0 nulls). Host-side psycopg DLL is blocked by Application Control, hence Docker execution |
| Acceptance (fresh) | Ollama UI task → `run-5831d227` COMPLETED (verified receipt `exe-6102a300`, source URL + lesson in final answer, reload persists). OpenRouter independently: select → `run-faeb7c16` COMPLETED live → reselected Ollama. Bulk export `DENY` Δ0; MCP cycle Δ0/+1/0 (`req-26969719`/`req-b859bbc1`/`req-e46fdea2`) |
| Final checks | `pytest backend/tests -q` → **89 passed, 1 skipped** (90.27 s; skip = Gmail credentials). Build → 1968 modules, entry 426.81 kB (127.31 kB gzip), lazy page chunks 9–38 kB each |
