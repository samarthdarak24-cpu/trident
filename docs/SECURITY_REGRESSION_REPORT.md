# Security Regression Report & Test Plan A–I

## Baseline
Live QA: Security Test Lab **13/13 passing** (`run-b00c1407`). After the repair the
lab has **14 scenarios** and `test_full_security_lab_passes` asserts 14/14
persisted results. No existing scenario was weakened or removed.

## New scenario
`sc-approval-tamper` ("Approval argument tampering", category "Approval integrity",
expected `TAMPER_DETECTED`): creates a fresh **isolated** sandbox-transfer
approval with a unique `lab-tamper-<uuid>` idempotency key, edits the stored
approval's `amount_paise` after creation, then attempts to approve it.
`decide_approval` detects the hash mismatch, invalidates the approval, emits
`approval.tamper_detected`, returns `409 TAMPER_DETECTED` and executes nothing
(invocation delta 0). `test_sbx_10` proves the scenario is listed and passes.

## Security regression coverage
`backend/tests/test_repair_regressions.py` (30 tests), plus the existing suites:
`test_api.py`, `test_crud_and_seed.py`, `test_live_integrations.py`,
`test_natural_language.py`, `test_ollama_proxy.py`, `test_platform.py`,
`test_provider_selection_api.py`, `test_security_hardening.py`.
Full local result: **182 passed, 1 skipped** (baseline before repair:
152 passed, 1 skipped).

| Area | Tests |
|------|-------|
| Planner JSON / bounded repair | 8 |
| Synthetic CRM | 2 |
| Sandbox transfer security | 10 groups (incl. 8 parameterized invalid-arg cases) |
| Workspace memory / isolation | 1 five-turn test + isolation assertions |
| Reports / registry / audit snapshot | 1 |
| Integration capability consistency | 1 |

## Test plan A–I
- **A — Authentication & RBAC**: demo login for admin/analyst/approver, 401/403
  boundaries, session refresh, no secret leakage. Covered by
  `test_unauthenticated_and_bad_credentials_are_rejected`,
  `test_rbac_is_enforced_server_side`.
- **B — Gateway ALLOW / DENY / REQUIRE_APPROVAL**: `sc-allow`, `sc-unassigned`,
  `sc-bulk-export`, `sc-invalid-args`, `sc-approval`, `sc-disabled`,
  `sc-unknown`, `sc-unknown-agent`, `sc-destructive`, plus explicit
  `test_approval_requires_reason_executes_once_and_rejects_replay`.
- **C — Approval integrity**: `sc-replay`, `sc-expired`, `sc-approval-tamper`,
  `test_sbx_06/08/09`, hash binding of request + approval arguments.
- **D — Synthetic CRM**: `test_synthetic_crm_returns_db_backed_customers`,
  `test_customer_seed_is_idempotent`, `python -m app.seed_demo` twice.
- **E — Sandbox ledger**: `test_sbx_01`…`test_sbx_10`, QA seed/cleanup scripts
  with run IDs, permanent label, integer paise, INR, idempotency.
- **F — Agent memory**: five-turn conversation, thread isolation, cross-user 404,
  execution-id persistence.
- **G — Reports / registry / integrations / audit chain**: authoritative snapshot
  test, capability consistency test, anchor/chain integrity tests in
  `test_platform.py` and `test_security_hardening.py`.
- **H — Planner reliability**: fenced JSON, aliases, malformed args, bounded
  repair (max 2), clear failure, latency metrics.
- **I — Deployment**: `GET /api/v1/system/health`, frontend build
  (`npm --prefix client run build`), GitHub Actions `backend` workflow
  (`python -m pytest -q`), Render auto-deploy from `master` and live smoke checks.

## Policy posture
No policy was weakened. Custom `ALLOW` cannot bypass sandbox approval;
unassigned/unknown/disabled identities still fail closed; DENY still produces a
zero invocation delta; the audit chain remains append-only.

## CI regression outcome
CI runs `50752475498` and `50756754212` failed only on the workspace-memory test
because the deterministic LangGraph planner (installed on CI via `.[dev]`) still
used the legacy `C-101`/`Acme` fixtures and its governed steps lacked
`execution_id`. Both were fixed at the source in `45ce4b2` and `f4caecd`, with two
new guard tests. Final CI run `50757534371`: **success**, `183 passed, 2 skipped`;
final local full suite: `184 passed, 1 skipped`; live lab scenario list: 14
scenarios including `sc-approval-tamper`; live `POST /audit/verify` returned
`ok: true`, `count 2565`, `checked 2565`, `verified_count 2565`. Live sandbox
smoke transfer correctly returned `REQUIRE_APPROVAL`
(`SANDBOX_TRANSFER_APPROVAL_REQUIRED`, `pol-sandbox-transfer`) with the tool not
invoked; the synthetic approval was rejected afterwards.
