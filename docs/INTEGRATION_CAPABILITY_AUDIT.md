# Integration Capability Audit (BUG 6)

## Conflict observed
- Providers page / `provider_status.py`: Slack "NOT IMPLEMENTED: no Slack adapter
  exists in this codebase; placeholder row only, never connected."
- Integration Centre footer: "Google Workspace, Slack and others show disconnected
  **until an administrator configures OAuth credentials**" — implying Slack could
  become connected by configuration, which is false.
- `connectors.py` described Slack as "Workspace messaging via Slack Web API" and
  listed `oauth: true`.

## Resolution: one capability registry
`backend/app/capabilities.py` is now the single authoritative source:

| Provider | implemented | connectable | status |
|----------|-------------|-------------|--------|
| github | true | true | live-capable |
| google_workspace | true | true | oauth-required |
| slack | **false** | **false** | not-implemented |
| mcp | true | true | discovery |

`SLACK_NOT_IMPLEMENTED_DETAIL` is the single canonical description string.

Wiring:
- `backend/app/api/connectors.py`: `PROVIDERS` is derived from `capabilities()`;
  `GET /connectors` returns `implemented`, `connectable`, `capability_status` and
  the canonical `note` for unimplemented rows; the test endpoint returns the
  canonical detail. Tool metadata is now filtered to actual `ToolSpec` objects,
  which also fixed a latent `'str' object has no attribute 'public'` crash when
  capability tool names were not in the active registry.
- `backend/app/provider_status.py`, `backend/app/api/providers.py`: both use
  `SLACK_NOT_IMPLEMENTED_DETAIL`; provider status marks `implemented: false`.
- `backend/app/api/integrations.py`: exposes `"capabilities"` and corrected
  adapter descriptions (database-backed synthetic CRM; sandbox transfer ledger).
- `client/src/pages/ConnectorCentre.jsx`: Slack row shows "Not implemented in this
  build — configuring credentials cannot create a connection", hides the
  Configure button for `implemented === false`, and the footer now states that
  Slack is a placeholder that cannot be connected by configuring a token.

## Verification
`test_slack_capability_is_consistent_everywhere`
(`backend/tests/test_repair_regressions.py`) asserts the same canonical string in
the capability registry, `/connectors`, `/providers`, `POST /connectors/slack/test`
and `/integrations`, with `ok: false` on the live test. Existing tests
`test_connectors_honest_status_and_registry`, `test_connector_test_persists_honest_status`
and `test_provider_status_never_reports_sandbox_as_live` still pass.

No policy or enforcement was weakened: an unimplemented provider is still never
reported as connected, and no new external side effect was added.
