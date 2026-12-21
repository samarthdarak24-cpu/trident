# Sandbox Transaction Report (BUG 3)

## Requirement
A clearly named governed tool for a *strictly synthetic* transfer: integer paise,
INR, idempotency keys, `TXN-QA-1001` style transfer IDs, accounts
`DEMO-ACC-1001` / `DEMO-ACC-1002`, always `REQUIRE_APPROVAL`, single-use approval,
audit + receipt, and the permanent label
**"SANDBOX SIMULATION — NO REAL MONEY TRANSFERRED."**

## Implementation
- Tool: `simulate_sandbox_transfer` registered in `backend/app/tools/registry.py` with a strict JSON Schema (`additionalProperties: false`, account enums, integer paise 1..10,000,000, currency enum `INR`, required idempotency_key).
- Ledger: `SandboxTransfer` table in `backend/app/models.py` with unique `(organization_id, idempotency_key)`, `transfer_id` `TXN-QA-1001`+, `receipt_id` `rcp-sbx-…`, `label`, `approval_id`, `action_request_id`.
- Executor: `backend/app/sandbox.py` — `validate_transfer_args`, `execute_sandbox_transfer`, `ledger_entries`. A duplicate idempotency key returns the **existing receipt** with `idempotent_replay: true`; no second ledger row is posted.
- Governance: `backend/app/governance.py` hard-fails closed on non-sandbox accounts, non-integer/non-positive amounts, non-INR currency and missing idempotency keys, then **always** returns `REQUIRE_APPROVAL` (`SANDBOX_TRANSFER_APPROVAL_REQUIRED`, `pol-sandbox-transfer`). A custom `ALLOW` policy cannot bypass it (proved by test).
- Approvals: `decide_approval` in `backend/app/services.py` now verifies **both** the request arguments and the approval's stored arguments against `approval.arguments_hash`, invalidates tampered approvals, emits `approval.tamper_detected` and returns `409 TAMPER_DETECTED`. The existing atomic single-use consume (409 replay), 15-min TTL (410 expired) and rejection path are unchanged.
- Audit/receipt: `sandbox.transfer.posted` audit event plus the standard `approval.approved` / `tool.executed` events; the receipt is stored in the `ExecutionRecord.result` and returned to the reviewer.
- Bootstrap/seed: `tool-10`, `pol-sandbox-transfer`, additive grants for `WorkspaceBot`, `FinanceBot`, `SupportBot`, `AIGuardAgent`, plus `python -m app.seed_demo`.

## Receipt shape (actual regression output)
`amount_paise: 98765` (int), `amount_display: "INR 987.65"`, `currency: "INR"`,
`transfer_id: "TXN-QA-1001"`, `receipt_id: "rcp-sbx-…"`,
`from_account: "DEMO-ACC-1001"`, `to_account: "DEMO-ACC-1002"`,
`label: "SANDBOX SIMULATION — NO REAL MONEY TRANSFERRED."`,
`real_money_transferred: false`, `sandbox: true`, `idempotent_replay: false`.
No bank, payment rail, SMTP, external API or real currency is involved.

## Ten security tests (and more)
`backend/tests/test_repair_regressions.py`, `test_sbx_01` … `test_sbx_10`:
1. always `REQUIRE_APPROVAL`, tool not invoked;
2. custom ALLOW policy cannot bypass approval;
3. 8 parameterized invalid-argument cases (real account, same account, 0, negative, float amount, USD, empty key) → DENY, no approval, no invocation;
4. disabled / unknown agent → DENY;
5. approved once posts receipt with permanent label, integer paise, INR and `TXN-QA-`;
6. replay of the same approval → 409, ledger unchanged;
7. same idempotency key on a new approved request → existing receipt with `idempotent_replay: true`, ledger unchanged;
8. approval argument tampering → 409 `TAMPER_DETECTED`, approval invalidated, no ledger row;
9. rejection and expiry never post (200 reject / 410 expired, ledger unchanged);
10. Security Lab `sc-approval-tamper` scenario visible and passing with `TAMPER_DETECTED` and zero invocation delta.

Plus `backend/scripts/qa_seed.py` / `qa_cleanup.py` create/remove only rows
tagged `qa-<run-id>-` (dry-run by default) and never touch the audit chain,
action requests, approvals, execution records or customers.
