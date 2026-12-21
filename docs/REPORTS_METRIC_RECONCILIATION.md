# Reports & Agent Registry Metric Reconciliation (BUG 5, BUG 7)

## Observed symptoms
- Reports cards briefly showed 4 / 2 / 61 / 32 before a refresh — these were
  **intermediate animation frames**, not server values. `StatCard` uses `CountUp`,
  which previously started at 0 and animated to the real figure over 1.1 s.
- Agent Registry "Best agent" showed `Most allowed: 0`. That page computed its
  ranking client-side from `api.requests()`, which returns only the newest 200
  rows (`limit` default 200), not the full decision history.
- Dashboard reported 2,550 audit events while chain verification checked 2,520 —
  independent ad-hoc queries (`audit_query.count()`, `verify_chain`, list
  endpoints) were taken at different moments with different code paths.

## One authoritative aggregation
| Layer | Change |
|-------|--------|
| `backend/app/services.py` | `decision_breakdown(requests)` is now the single decision counter used by `dashboard_summary` and `report_payload`; `agent_statistics(db, org)` computes per-agent totals over **all** stored requests and returns `agents`, `ranking`, `bestAgent`, `totalCalls`, `denied`. |
| `backend/app/api/registry.py` | New `GET /api/v1/agents/statistics` (declared before `/agents/{agent_id}` so the literal route wins). |
| `backend/app/audit.py` | New `audit_snapshot(db, org)`: one ordered query → `verify_events` → `total`, `checked`, `verified_count`, `head`, `checked_range`, `first_event_at`, `last_event_at`. `verify_chain` is now a wrapper over that snapshot. |
| `backend/app/services.py` | `dashboard_summary.auditEvents` and `report_payload.verification` / `first_event_at` / `last_event_at` / `audit_total` all come from `audit_snapshot`. |
| `backend/app/api/integrations.py` | Audit card uses the same `audit_snapshot`, adding `verified_count`. |
| `client/src/components/ui.jsx` | `CountUp` now renders the authoritative value immediately on first render; only genuine value *updates* animate (0.6 s) — no wrong intermediate initial values. |
| `client/src/lib/api.js`, `client/src/pages/Agents.jsx` | Added `api.agentStatistics()`; Agents page uses server `ranking`, `bestAgent`, `totalCalls`, `denied` and per-agent counts. The "Best agent" card is only rendered when `allowed > 0`. |

## Reconciliation evidence
`test_reports_registry_and_audit_use_one_authoritative_snapshot` asserts:
- `bestAgent.allowed > 0` (the `Most allowed: 0` bug is gone);
- `dashboard.evaluated == report.evaluated == statistics.totalCalls`;
- `dashboard.decisionMix.allowed == report.byDecision.ALLOW`;
- `report.verification.count == report.audit_total == dashboard.auditEvents == audit_snapshot.total == verify_chain.count`;
- `POST /audit/verify` returns `ok`, and the next dashboard count equals
  `verify.count + 1` — documenting the *real* cause of count drift: the
  verification event itself is appended **after** the check (endpoint note says
  "verify again to include it"). No counts were edited to force agreement.

Full suite: **182 passed, 1 skipped**. Loading states were already server-gated
(`useLoad` returns `Loading`/`ErrorBox` until data exists); with the CountUp fix
there is no longer a period where partially-animated numbers look authoritative.

## Live browser re-check and one follow-up fix
Walking every live page in a real browser (`https://aiguard-web-gw5v.onrender.com/app`)
after the deployment showed the Agent Registry card labelled "Best agent"
displaying `0` instead of the agent name, while its subtitle correctly read
"397 allowed / 458 total calls". Root cause: `StatCard` in
`client/src/components/ui.jsx` always rendered `value` through `CountUp`, and
`CountUp` coerces with `Number(value) || 0`, so a textual agent name became `0`.

Fix: `StatCard` now detects numeric values and only uses `CountUp` for those;
textual values are rendered verbatim. All other `StatCard` call sites pass
numbers, so no other card changes behaviour. Frontend build verified
(`✓ built in 5.17s`). This is a display fix only — server-side aggregation,
`agent_statistics`, ranking and the authoritative `CountUp` initial-value fix
are unchanged.
