# Audit-Chain Verification Report (BUG 7)

## Discrepancy
Live QA observed dashboard **2,550** audit events versus chain verification
**2,520** (and a second dashboard figure of 2,506 during the same session).

## Root cause (not a forged count)
Three independent code paths produced numbers at different moments:
1. `dashboard_summary` used `audit_query.count()` — a fresh SQL count in its own request;
2. `report_payload` / `POST /audit/verify` used `verify_chain` — a separate ordered query in a different request;
3. `GET /audit/events` and `/reports/export` used yet another ordered query.

In addition, **`POST /audit/verify` deliberately appends an `audit.verified`
event after the check**, so every verification increases the chain length by one
(the endpoint already documents "verify again to include it"). Live QA traffic
between the two page reads (gateway calls, approvals, test lab runs, exports)
adds further events. Separate snapshots of an append-only chain therefore cannot
be expected to match, even though the chain itself is valid. No count was edited,
no event was deleted and no hash was recomputed.

## Fix: one snapshot, full chain, one source of truth
- `audit_snapshot(db, organization_id)` in `backend/app/audit.py` performs a
  single ordered query, runs `verify_events` over the **whole** chain and returns
  `{ok, total, checked, verified_count, head, checked_range, first_event_at,
  last_event_at, verified_at}` (plus `reason`/`at`/`index` on failure).
- `verify_chain` is now a thin wrapper over that snapshot, so verification and
  counting can never disagree.
- `dashboard_summary.auditEvents`, `report_payload.verification`,
  `report_payload.first/last_event_at`, `audit_total`, and the Integrations audit
  card all read `audit_snapshot`.
- The `/audit/verify` endpoint keeps its honest note about the appended event.

## Verification evidence
`test_reports_registry_and_audit_use_one_authoritative_snapshot` in
`backend/tests/test_repair_regressions.py`:
- `report.verification.count == report.audit_total == dashboard.auditEvents ==
  audit_snapshot.total == verify_chain.count`;
- `report.verification.ok is True`;
- `POST /audit/verify` → `ok`, and the immediately following dashboard count is
  exactly `verify.count + 1` (the appended verification event). This turns the
  previously confusing +1 drift into an asserted, documented behaviour.

Existing chain-integrity tests still pass: sequence gap detection,
`previous_hash` mismatch, `event_hash` mismatch, signed anchors, cross-tenant
scoping and concurrent append locking (`test_chain_lock_is_tenant_scoped_on_both_engines`).
The chain remains append-only and tamper-evident; anchors are signed in-database
checkpoints, not an external WORM timestamp (documented trust limit).
