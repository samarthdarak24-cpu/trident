# LIVE WORKFLOWS

Status legend: **PASSED**, **BLOCKED BY CREDENTIALS**, **PARTIAL** (only non-live parts verified).

Environment probe on 2026-12-14 (re-checked same day): no `GEMINI_API_KEY`, no Google OAuth credentials, no
`GITHUB_TOKEN`, no `MCP_SERVER_COMMAND` in the environment. Chrome 158 is installed and launches headlessly. A local
MCP demo server is available in the repository.

A gitignored root `.env` now exists, copied from `.env.example`, with locally generated `ENCRYPTION_KEY` (44 chars)
and `ANCHOR_KEY` (64 chars). All provider credential fields in it are deliberately empty. The backend previously
never loaded `.env` when started with `uvicorn --app-dir backend`; `python-dotenv` loading was added to
`app/core/config.py` and verified against the real server process. Installed `google-genai` is **3.9.0**, and Google's
published model list includes **`gemini-3.8-flash`**; the adapter's default model is therefore valid and the obsolete
`gemini-2.0-flash` default reported in the earlier brief was already absent from the code.

**The remaining live blockers are credentials only.** No live Gemini response, Google OAuth consent or Gmail message
was produced in this environment.

## Workflow A — Gemini live planning

| Step | Result |
|---|---|
| Connect Gemini | **BLOCKED BY CREDENTIALS** — `GEMINI_API_KEY` is absent |
| Submit unfamiliar task | **PARTIAL** — sandbox planner executes and is labelled `sandbox` |
| Verify real model plan | **BLOCKED BY CREDENTIALS** — no live Gemini pytest case exists; verify via provider test + a newly submitted task once a key is set |
| Execute authorized real tool | **PASSED** with GitHub public API (real external tool, not Gemini) |
| Verify result and inspect receipt | **PASSED** — GitHub re-fetch verification and receipt |

No live Gemini request is claimed. To unblock: set `GEMINI_API_KEY`, restart, open `/app/providers`, click
**Test connection**, then submit a task and confirm `planner: gemini`.

## Workflow B — Google Workspace / Gmail

| Step | Result |
|---|---|
| Connect Google Workspace | **BLOCKED BY CREDENTIALS** — OAuth flow implemented, no client id/secret/test account |
| Read a real test email | **BLOCKED BY CREDENTIALS** |
| Create a draft | **BLOCKED BY CREDENTIALS** |
| Request approval to send | **PARTIAL** — approval-bound send path implemented; synthetic `send_email` approval tested |
| Reject one operation | **PASSED** (synthetic approval flow) |
| Approve a separate operation | **PASSED** (synthetic approval flow) |
| Verify actual provider response | **BLOCKED BY CREDENTIALS** — Gmail verification re-fetch implemented |

Non-live tests cover OAuth state single-use, encrypted token storage, dynamic Gmail tool registration, and
disconnect cleanup. The Gmail tools use official Google REST endpoints and least-privilege scopes
(`gmail.readonly` + `gmail.compose`); no live token or message was fabricated.

## Workflow C — MCP

| Step | Result |
|---|---|
| Connect an MCP server | **PASSED** against the repository's local stdio MCP demo server |
| Discover tools | **PASSED** — `echo_ticket`, `customer_lookup` |
| Approve one tool | **PASSED** — persisted admin approval with risk/permission |
| Execute approved tool through gateway | **PASSED** — real MCP protocol call, result stored, receipt `verified` (shape) |
| Inspect actual output | **PASSED** — ticket JSON from the MCP server |
| Unauthorized tool cannot execute | **PASSED** — before approval and after revocation the run has no executable step and fails |

The MCP demo server is a local test server, not a third-party SaaS. Command allowlisting and no-shell parsing are
implemented; `MCP_ALLOWED_COMMANDS` should be set in production.

## Workflow D — Evaluator

| Step | Result |
|---|---|
| Log in as evaluator | **PASSED** |
| Submit independent custom task | **PASSED** (synthetic/GitHub tools) |
| Observe live events | **PASSED** — persisted custom SSE tail; reconnect test with `last` passes |
| Inspect tool execution evidence | **PASSED** — `/evaluations/evidence/{run_id}` + UI labels |
| Independently verify result | **PASSED** for GitHub via provider re-fetch; Gmail/MCP evaluator scenarios remain credential/config dependent |

## Workflow E — Restart recovery

| Step | Result |
|---|---|
| Restart backend during a long-running task | **PARTIAL** — startup recovery function is tested against a stale `RUNNING` run |
| Check task recovery | **PASSED** — stale run becomes `FAILED` with “possibly executed steps were NOT retried” |
| Confirm no duplicate execution | **PASSED** — no execution record is created by recovery |

A full OS-level kill during an active multi-step network task was not performed; the state machine and recovery
function are covered by tests, but this is not a substitute for a production chaos test.

## Browser runtime proof

| Check | Result |
|---|---|
| Browser binary detected | **PASSED** — Google Chrome 158.0.8127.108 |
| Playwright launch | **PASSED** — installed `playwright>=1.40` in `.venv-agt`, launched system Chrome headless |
| Navigation/extraction | **PASSED** — `https://example.com` title and body extracted |
| Screenshot | **PASSED** — 45,080 bytes captured |
| Session isolation/allowlist | **IMPLEMENTED** — new context per call, https-only, `BROWSER_ALLOWED_DOMAINS` |
| Form filling | **IMPLEMENTED** — separate high-risk `browser_fill_form`; submission requires approval; not live-tested |

## What remains genuinely blocked

1. Live Gemini authentication and planning (`GEMINI_API_KEY`).
2. Google OAuth consent, token refresh and Gmail delivery (`GOOGLE_CLIENT_ID`/`SECRET`/redirect URI + test account).
3. Slack integration (not implemented; no credentials).
4. Real SMTP delivery (`SMTP_*`).
5. External WORM audit anchoring and managed secret manager (deployment infrastructure).
6. Independent security review/penetration test.

## Verification performed this pass (2026-12-14)

| Command / check | Result |
|---|---|
| `python -m pytest -q` (venv `.venv-agt`, from `backend/`) | **67 passed, 1 skipped, 0 failed** |
| `python -m pytest -q tests/test_live_integrations.py -m integration -rs` | **1 skipped, 13 deselected** — `Google OAuth credentials are not configured` (clean skip, no fake pass) |
| `npm run build --prefix client` | **Passed** — 1970 modules, `dist` emitted; only the >500 kB chunk advisory |
| New test `test_local_env_file_is_loaded_and_process_environment_wins` | **Passed** — `.env` values load; process env still wins |
| `python -c "from app.core.config import settings; ..."` | **Passed** — `encryption_configured=True`, `anchor_key_length_ok=True`, `gemini_configured=False`, `google_configured=False`, `gemini_model=gemini-3.8-flash` (no secret values printed) |
| Live uvicorn on port 9000 + authenticated `GET /api/v1/providers` | `gemini | sandbox_planner_active | sandbox` |
| Live authenticated `POST /api/v1/providers/gemini/test` | `ok=false`, `status=sandbox_planner_active`, detail: `No GEMINI_API_KEY; sandbox planner is active. No live request was sent.`, `model=gemini-3.8-flash` |
| SDK/model compatibility | `google-genai 3.9.0` installed; `gemini-3.8-flash` present in Google's published model list and in the SDK's own docstrings/examples |
| `git check-ignore -v .env` | **Passed** — `.gitignore:10:.env` (local keys cannot be committed) |
| Evaluator probe: novel task + `/evaluations/evidence/{run_id}` + `/runs/{id}/events` | **PASSED for sandbox honesty only** — run `run-19917300` returned `FAILED`, evidence `execution_mode=sandbox`, `model_provider="local sandbox planner"`, labels `["SANDBOX EXECUTION"]`, 6 persisted events. The unfamiliar natural-language task could not be mapped to an authorized tool — exactly why a live model is required. Server stopped after probe. |
| Evaluator password note | The existing local database seeded `evaluator@aiguard.eval` with the historical `evaluator1234` password; changing `EVALUATOR_PASSWORD` in `.env` only affects a fresh database seed. Use the existing password for this local DB or recreate the DB. |

The server was stopped after the probe. A green provider status, a passing unit suite and a sandbox run are **not**
evidence of live Gemini or Gmail execution. The single complete live demonstration remains blocked until real
credentials are placed in `.env` by the operator.
