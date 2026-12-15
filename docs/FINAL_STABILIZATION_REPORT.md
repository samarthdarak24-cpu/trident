# Final Stabilization Report — 2026-12-15

Plan: `docs/FINAL_STABILIZATION_PLAN.md`. Rollback patch of tracked files was saved outside the
repo before edits (`pre-stabilization-20261215.patch`); uncommitted work was preserved throughout.
No commit/push was performed. No secrets are included in this report.

## A. Initial status

Working before this pass: Ollama (`qwen3.5:4b`) and OpenRouter live journeys, GitHub research with
verified receipts, MCP deny/allow/revoke, exact-argument approvals, audit chain, custom SSE,
tenant isolation on gateway/dashboard/reports/catalogue/health, 84-test suite, production build.
Broken or incomplete: SQLite lock held across provider calls (concurrent 500s, observed);
stale-run recovery startup-only with a 120 s threshold (false-fail risk, no duration/audit,
orphan `run-b2a7c1f0` needed manual cancel); `/providers` cold-load latency from the uncached
model catalogue (and an effectively never-expiring cache); browser automation disabled;
initial JS bundle 846 kB; PostgreSQL schema drift on account-token tables (untested on PG).

## B. Defect register

| ID | Sev | Defect | Root cause | Fix | Targeted test | Browser retest | Final |
|---|---|---|---|---|---|---|---|
| DEF-01 | High | `database is locked` 500s during Ollama planning | Write transaction held across provider network calls | Commit before provider calls (`planner.py`, `provider_manager.py`); SQLite busy timeout 30 s (`database.py`) | Concurrency probes (below) + full suite | Login/dashboard/runs probes during live planning | FIXED AND RETESTED |
| DEF-02 | Medium | Orphaned PLANNING runs after process death | Startup-only recovery, 120 s threshold | `recover_stale_runs`: ≥600 s threshold, CREATED included, WAITING exempt, duration + `run.recovered` audit; lazy recovery on run reads | `test_stale_planning_and_created_runs_recovered_fresh_and_waiting_untouched`, existing stale test | Orphan from external restart cancelled cleanly; resubmitted run completed | FIXED AND RETESTED |
| DEF-03 | Medium | `/providers` cold-load latency; catalogue cached forever | No TTL/dedupe/fetched-at in `_free_models` | 300 s TTL + lock dedupe + stale-if-error + `catalogue_fetched_at` (API/UI) | `test_openrouter_catalogue_cache_ttl_dedupe_and_stale_if_error` | Providers page shows refresh time; warm API ≈0.01 s | FIXED AND RETESTED |
| DEF-04 | High (PG) | Registration crashes on PostgreSQL: `email_verification_tokens.organization_id` NOT NULL | Migration created column; ORM models/code omitted it (SQLite create_all masked it) | Model columns + creation sites set org; migration `f1a2b3c4d5e6` (applied to live SQLite, backfilled) | PG suite in Docker: `test_platform.py` 35 passed | Register flow exercised by PG tests (host WDAC blocks psycopg DLL, hence Docker) | FIXED AND RETESTED |
| DEF-05 | Medium | Browser tools unavailable to agents even when enabled | Org bootstrap granted only static `REGISTRY` | Bootstrap from `all_specs()` (includes browser when enabled) | Live gateway executions (below) | Provider probe + extract in UI data | FIXED AND RETESTED |
| DEF-06 | Low | Initial JS bundle 846 kB (>500 kB warning) | All pages eager | `React.lazy` authenticated/public-secondary routes + Suspense | Build output; route recheck | All routes load, 0 console errors on recheck (transient 429s during hammering only) | FIXED AND RETESTED |
| DEF-07 | Low | Slack row implied a real integration | Placeholder connector row | Detail now `NOT IMPLEMENTED … placeholder row only` | `/providers` output | Providers page detail text | FIXED AND RETESTED |

## C. Backend reliability

Backend restarted on the documented command (`.venv-agt` Python from `backend/`, port 9010);
`PRAGMA journal_mode=wal`, `busy_timeout=30000` verified. Concurrency: during an Ollama planning
run, login/dashboard/runs probes all returned 200 in ≤0.18 s (0 lock errors, 6 probes); two
concurrent Ollama runs completed in 31.5 s total with one receipt each; audit verify ok
(226 events). Recovery: stale threshold `max(600s, 5×max_run_seconds)`, explicit reason,
duration persisted, `run.recovered` audit event, steps never replayed, WAITING_FOR_APPROVAL
exempt (approval expiry governs). SQLite remains a development database — no production
concurrency claim is made from these local tests.

## D. Provider and agent results

- Ollama `qwen3.5:4b`: probe `connected_tested`; fresh UI acceptance run **`run-5831d227`**
  COMPLETED (`provider_mode=local`, receipt `exe-6102a300` verified, source URL + lesson in the
  final answer, 1518 plan tokens in that read + final-response tokens recorded on the run).
  Earlier same-day Ollama runs: `run-3fa80f42`, `run-2dd05430` (concurrency A), `run-b2a7c1f0`
  (orphaned by external restart, cancelled, resubmitted successfully).
- OpenRouter `openrouter/free`: independently re-selected and run **`run-faeb7c16` COMPLETED**
  (`provider_mode=live`), then Ollama reselected. No mid-run switching; `FREE_ONLY_MODE` intact.
- Gemini: `rate_limit` (429 free tier) — IMPLEMENTED BUT NOT LIVE-TESTED this pass.

## E. Integration results

- GitHub: IMPLEMENTED AND LIVE-TESTED (search/info/README; provider test `connected_tested`;
  honest 403 during quota exhaustion). Optional `GITHUB_TOKEN` documented; not configured.
- MCP (local demo server): IMPLEMENTED AND LIVE-TESTED — Δ0/+1/0 cycles repeated this pass.
- Browser: IMPLEMENTED AND LIVE-TESTED locally — probe `connected_tested` (Chrome 158),
  extract ALLOW with real text, screenshot 45,080 bytes, non-allowlisted host rejected,
  `http://` schema DENY, `browser_fill_form` REQUIRE_APPROVAL then rejected cleanly.
- Gmail: BLOCKED BY CREDENTIALS (no client id/secret/test account). Resend/SMTP: BLOCKED BY
  CONFIGURATION. Slack: NOT IMPLEMENTED (labelled). OPA: NOT INSTALLED — native evaluator
  authoritative, no OPA badge claimed.

## F. Performance

- Providers API warm ≈0.01 s (local); cold first hit still fetches the catalogue once per TTL window.
- Frontend: initial entry JS **426.81 kB (127.31 kB gzip)**, 1968 modules; lazy page chunks
  9–38 kB each; entry chunk-size warning gone.
- Agent latency (measured): Ollama planning 28.4 s / tools 6.3 s / total 72.4 s on `run-3fa80f42`;
  OpenRouter 6.4 s / 4.4 s / 17.7 s on `run-640e52d3`. Local-model latency dominates.
- Responsive: desktop routes re-verified; non-desktop viewport sizes could not be measured in the
  in-app browser and are **not** claimed.

## G. Security

Gateway fail-closed (malformed policy → explicit DENY), exact-argument approvals with hash binding,
single-use consumption (replay 409), expiry 410, tamper invalidation, bulk-export DENY Δ0,
prompt-injection content treated as data (export invocations 0), tenant isolation across
gateway/actions/dashboard/reports/tools/agents/integrations/workspace/health (content-verified),
audit hash-chain + signed anchors verified (tamper tests pass), bundle secret scan clean.
No independent penetration test has been performed.

## H. Automated results

- `.venv-agt\Scripts\python.exe -m pytest backend/tests -q` → **89 passed, 1 skipped** (90.27 s;
  skip = Gmail OAuth credentials).
- Targeted additions this pass: stale-recovery, catalogue-cache (TTL/dedupe/stale-if-error),
  plus earlier Ollama probe/retry tests. PostgreSQL: `tests/test_platform.py` **35 passed**
  inside Docker against disposable PG16 after migration `f1a2b3c4d5e6`.
- `npm run build --prefix client` → passed, 1968 modules; lazy chunks emitted; no entry warning.
- Migrations: SQLite live DB and disposable PG both at head `f1a2b3c4d5e6`.

## I. Remaining blockers

- **Credentials:** Gmail OAuth (client id/secret + dedicated test account); optional `GITHUB_TOKEN`;
  Resend verified sender/recipient; SMTP host/credentials.
- **External infrastructure:** external WORM/timestamp anchoring; managed secret manager; edge
  rate limiting/TLS termination for production.
- **Not implemented:** Slack adapter; OPA binary/adapter execution (native evaluator authoritative).
- **Optional interoperability:** official AG-UI 1.0 (custom SSE works, `ag_ui_compliant:false`).
- **Production scaling:** PostgreSQL load/concurrency soak (disposable-PG tests pass; no HA claim);
  SQLite is dev-only. OS-kill-during-run chaos test beyond startup-recovery unit/live evidence.
- **Independent certification:** none — no external security audit/penetration test.

## J. Final release readiness

**Ready for hackathon demonstration:** yes. The website→Ollama/OpenRouter→gateway→tool→verification→
audit journey is live-verified end-to-end, denial/approval/replay protections are proven with
invocation counts, and every route loads cleanly. No critical defects remain open after this pass.
**Not production-ready** without: PostgreSQL under load, HTTPS + real secrets + disabled demo/evaluator
logins, external audit anchoring, edge rate limiting, browser allowlist governance, and an independent
security review. Remaining items above are credential/infrastructure/optional, not hidden failures.
