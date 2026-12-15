# LIVE JOURNEY GAP REPORT

Date: 2026-12-15. Scope: the existing FastAPI + React AIGuard platform. No rebuild.

Statuses in this report are evidence-based. "Live" means a real provider/API call succeeded during this
pass, not that a test mocked a call. API keys and token values are never printed.

## 1. Implemented and live-tested

| Capability | Evidence |
|---|---|
| OpenRouter free-model pricing check | Live `GET /api/v1/models`: 16 zero-priced models; selected `openrouter/free` present, `pricing.prompt == 0`, `pricing.completion == 0`, tool support advertised. |
| OpenRouter live health | Real free-model completion returned; status `connected_tested`; `FREE_ONLY_MODE=true`. |
| OpenRouter live planning | Real chat-completions call returned a valid JSON plan for the GitHub README research task (`provider=openrouter`, `model=openrouter/free`, `mode=live`, cost 0), and selected the new governed README tool. |
| GitHub README retrieval | Real `GET /repos/{owner}/{name}/readme` calls succeeded; base64 content decoded; provider SHA and local content SHA recorded; re-fetch verification returned `verified`. |
| GitHub find-and-read README | Real repository search plus README fetch in one governed call; candidate list, selected repository and README returned; re-fetch verification `verified`. |
| Governed GitHub README runs | End-to-end TestClient runs through the gateway: `ALLOW`, tool executed once, durable receipt with `verification_status=verified`, policy reason exposed, ordered run events persisted, local final answer contains grounded README facts. |
| Final-code live README run | Restarted final-code backend: `run-f01493d3` **COMPLETED** — planner `openrouter`, `model_mode=openrouter`, `ai_provider=openrouter`, `ai_model=openrouter/free`, `provider_mode=live`, `duration_ms=2196`, usage prompt 4500 + completion 1729 = **6229 tokens**, cost **0.0**; plan `github_research_readme` → `create_report`, both `ALLOW / WITHIN_ASSIGNED_SCOPE`; README receipt `verified` (`tc-cb2081f5`, provider URL `https://github.com/mukul975/Anthropic-Cybersecurity-Skills/blob/main/README.md`); final answer contains the repository name/URL and grounded facts; `final_response.mode=live`. |
| Honest GitHub failure path | `run-4cf46485` **FAILED** with the real unauthenticated GitHub rate-limit error (`RuntimeError: GitHub API rate limit reached. Configure GITHUB_TOKEN to raise the limit.`), `duration_ms=1112`, 11 ordered events, failed receipt and `tool.failed` audit evidence; no success was fabricated. |
| Governed MCP execution (direct gateway) | Against the local demo MCP server in the admin org: unapproved `DENY / TOOL_DISABLED` (`invoked:false`, echo invocation count **5→5**); approved `ALLOW / WITHIN_ASSIGNED_SCOPE` (`invoked:true`, result `source=mcp`, ticket `T-8002`, count **5→6**); revoked `DENY / TOOL_DISABLED` (`invoked:false`, count **6→6**). |
| Live MCP agent run | `run-eaa371df` **COMPLETED** with live OpenRouter planner (`provider_mode=live`, `final_response.mode=live`), plan `echo_ticket`, real MCP result ticket `T-9001` / `source=mcp`, receipt `verified` provider `mcp`, ActionRequest `req-b2003044` `ALLOW / WITHIN_ASSIGNED_SCOPE`. |
| Ollama local-model agent run | `qwen3.5:4b` pulled (3.3 GB; RTX 3050 4 GB VRAM / 15.4 GB RAM fit) and connected through the existing `OllamaProvider` (real generation probe gates `connected_tested`; `"think": false` fixed a 186 s thinking timeout → ~9 s). UI-selected `ollama` on `/app/providers`; fresh `/app/runs` task → `run-3fa80f42` **COMPLETED** (`planner=ollama`, `provider_mode=local`, receipt `exe-2e3cc518` verified, 5439 tokens cost 0, grounded summary of `mukul975/Anthropic-Cybersecurity-Skills`). OpenRouter remains a separate selectable provider; no silent switching. |
| Existing platform regression suite | Final full suite **89 passed, 1 skipped** in 90.27 s. Focused tenant-scoping regressions pass: `test_gateway_execute_is_tenant_scoped`, `test_action_request_read_is_tenant_scoped`, `test_dashboard_reports_and_audit_are_tenant_scoped`. |
| React production build | `vite build` succeeded: 1967 modules, 426.81 kB JS (127.31 kB gzip), 88.05 kB CSS (14.04 kB gzip); chunk-size warning only. |

## 2. Live verification completed after this report was first written

| Capability | Evidence |
|---|---|
| OpenRouter-generated final answer | `final_response.mode=live`, provider `openrouter`, model `openrouter/free` on runs `run-f36c689d`, `run-63412273`, `run-693460bd`. |
| Custom SSE (`/api/v1/events/runs/{id}`) with reconnect | UI-driven headless-Chrome run: 13 persisted event rows before and after clicking **Reconnect** — no invented or duplicated events. |
| Final-code SSE replay | `run-f01493d3`: 17 ordered persisted events. Replay with `?last=16` returned the ready frame (`protocol:"aiguard-custom-sse"`, `ag_ui_compliant:false`, `head:17`, `replayed_from:16`) followed by persisted event 17. Evidence endpoint: 2 receipts, 4 audit events (`gateway.decision`, `tool.executed`). |
| MCP discovery, approval and governed execution | `MCP_SERVER_COMMAND` configured to the local demo server. Live discovery found `echo_ticket` + `customer_lookup`; admin approved `echo_ticket`; website run `run-63412273` executed it through the gateway with `ALLOW / WITHIN_ASSIGNED_SCOPE`, receipt `verified`, live final answer. Unapproved `customer_lookup` is absent from planner availability and a direct gateway call returns `DENY / UNKNOWN_TOOL` with zero invocations. |
| Provider selection/test UI | Website showed `openrouter / openrouter/free`, `connected_tested`, `FREE_ONLY_MODE`, `Live model tested` before the run. |
| Gmail read/search/draft/send | Still **BLOCKED BY CREDENTIALS** — no Google OAuth client or test account; no live claim. |

## 3. Missing or broken (found in this pass; fixed and verified where noted)

| Gap | Resolution |
|---|---|
| No GitHub README tool; the live planner emitted a placeholder repository and could not complete the demo task. | Added `github_get_readme` and `github_research_readme` with strict schemas, real GitHub calls, re-fetch verification, planner hints/defaults, and focused tests. Live planner now chooses the real tool. |
| `create_run` set `model_mode` from Gemini configuration, not the tenant's selected provider (existing run showed `ai_provider=openrouter` with `model_mode=gemini`). | `create_run` now resolves the tenant selection; planning writes the actual provider/mode and labels `sandbox` / `sandbox-fallback` honestly. |
| OpenRouter used a shared mutable `model_override`, risking cross-tenant model leakage. | Removed; the selected model is passed explicitly through `generate_plan` / `generate_response`. |
| Final answer path was Gemini-only and the local fallback listed tool statuses without grounded facts. | Added selected-provider live final responses and a labelled local fallback that extracts repository/README facts from verified results. |
| Run detail omitted policy reason text, receipt `tool_call_id`, and approval links; UI omitted provider/model/mode/usage/latency. | `run_dict` now exposes policy id/version/reason, approval id/status, receipt linkage and redacted arguments; `AgentRuns.jsx` displays run ID, planner, provider, model, modes, tokens, cost, latency, policy reason, approval link and receipt ID. |
| Existing agents did not receive newly registered tools. | `ensure_org_agent` now adds missing grants additively, so pre-existing workspaces receive the README tools. |
| `run_gateway` only recorded `ValueError`/`RuntimeError` handler failures. | Any handler exception is recorded as a failed governed request (`TOOL_EXECUTION_FAILED`, `tool.failed` audit); regression test added. |
| Governance looked up `ToolDefinition` by name without tenant scoping. | Lookup is tenant-scoped when an organization is supplied; cross-tenant regression test added. |
| Provider page loaded a green status from an unpersisted live probe, and selection tested the default model instead of the requested one. | AI provider status now comes from the latest persisted test; `/providers/{name}/test` and selection test the requested model and persist the result. |
| `/gateway/execute` and `/gateway/evaluate` resolved agents/tools without tenant scoping; `GET /action-requests` and `GET /action-requests/{id}` could cross tenants; `/audit/verify`, `/audit/anchor`, `/audit/anchors`, `/reports/summary`, `/reports/export`, `/dashboard/summary|trends|activity` and the aggregate service functions (`tool_invocations`, `latency_stats`, `approval_stats`, `dashboard_summary`, `dashboard_trends`, `report_payload`, `invocation_count`) aggregated globally. | Authenticated gateway, action-request reads, audit verification/anchoring, reports, dashboard and aggregates are now tenant-scoped by the caller's organization. Focused regressions added/updated; full suite 89 passed / 1 skipped. |
| Remaining global surfaces identified in review. | **FIXED 2026-12-15:** `/tools`, `/agents`, `/integrations`, `/workspace` lists/details/writes and `/system/health` are tenant-scoped by the session principal (never caller-supplied org ids); public health returns service-level checks only, authenticated callers see only their own tenant's counts/invocations. Regressions: `test_tools_integrations_workspace_are_tenant_scoped`, `test_public_health_discloses_no_tenant_data`. Live journey re-verified after the fix (`run-640e52d3`). |
| SQLite write lock held during provider calls (audit finding). | Concurrent login returned 500 `database is locked` while Ollama planning held the write transaction; an external backend restart also orphaned one PLANNING run (`run-b2a7c1f0`, cancelled cleanly, resubmitted as `run-2406b6f6` COMPLETED). **Fixed and live-verified:** commit before provider network calls in `build_plan`/`generate_final_response`; SQLite busy timeout 30 s; backend restarted on the documented command — probes during planning: login/dashboard/runs all 200 in ≤0.18 s, 0 lock errors. Stale recovery hardened in the same pass (600 s threshold, CREATED included, duration + audit event, lazy recovery on reads). |

## 4. Blocked by credentials or configuration

| Item | Exact blocker | What remains safe |
|---|---|---|
| Real Gmail OAuth, read/search, draft, send | `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are absent and no dedicated test account/consent exists (the redirect URI is present locally; `GOOGLE_API_KEY` is not OAuth). The integration test skips cleanly: `Google OAuth credentials are not configured`. | Gmail remains `disconnected`; no simulated message is presented as Gmail. Setup instructions remain in the docs. |
| GitHub authenticated rate limits | `GITHUB_TOKEN` is unset; the unauthenticated core limit is 60/hour (search 10/min). `run-4cf46485` failed honestly on the limit, then succeeded after reset as `run-f01493d3`. | Public GitHub works within limits; configure `GITHUB_TOKEN` to avoid exhaustion during repeated probes. |
| Resend delivery | Sender domain/recipient not verified. | Test endpoint exists but no live delivery is claimed. |
| OPA policy engine | OPA binary not installed. | The native evaluator remains authoritative; OPA is optional. |
| Official AG-UI 1.0 compliance | Not implemented. | The custom AIGuard SSE protocol is documented as AG-UI-shaped only; no compliance claim. |
| OS-level kill during an active multi-step network task | Not exercised. | Stale-run recovery is covered by tests; no live claim. |

## New bugs found and fixed by the UI-driven journey

| Gap | Resolution |
|---|---|
| The live model emitted `repo: "owner/repo"` — schema-valid but fabricated — causing a real GitHub 404 during a website run (`run-68f03236`). | `validate_plan` now rejects a repository identifier the user never supplied and substitutes governed `github_research_readme` with a topic derived from the task. The correction is recorded in plan notes. Regression: `test_validate_plan_replaces_invented_repository`. |
| Completed runs showed no duration in the workspace. | `lifecycle.transition` persists real `duration_ms` from `started_at` to terminal state. Verified `2050 ms` on `run-63412273`. |
| Workspace did not show the active provider/model before running, had no retry/rate-limit/approval banner, and hid SSE failures. | Workspace now shows active provider/model/status, live-vs-sandbox label, approval banner, retry button, rate-limit notice, and live/offline stream state with Reconnect/Replay. |
| Provider page shared one model dropdown across all providers. | Model choice is now per-provider. |

## Verification completed

Website-driven (headless Chrome 158): signed in as Security Admin, submitted a task, watched the live
OpenRouter plan, governed tool execution, receipt, event timeline and grounded final answer; clicked
Reconnect and confirmed no duplicated events; inspected evidence. A second browser session as Human
Approver approved a sensitive `send_email` request from the Approval Centre with a reason; the original
run moved to COMPLETED and the approval was consumed. Screenshots and JSON transcripts are in
`.workbuddy-ai/tmp/` (local evidence only, not committed).

GitHub public API later returned its unauthenticated rate limit during repeated live probes; the website
reported that real error honestly and offered Retry — no result was fabricated. `GITHUB_TOKEN` would
raise that limit but is not configured.

Final-code verification (restarted backend after the `lifecycle.py` duration fix): `run-f01493d3`
completed live with real `duration_ms=2196`; `run-4cf46485` failed honestly on the GitHub rate limit
with `duration_ms=1112`; direct-gateway MCP deny/allow/revoke produced invocation counts 5→5, 5→6, 6→6;
`run-eaa371df` executed the approved MCP tool under the live OpenRouter planner. Full suite:
**89 passed, 1 skipped**; client production build OK (1967 modules). No secret values were printed.


## Ultimate audit verification

Current independent statuses: Ollama `connected_tested` + live UI run `run-e3272f9b` (planner ollama, model qwen3.5:4b, MCP echo_ticket ALLOW, receipt verified, 13 events); OpenRouter `connected_tested`; Gemini 429; GitHub 403 unauthenticated rate limit; MCP/browser connected_tested; Gmail/Resend/Slack blocked; OPA/WORM/AG-UI not implemented. Full report: `docs/ULTIMATE_COMPLETE_SYSTEM_AUDIT.md`.
