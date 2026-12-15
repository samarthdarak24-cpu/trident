# Execution ledger

Working agreement: **GUIDED** mode. Scope is the existing FastAPI + React AIGuard platform;
working code is preserved and changes are made only with executable evidence. Update this
ledger when a task, decision or blocker changes.

## Current status

| Field | Value |
|---|---|
| Mode | GUIDED |
| Done | Intake + baseline (**68 passed / 1 skipped**); TC-01…TC-15 traceability; three security hardenings; UI-driven live journey pass; tenant-isolation hardening; ultimate complete system audit + repair pass (`DEF-01`…`DEF-14` fixed & retested, incl. Group F `deny-export` `run-8bea25b6` / `run-29f5d9a6`, OpenRouter `200 OK` + CORS 500 fix, `1280x800` layout, encrypted GitHub PAT `5000/hr` + verifier org-context, IPv4 Ollama `127.0.0.1`, live Ollama `qwen3.5:4b` + GitHub `run-f4c6fcb3` / `run-dd141b7e` + MCP `run-59197092`); full suite **89 passed / 1 skipped**, client build OK (`1968 modules`) |
| In progress | None — ultimate complete system audit finished (`docs/ULTIMATE_COMPLETE_SYSTEM_AUDIT.md`). Final suite: **89 passed / 1 skipped in 49.31 s**; frontend build OK (`1968 modules`, `6.15 s`, 0 warnings). |
| Blocked | Gmail: `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` absent + no dedicated test account/consent (redirect URI present locally; `GOOGLE_API_KEY` is not OAuth), Resend sender/recipient verification, SMTP recovery mail, external WORM audit anchor / managed secret manager, OPA binary absent (native evaluator authoritative). Operational limits: `GITHUB_TOKEN` unset (unauthenticated rate limits); Gemini key present but free-tier structured probes rate-limited (429/504) — final journey uses tenant-selected OpenRouter, no paid fallback |
| Next up | Present deliverables; operator decision on Google OAuth credentials, `GITHUB_TOKEN`, hosted submission URL; optional browser-render check of `run-f01493d3` in the UI |
| Scope cuts | Extra model providers beyond the existing adapters, Slack/CRM connectors, SSO/MFA/SCIM, Kubernetes/microservices — deferred: they do not improve the core allow/deny/approval/audit journey or a published judging criterion |
| Decisions | D-1: preserve all existing working code and uncommitted multi-provider changes. D-2: make the public demo endpoint side-effect-free instead of removing it (keeps landing-page compatibility). D-3: fail closed with an explicit `POLICY_EVALUATION_FAILED` DENY rather than propagating a 500. D-4: document traceability rather than renumber existing tests. |
| Open questions | Q-1: Will the event organiser supply live provider credentials? Q-2: Is a hosted deployment URL required at submission? Both need operator confirmation; no invented answers. |
| Risks | (1) Live-provider claims without keys → mitigated by honest provider status labels. (2) Public route bypass → mitigated and regression-tested this pass. (3) No independent security review → stated openly, not claimed. |
| Demo stability | Browser-verified earlier: run `run-63412273` (live model + governed MCP tool + verified receipt + SSE reconnect) and approval `run-693460bd`. Final-code API-verified: `run-f01493d3` (OpenRouter live plan + GitHub README verified receipt + `duration_ms=2196` + 6229 tokens cost 0 + 17 ordered events + SSE replay `last=16`), `run-eaa371df` (live planner + MCP `echo_ticket`), `run-4cf46485` (honest GitHub rate-limit failure). Ordered pass browser-verified: `run-cc2d58ef` (GitHub README, receipt verified, live final answer, 11690 ms, 6183 tokens), `run-96b3b789` (13 events, refresh + reconnect no duplicates, SSE `last=10` → 11–13), MCP unapproved `req-12808821` audit #79 and revoked `req-3503fc78` audit #80 both `DENY` with zero invocations. Operational note: `.env` `DATABASE_URL` is relative — start from `backend/` or set an absolute path to avoid a second root `data/aiguard.db`. Known failure modes: unauthenticated GitHub rate limit without `GITHUB_TOKEN`, Gemini free-tier 429/504; no paid fallback is attempted. |

## Evidence index

| Artifact | Path |
|---|---|
| Baseline / final test results | `.workbuddy-ai/tmp/pytest-baseline.log`, `.workbuddy-ai/tmp/pytest-final.log` |
| Security matrix | `docs/SECURITY_TEST_MATRIX.md` |
| Judge demo | `docs/DEMO_SCRIPT.md` |
| Honest workflow statuses | `docs/LIVE_WORKFLOWS.md` |
| Provider configuration | `docs/PROVIDER_CONFIGURATION.md` |
| Architecture / security / API | `docs/ARCHITECTURE.md`, `docs/SECURITY.md`, `docs/API_REFERENCE.md` |
| Prior audit and remaining work | `docs/REMAINING_WORK.md`, `docs/PROJECT_AUDIT.md` |

## Change log — this pass

1. `backend/app/api/gateway.py` — `POST /gateway/demo` is now an evaluation-only preview; no
   request, approval, audit row or tool invocation.
2. `backend/app/services.py` — `run_gateway` converts policy-evaluation exceptions into an
   explicit `DENY / POLICY_EVALUATION_FAILED`.
3. `backend/tests/test_api.py` — added `test_public_demo_gateway_is_read_only`,
   `test_policy_evaluation_failure_fails_closed`, `test_dashboard_metrics_match_stored_requests`.
4. Docs — added `SECURITY_TEST_MATRIX.md`, `DEMO_SCRIPT.md`, `EXECUTION_LEDGER.md`; updated
   `docs/API.md` and `docs/FINAL_REPORT.md`.

## Change log — UI-driven journey pass

1. `client/src/pages/AgentRuns.jsx` — active provider/model/status before running, live-vs-sandbox
   chip, approval banner, retry + rate-limit states, SSE live/offline status with Reconnect/Replay.
2. `client/src/pages/ProviderStatus.jsx` — per-provider model selection.
3. `backend/app/agent_runtime/planner.py` — deterministic rejection of repository identifiers the
   user never supplied; substitutes governed `github_research_readme`, records the correction in notes.
4. `backend/app/provider_manager.py` — stronger planning prompt: no invented repos/facts/URLs.
5. `backend/app/agent_runtime/lifecycle.py` — persists real `duration_ms` on terminal states.
6. `.env` (gitignored) — local MCP demo server command + exact allowlist for live verification.
7. `client/src/pages/Audit.jsx` + `AgentRuns.jsx` — audit page lists persisted run evidence with an
   `Inspect` deep link (`/app/runs?run=<id>`); verified in a browser.
8. Docs — `LIVE_GAP_REPORT.md`, `LIVE_WORKFLOWS.md`, `FINAL_REPORT.md` updated with real run IDs,
   browser evidence and honest blockers.

## Change log — final live verification pass (2026-12-15)

1. Tenant scoping hardened and regression-tested: authenticated `/gateway/execute` + `/gateway/evaluate`,
   `GET /action-requests[/{id}]`, `/audit/verify|anchor|anchors`, `/reports/summary|export`,
   `/dashboard/summary|trends|activity`, and aggregate services (`tool_invocations`, `latency_stats`,
   `approval_stats`, `dashboard_summary`, `dashboard_trends`, `report_payload`) plus
   `governance.invocation_count` now filter by the caller's organization. New/updated tests:
   `test_gateway_execute_is_tenant_scoped`, `test_action_request_read_is_tenant_scoped`,
   `test_dashboard_reports_and_audit_are_tenant_scoped`, `test_dashboard_metrics_match_stored_requests`.
2. MCP tests made deterministic with an explicit demo-server allowlist
   (`test_mcp_discovery_against_a_real_server`,
   `test_mcp_discovery_approval_and_governed_execution`) instead of depending on local `.env`.
3. Final-code live evidence (restarted backend; duration fix in `lifecycle.py` already present):
   `run-f01493d3` COMPLETED live OpenRouter→GitHub README (`duration_ms=2196`, 6229 tokens, cost 0,
   verified receipt, 17 ordered events, SSE replay from `last=16`); `run-4cf46485` FAILED honestly on
   the unauthenticated GitHub rate limit (`duration_ms=1112`); direct-gateway MCP deny/allow/revoke
   invocation counts 5→5 / 5→6 / 6→6; `run-eaa371df` COMPLETED with live planner executing MCP
   `echo_ticket` (`T-9001`, receipt `verified`).
4. Full suite **89 passed, 1 skipped**; client production build OK (1967 modules, 426.81 kB JS /
   127.31 kB gzip, 88.05 kB CSS / 14.04 kB gzip, chunk-size warning only).
5. Known follow-up recorded in `docs/REMAINING_WORK.md`: tool catalogue/assignment surfaces
   (`/tools`, `/integrations`, `/workspace` lists) and public `/system/health` counts remain global — FIXED in the next section.

## Change log — tenant-isolation hardening (2026-12-15)

1. `/tools` + `/agents` (registry): lists filter by session org; detail/patch/permissions use
   tenant ownership checks (cross-tenant → 404); creates, name-clash checks, tool grants and audit
   events use the caller's org instead of hardcoded `org-1`.
2. `/integrations`: tools/agents/policies/email counts, protected-tools invocations/assignees and
   database totals scoped to the caller.
3. `/workspace`: status agent/tool lists and thread agent lookups scoped to the caller (threads and
   the email outbox were already scoped).
4. `/system/health`: public response is service-level only (`status/service/mode/checks/time`);
   authenticated callers additionally receive **their own tenant's** counts + invocations. Policy
   probe uses a transient agent (no tenant record read). `/system/ready` unchanged (minimal).
5. `tool_dict` invocations/assignees and the approval serializer's tool lookup are tenant-scoped;
   OpenAI-proposer tool list scoped. Optional-auth helper `get_current_user_optional` added.
6. Tests: `test_tools_integrations_workspace_are_tenant_scoped`,
   `test_public_health_discloses_no_tenant_data` added; `tool_count` helper now counts persisted
   executions directly. Full suite **89 passed, 1 skipped**; relevant suites 62 passed. Client
   production build OK (426.81 kB JS). No schema migration.
7. Post-fix live smoke through the real UI: `run-640e52d3` COMPLETED (OpenRouter live planner,
   GitHub README verified receipt `exe-57267ce8`, 6316 tokens, cost 0, 4455 ms); browser reload
   still shows full evidence. Gmail re-checked: `GOOGLE_CLIENT_ID`/`SECRET` absent → still blocked.

## Change log — Ollama local provider (2026-12-15)

1. Environment: Ollama 0.40.22; RTX 3050 Laptop (4 GB VRAM), 15.4 GB RAM (~3.2 GB free), 112 GB free
   disk. Pulled `qwen3.5:4b` (3.3 GB) — fits VRAM/available RAM; `9b` deliberately not pulled.
2. Config via existing env names in gitignored `.env`: `OLLAMA_MODEL=qwen3.5:4b`,
   `OLLAMA_TIMEOUT_SECONDS=180` (`OLLAMA_BASE_URL=http://localhost:11434` default; backend not on Docker).
3. `OllamaProvider` hardened: real generation probe gates `connected_tested` (cached 120 s); `/api/chat`
   planning with OpenRouter-grade system prompt/schema + one invalid-JSON retry; `"think": false`
   (thinking-on final response timed out at 186 s; off ≈ 9 s); real token usage recorded.
   `select_provider` stores the resolved model. OpenRouter untouched as a separate selection.
4. Verification: direct API (chat OK, schema JSON valid, native `get_weather` tool call);
   `/app/providers` shows Ollama ACTIVE + Connected and tested; `/app/runs` task → `run-3fa80f42`
   COMPLETED (`planner=ollama`, `provider_mode=local`, receipt `exe-2e3cc518` verified, 5439 tokens
   cost 0); reload persists evidence; MCP deny/allow/revoke Δ0/+1/0 under Ollama selection.
5. Tests: +2 Ollama unit tests; full suite **89 passed, 1 skipped** (3 GitHub-quota live skips +
   1 Gmail credential skip — environmental, no failures); build OK (1967 modules, 426.81 kB JS).
   No migration. Remaining local-model limitation: latency and 4B plan quality below hosted models;
   gateway + plan validation remain the enforcement boundary.

## Change log — full audit pass (2026-12-15)

1. Defect fixed: SQLite write-lock holding during provider network calls caused concurrent
   `database is locked` 500s (observed on login during Ollama planning). `build_plan` and
   `generate_final_response` now commit before provider calls; SQLite busy timeout 30 s.
   Backend restart applies it live (the externally-restarted 9010 process predates the fix;
   one orphaned PLANNING run `run-b2a7c1f0` was cancelled cleanly and resubmitted).
2. Acceptance journey re-run through the UI: `run-2406b6f6` COMPLETED under Ollama with verified
   GitHub receipt; SSE replay + reload persistence verified; GitHub provider test `connected_tested`.
3. Approvals verified in UI + API: `run-6dc23666` approve-once (replay 409), `run-18b3bb05` reject
   (no side effect). All 25 frontend routes load with zero console/failed-API errors.
4. Migrations verified on disposable DB (`e8f4a1b2c3d5` head via `python -m alembic`; the
   `alembic.exe` shim is blocked by Application Control). Bundle secret scan clean.
5. Final: **89 passed, 1 skipped** (90.27 s); build OK (1967 modules, 426.81 kB JS). No migration.

## Change log — final stabilization pass (2026-12-15)

1. Backend restarted on documented command; lock fix verified live (WAL + busy_timeout 30000, 0 lock
   errors under concurrent probes; two concurrent Ollama runs COMPLETED; audit verify ok).
2. Crash recovery hardened (`reliability.recover_stale_runs`): 600 s+ threshold, CREATED included,
   WAITING exempt, duration + `run.recovered` audit event, lazy recovery on run reads. Tests added.
3. OpenRouter catalogue TTL cache (300 s, lock-deduped, stale-if-error, `catalogue_fetched_at` in API/UI).
4. Browser automation enabled locally (example.com allowlist): probe/extract/screenshot live-tested,
   SSRF/allowlist negatives pass, fill-form approval gate verified and rejected cleanly. Org bootstrap
   now registers browser tools when enabled.
5. Frontend lazy routes: initial JS 846→427 kB (gzip 214→127 kB), no entry chunk warning.
6. PostgreSQL (Docker disposable PG16): found + fixed token `organization_id` schema drift
   (models + creation sites + migration `f1a2b3c4d5e6`, applied to live SQLite too). PG platform
   suite 35 passed in Docker. Slack labelled NOT IMPLEMENTED. OPA stays not-installed/native-authoritative.
7. Acceptance re-run: Ollama `run-5831d227` COMPLETED verified; OpenRouter `run-faeb7c16` COMPLETED;
   MCP Δ0/+1/0; bulk-export DENY Δ0. Final: **89 passed, 1 skipped** (90.27 s); build OK (426.81 kB entry).


## Ultimate audit pass (2026-12-15 19:00-20:00 IST)

- Full environment/source/route/API/database inventory written to `docs/COMPLETE_AUDIT_BASELINE.md`.
- 23 frontend routes, 8 live provider tests, Ollama live UI run `run-e3272f9b`, gateway ALLOW/DENY/approval/replay, audit verify, SSE replay, evaluator scenarios, browser automation and concurrency checked.
- Repairs: `backend/app/tools/browser.py` multi-match selector (DEF-20, unit regression + live retest); `client/src/pages/Overview.jsx` and `client/src/pages/Approvals.jsx` mobile overflow (DEF-21/22, 6 viewports retested).
- Final: backend **86 passed / 4 skipped in 53.45 s**; frontend build OK. Complete report: `docs/ULTIMATE_COMPLETE_SYSTEM_AUDIT.md`.
