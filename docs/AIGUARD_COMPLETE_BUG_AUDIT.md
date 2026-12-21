# AIGuard — Complete Bug Audit (Baseline)

Captured from the live deployment (`https://aiguard-web-gw5v.onrender.com/app` /
`https://aiguard-api-6f3i.onrender.com/`) plus local code inspection of commit
`a313363` (working tree before the repair branch).

Every entry below is evidence-based: it was observed in the live browser or in the
local code/tests. No result is invented.

| ID | Area | Observed behaviour (evidence) | Root cause (code) | Severity | Status |
|----|------|-------------------------------|-------------------|----------|--------|
| BUG-1 | AI planner | A transaction prompt failed after ~107.8 s with an invalid-JSON planner error (`Model returned invalid JSON`). | `parse_plan_response` did a bare `json.loads` on the raw model text; no code-fence/trailing-text extraction, no schema model, no repair loop. `OpenRouterProvider.generate_plan` made a single completion call. | High | Fixing |
| BUG-2 | Synthetic CRM | ALLOW `get_customer_details` always returned fixed `Acme (synthetic)` / `C-101` fixtures (receipt `exe-b7ff8fc5`). | `execute_tool` in `governance.py` returned hard-coded dicts; no customer table existed. | High | Fixing |
| BUG-3 | Sandbox transfer | No transaction tool existed at all; the "transaction" scenario could not be demonstrated end to end. | Tool registry/seed lacked any transfer tool, ledger or policy. | High | Fixing |
| BUG-4 | Agent workspace memory | Follow-up "What was the customer's ID?" proposed tool `none` (`req-d17eb484`) instead of answering from the previous tool result. | `send_message` passed only `{role, content}` history; tool results/steps were not included in planner context and the deterministic path never answered follow-ups from persisted results. | High | Fixing |
| BUG-5 | Reports & Agent Registry | Reports cards showed intermediate/incorrect values (4 / 2 / 61 / 32) before a refresh; Agent Registry "Best agent" card showed `Most allowed: 0`. | `CountUp` animated stat values from 0, so intermediate numbers were rendered as if authoritative; Agents page computed ranking client-side from a truncated 200-row request feed instead of a server aggregation. | Medium | Fixing |
| BUG-6 | Integration status | Providers page said Slack is "NOT IMPLEMENTED"; Integration Centre said Slack shows disconnected "until an administrator configures OAuth credentials". | Two independent capability descriptions (`provider_status.py`, `connectors.py`) with no shared registry. | Medium | Fixing |
| BUG-7 | Audit chain counts | Dashboard showed 2,550 audit events while chain verification checked 2,520. | Independent ad-hoc counting queries (`audit_query.count()`, `verify_chain`, list endpoints) computed in separate snapshots instead of one authoritative chain snapshot. | Medium | Fixing |
| BUG-8 | Security Test Lab | 13/13 scenarios passed but argument tampering (`TAMPER_DETECTED`) was only covered by the audit-record tamper scenario, not by an approval argument-tampering scenario. | No scenario that mutates approval arguments and proves rejection. | Medium | Fixing |
| BUG-9 | CI | GitHub Actions run `50328078851` failed 2 Ollama tests (`test_ollama_provider_sends_bearer_token`, `test_ollama_health_requires_a_real_generation_probe`). | Fresh-boot `time.monotonic() < 120` made the probe cache lookup look like a cache hit (fixed in unpushed commit `c83c7a5`; verify on CI after push). | Medium | Fixing |

Baseline local test run before changes: `152 passed, 1 skipped`.

## Repair order

1. Inspect codebase (done).
2. Baseline bug report (this file).
3. Planner JSON and error recovery.
4. Synthetic CRM data.
5. Sandbox transfer tool.
6. Persistent agent conversation context.
7. Reports and registry calculations.
8. Integration capability registry.
9. Audit-chain single-snapshot verification.
10. Security regression tests.
11. Local test run.
12. Production data preserved (no destructive migrations; new tables only via `create_all`; seed is idempotent).
13. Commit and push to `origin/master`.
14. Render auto-deploy of existing `aiguard-api` / `aiguard-web`.
15. Live verification.
16. Final release report.
