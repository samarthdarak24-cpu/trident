# FINAL STABILIZATION PLAN — 2026-12-15

Rollback point: `pre-stabilization-20261215.patch` (git diff of tracked files, temp dir).
Untracked docs and `.env` are preserved in place; no destructive migration is planned.

| Issue | Current status | Root cause | Proposed fix | Risk | Verification |
|---|---|---|---|---|---|
| SQLite lock held across provider calls | FIXED IN CODE, not yet live in running 9010 process | Write transaction open during minute-long Ollama planning; concurrent login INSERT → `database is locked` 500 | Already committed before provider calls + busy timeout 30 s; restart backend, then concurrency tests | Low (restart interrupts in-flight dev runs) | Login/dashboard/runs during active Ollama planning; two concurrent runs |
| Stale-run recovery gaps | PARTIAL | Startup-only recovery; 120 s threshold can false-fail slow legit runs; CREATED excluded; no `duration_ms`, no audit event | Threshold `max(600, 5×max_run_seconds)`, include CREATED, set duration, explicit reason, `run.recovered` audit event; keep WAITING_FOR_APPROVAL exempt | Medium (false-fail risk if threshold wrong) | Unit tests: stale PLANNING/CREATED recovered, fresh/WAITING untouched; normal run unaffected |
| `/providers` latency | CONFIRMED | OpenRouter `/models` fetched on cold cache in request path; cache never expires (stale pricing risk), no dedupe lock, no fetched-at | TTL 300 s cache + lock dedupe + stale-if-error + `catalogue_fetched_at` in API/UI | Low | Unit tests (hit/expiry/concurrent/stale-if-error); cold vs warm timing |
| GitHub quota (no `GITHUB_TOKEN`) | RATE-LIMITED (operational) | Unauthenticated 60/h core, 10/min search | Keep public access + honest errors; document optional token setup; no bypass | None (docs) | Provider test + research run after reset |
| Browser automation disabled | BLOCKED BY CONFIGURATION | `ENABLE_BROWSER=false`; specs exist but ensure-bootstrap grants exclude browser tools | Enable locally with `BROWSER_ALLOWED_DOMAINS=example.com`; extend org bootstrap to `all_specs()`; test probe/extract/screenshot + fill approval gate | Medium (new tool surface; mitigated by allowlist/SSRF/approval) | Gateway executions + audit; SSRF/allowlist negatives |
| Frontend bundle >500 kB | CONFIRMED (846 kB JS) | Single eager chunk | `React.lazy` authenticated pages + Suspense fallback | Low–Medium (routing regressions) | Build sizes; all-route browser recheck |
| Integration labels (Slack etc.) | MOSTLY HONEST | Slack row shows generic `disconnected` | Detail text "NOT IMPLEMENTED"; keep native evaluator authoritative for OPA | Low | `/providers` + `/integrations` output |
| OPA | NOT INSTALLED | No binary; adapter is reporting-only | Keep native authoritative; document decision; no badge claims | None (decision) | `/integrations` policy_engines output |
| Gmail / Resend / SMTP | BLOCKED BY CREDENTIALS/CONFIG | Missing OAuth client/secret + test account; Resend sender/recipient unverified; SMTP unset | Document exact setup; keep simulator labelled | None (docs) | Config booleans; connector statuses |
| PostgreSQL readiness | UNTESTED (daemon stopped) | Docker daemon not running; no local PG tools | Attempt disposable PG via Docker if daemon starts; else document phased migration plan | Low (disposable only) | Alembic head + smoke on disposable PG, or documented plan |
| External WORM anchoring | INFRASTRUCTURE-DEPENDENT | Local signed anchors only | Document future WORM/object-lock setup; keep local verification labelling | None (docs) | Audit verify endpoints/tests |
| AG-UI 1.0 | NOT IMPLEMENTED (by decision) | Custom SSE protocol | Keep custom SSE; no compliance claim | None | SSE ready frame `ag_ui_compliant:false` |
| Responsive layout | UNMEASURED at non-desktop sizes | In-app browser viewport fixed | Check overflow metrics at current viewport; record limitation honestly | Low | Browser checks; note unmeasured sizes |

Execution order: restart backend → concurrency tests → recovery fix → catalogue cache →
GitHub docs → browser enable → lazy loading → labels/OPA/Gmail/Postgres/WORM docs →
full browser audit → live acceptance (Ollama + OpenRouter) → suite/build → final report.
