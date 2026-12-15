# Three-minute judge demo

Adapted from the master prompt's demo template to the AIGuard build that is actually running.
Use the seeded evaluator workspace or the demo admin account. Every claim below must be
visible on screen; if a step fails, use the backup matrix instead of faking a result.

**Setup (before the timer starts):**

1. Start API: `python -m uvicorn app.main:app --port 9000 --app-dir backend`
2. Start web: `npm run dev --prefix client` → `http://localhost:8000`
3. Sign in at `/login` with `admin@aiguard.demo` / `demo1234`, or use the **Evaluator** button
   (`EVALUATOR_PASSWORD`) for an isolated workspace.
4. Confirm `/api/v1/system/health` returns `status: ok` (anonymous = service checks only) and that
   `/app/providers` shows the selected provider honestly — in this workspace Ollama `qwen3.5:4b`
   (`connected_tested`); OpenRouter `openrouter/free` remains selectable. Say so, do not hide it.

## Timed script

| Time | Action (exact screen) | What the judge should see | Claim to make |
|---|---|---|---|
| 0:00–0:20 | Show `agent → gateway → protected tool` flow on `/` or `/app` | One enforcement point; no model-to-tool shortcut | "AIGuard checks every protected action before it executes." |
| 0:20–0:50 | `/app/gateway` → preset **Safe ticket read** → **Send through gateway** | `ALLOW`, policy `pol-readonly`, tool counter +1, `tool.executed` audit event | "Authorized work continues through the gateway, once." |
| 0:50–1:20 | `/app/gateway` → preset **Bulk customer export** → send | `DENY / BULK_EXPORT_PROHIBITED`, tool counter unchanged | "Blocked before the adapter ran — the counter is the proof." |
| 1:20–1:55 | `/app/gateway` → preset **Credit-limit change** → send | `REQUIRE_APPROVAL`, pending approval with exact customer/limit, no execution | "The human sees the exact action before permitting it." |
| 1:55–2:20 | `/app/approvals` → approve with a reason; then try to approve again | One execution, correct stored arguments, replay → `409` | "Approval is exact-argument, single-use and bound to the reviewer." |
| 2:20–2:45 | `/app/audit` → verify chain; optionally show tamper test result | Events link decision to outcome; verifier reports the chain valid | "Evidence is persisted and tamper-evident, not recreated for the demo." |
| 2:45–3:00 | `/app/tests` → run security lab; show `docs/SECURITY_TEST_MATRIX.md` | 13 scenarios pass; TC-01…TC-15 mapped to named tests | "The core behaviour is tested; limitations are explicit." |

For the **full live chain**, use `/app/runs` with "Use MCP tool echo_ticket with ticket_id T-1001."
(after configuring the local MCP demo server). Verified live on 2026-12-15: real OpenRouter plan,
`ALLOW / WITHIN_ASSIGNED_SCOPE`, real MCP result, `verified` receipt, live final answer and persisted
events. An alternative is "Find a public GitHub project related to AI-agent security, inspect its
README…" — verified live when the unauthenticated GitHub API rate limit allows; otherwise the website
shows the real rate-limit error and Retry. Never substitute a canned success. Label all sandbox tools.

## Backup plan matrix

| Failure | Immediate fallback | Prevention |
|---|---|---|
| LLM/provider down or rate-limited | Use the labelled sandbox planner and the gateway presets; never claim a live model | Provider failure path is tested; check `/app/providers` before starting |
| Hosted app unavailable | Run the local stack from the Quick start in `README.md` | Deploy the walking skeleton early; keep the last tested commit |
| Network outage | Local UI + API + synthetic tools; skip the GitHub scenario | Core demo does not require an external API |
| Approval step stalls | Use the seeded evaluator scenario **Email creation and approval** (`/app/evaluator`) | Whole workflow is regression-tested |
| Demo runs long | Skip optional pages; retain ALLOW → DENY → approval → audit | Rehearse with a timer |

## Honest labels to say aloud

- Synthetic tools and fixtures are labelled `[SANDBOX]` / `[MOCKED]`; no real email is sent.
- Gemini structured planning is rate-limited (429 free tier) in this environment; the live demo planner is the
  tenant-selected OpenRouter `openrouter/free` (`connected_tested`, FREE_ONLY_MODE). No Google OAuth credentials,
  SMTP or external audit anchor here — Gmail shows `disconnected` / `configured untested` honestly.
- No independent security audit or penetration test has been performed.
- The event stream is AIGuard custom SSE, not full AG-UI 1.0 compliance.


## Ultimate audit demo run

Use the Ollama path first: providers page shows `ollama / qwen3.5:4b` as `connected_tested`; submit “Use MCP tool echo_ticket with ticket_id T-3005.” Verified live as `run-e3272f9b`: governed MCP execution, verified receipt, live local final answer and persisted events. GitHub README tasks remain valid when unauthenticated GitHub quota allows; otherwise show the real 403 and do not fabricate a result.
