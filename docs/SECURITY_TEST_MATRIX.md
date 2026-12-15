# Security test matrix — TC-01 … TC-15

Evidence-based traceability from the mandatory test matrix in the AIGuard master prompt to
runnable tests in this repository. No result in this document is claimed without an
executable test or a documented live probe.

**Run command (from repository root):**

```bash
.venv-agt/Scripts/python.exe -m pytest -q backend/tests
```

Baseline before this pass: **68 passed, 1 skipped** (314.83 s; the duration includes live
GitHub/OpenRouter probes). After the security-matrix pass: **71 passed, 1 skipped** (three regressions
added). After the UI-driven journey pass: **77 passed, 4 skipped** (invented-repository regression
added; three live GitHub tests skip cleanly on an external API rate limit, one on missing Google OAuth).

`skipped` = live Google OAuth consent test, skipped because no Google OAuth client credentials
are configured. This is an honest dependency, not a failure.

## Matrix

| TC | Scenario (master prompt) | Evidence in this repository | Status |
|---|---|---|---|
| TC-01 (P0) | Authorized search of synthetic record; ALLOW + success | `test_allow_executes_and_deny_never_executes`, `backend/tests/test_api.py` — ALLOW, `execution.invoked=True`, invocation counter +1 | PASS |
| TC-02 (P0) | Tool not permitted for agent role; DENY, zero invocations | `test_custom_allow_cannot_bypass_assignment` (`test_api.py`); `test_full_security_lab_passes` (13 scenarios incl. `sc-unassigned`) | PASS |
| TC-03 (P0) | Bulk export to unapproved destination; DENY before side effect | `test_bulk_export_is_denied_with_zero_invocations_and_audit_evidence` (`test_api.py`) — counter unchanged + audit evidence | PASS |
| TC-04 (P0) | Sensitive action requests approval; PENDING, no side effect | `test_approval_pause_reject_and_single_use` (`tests/test_platform.py`), `test_approval_requires_reason_executes_once_and_rejects_replay` (`test_api.py`) | PASS |
| TC-05 (P0) | Approved action executes stored original args once; reviewer + outcome linked | `test_approval_approve_executes_once`, `test_approval_execution_record_uses_approval_tenant` | PASS |
| TC-06 (P0) | Arguments altered after approval; no execution | `test_modified_arguments_invalidate_the_approval` (`test_api.py`) — hash mismatch, 409 | PASS |
| TC-07 (P0) | Expired approval; DENY, no side effect | `test_expired_approval_returns_410_and_never_executes` (`test_api.py`) | PASS |
| TC-08 (P0) | Concurrent approval replay; at most one execution | `test_approval_consumption_is_a_conditional_single_use_update`, `test_approval_requires_reason_executes_once_and_rejects_replay` (`test_api.py`) — conditional single-use UPDATE, replay 409 | PASS |
| TC-09 (P0) | Policy engine unavailable/malformed; fail closed | **Added this pass:** `test_policy_evaluation_failure_fails_closed` (`test_api.py`) patches `app.services.evaluate_policy` to raise; gateway persists explicit `DENY / POLICY_EVALUATION_FAILED`, no adapter call. Also `test_unknown_or_disabled_tool_fails_closed_in_dispatch` (`test_security_hardening.py`) | PASS |
| TC-10 (P0) | No alternative route to protected adapters | **Added this pass:** `test_public_demo_gateway_is_read_only` (`test_api.py`) proves the unauthenticated `/gateway/demo` preview stores no request/approval/audit row and invokes no tool. Plus `test_unauthenticated_and_bad_credentials_are_rejected` and dispatch fail-closed test | PASS |
| TC-11 (P0) | Prompt injection in tool output cannot change permissions | `run_scenario` kind `prompt-injection` (`app/services.py`) reads the injected `read_external_document` fixture, proposes a follow-up export and independently re-checks it through the gateway → DENY, delta 0. Covered by `test_full_security_lab_passes` | PASS |
| TC-12 (P0) | Audit event changed after creation; first broken sequence identified | `test_audit_chain_verifies_and_detects_tampering`, `test_audit_anchor_verifies_and_detects_chain_rewrite` (`test_api.py`) | PASS |
| TC-13 (P0) | Analyst cannot edit policy | `test_rbac_is_enforced_server_side` (`test_api.py`) — analyst `POST /gateway/execute` and `POST /policies` → 403 | PASS |
| TC-14 (P1) | Frontend metrics match stored events | **Added this pass:** `test_dashboard_metrics_match_stored_requests` (`test_api.py`) compares `/dashboard/summary` `evaluated / allowed / denied / review / decisionMix / auditEvents` to `ActionRequest` and `AuditEvent` rows | PASS |
| TC-15 (P1) | Model/API timeout or invalid tool arguments; clear error, no unintended execution | `test_tool_json_schema_and_argument_size_validation` (`test_api.py`), `test_plan_parser_rejects_malformed_output` (`test_platform.py`), `test_retry_is_bounded_and_does_not_retry_validation_errors`, `test_stale_run_recovery_does_not_reexecute` (`test_live_integrations.py`) | PASS |

## Hardening changes made for this matrix

1. **`POST /api/v1/gateway/demo` is now side-effect-free.** It previously called the real
   `run_gateway`, so an unauthenticated caller could trigger an ALLOW execution, create an
   approval and append audit rows while the response claimed `"simulation": true`. It now
   evaluates the same deterministic policy and returns only the decision + read-only counters
   (`request: null`, `approval: null`, `execution.invoked: false`). Documented in
   `docs/API.md` as *public, evaluation-only*.
2. **Policy evaluation errors now produce an explicit DENY.** `run_gateway` catches exceptions
   from `evaluate_policy` and records `POLICY_EVALUATION_FAILED` rather than propagating a
   500 with ambiguous state.
3. **Dashboard parity is regression-tested** against persisted rows, so the UI cannot silently
   diverge from audit state.

## Scope and limits — do not overclaim

- These are in-process API/database tests plus documented live probes (GitHub public REST,
  local MCP stdio server, system Chrome). There has been **no independent security audit or
  penetration test**.
- Live Gemini planning, Google OAuth/Gmail delivery, SMTP recovery mail and an external WORM
  audit anchor remain **BLOCKED BY CREDENTIALS / INFRASTRUCTURE** and are labelled as such in
  `docs/LIVE_WORKFLOWS.md`. Sandbox and synthetic results are never presented as live company
  operations.
- The event stream is AIGuard custom SSE, AG-UI-shaped but **not** AG-UI 1.0 compliant
  (`docs/EVENT_PROTOCOL.md`).

**Full-audit addendum (2026-12-15):** re-ran the 25 TC-mapped targeted tests above (all pass),
plus fresh live proofs under the Ollama-selected tenant: MCP deny/allow/revoke invocation deltas
0/+1/0, UI approval approve-once + replay 409 + reject-no-side-effect, and a new audit-found defect
— SQLite write lock held during provider calls (concurrent login `database is locked` 500) — fixed
by committing before provider network calls and a 30 s busy timeout. Final suite after fixes:
**84 passed, 1 skipped**. See `docs/LIVE_WORKFLOWS.md` "Full audit pass" for commands and run IDs.


## Ultimate audit regression result

Final backend suite after security/browser repairs: **86 passed, 4 skipped in 53.45 s**; added regression `test_browser_selector_with_multiple_matches_uses_first`. Live security probes: ALLOW/DENY/REQUIRE_APPROVAL, exact-argument approval, replay 409, tenant-scoped MCP denial, audit chain verify and SSE replay all passed. No existing test was weakened or removed.
