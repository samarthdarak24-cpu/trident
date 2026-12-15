# PROVIDER CONFIGURATION — Multi-Provider Free AI & Email

Updated 2026-12-15. Strict statuses: **IMPLEMENTED AND LIVE-TESTED**, **IMPLEMENTED BUT NOT LIVE-TESTED**,
**BLOCKED BY CREDENTIALS**, **BLOCKED BY CONFIG**, **UNAVAILABLE**.

## AI providers

| Provider | Env | Model | Free-only | Status |
|---|---|---|---|---|
| OpenRouter | `OPENROUTER_API_KEY` | `openrouter/free` (zero-pricing verified live) | pricing confirmed from live `/api/v1/models` | **IMPLEMENTED AND LIVE-TESTED** |
| Gemini | `GEMINI_API_KEY` | `gemini-3.8-flash` | `GEMINI_FREE_TIER_CONFIRMED=true` (free-tier quota metric observed) | **IMPLEMENTED**; live health intermittently 429/503/504 (Google quota/capacity) |
| Ollama | `OLLAMA_BASE_URL` | `OLLAMA_MODEL=qwen3.5:4b` | local, no cost | **IMPLEMENTED AND LIVE-TESTED** — real generation probe + complete UI agent run (see below); OpenRouter remains available as a separate selection |

### Free-only cost control

`FREE_ONLY_MODE=true` (default) enforces:
- OpenRouter: requested model must appear in the live `/api/v1/models` list with `pricing.prompt == 0` and
  `pricing.completion == 0`; otherwise `PUT /providers/select` returns HTTP 400 (`blocked in FREE_ONLY_MODE`).
  Verified: `openai/gpt-4o` rejected, `openrouter/free` accepted.
- Gemini: requires explicit `GEMINI_FREE_TIER_CONFIRMED=true` (billing status is account-specific and cannot be
  proven from the key). Never auto-switches to a paid model.
- Per-tenant request/token/cost usage persisted in `provider_selections`; daily limits via
  `TENANT_DAILY_REQUEST_LIMIT` / `TENANT_DAILY_TASK_LIMIT`.
- Unknown/unpriced models are rejected rather than assumed free.

### OpenRouter live evidence (2026-12-15)

- Live `/api/v1/models`: 434 models, 16 zero-priced; `openrouter/free` selected.
- Live chat completion returned `usage.total_tokens=48, cost=0` during discovery.
- Selected live in the website on 2026-12-15 (`PUT /providers/select` → `connected_tested`); website runs
  `run-f36c689d` (GitHub README), `run-63412273` (approved MCP) and `run-693460bd` (approval) recorded
  `final_response.mode=live` with `openrouter/free`, cost 0 and real token counts.
- End-to-end run `run-...` (admin demo org): `ai_provider=openrouter`, `ai_model=openrouter/free`,
  `provider_mode=live`, `plan.planner=openrouter`, steps `github_repo_info` (verified by GitHub re-fetch) and
  `create_report` succeeded; usage recorded `request_count=1, total_tokens=1615, estimated_cost=0`.

### Gemini live evidence

- New key: plain generation returned `OK`; structured plan returned 504/503 then `429 RESOURCE_EXHAUSTED`
  (`generate_content_free_tier_requests`, limit 20). Treated honestly as rate-limited; no paid fallback attempted.
- Provider test previously reached `connected_tested` on the earlier key before quota exhaustion.
- Adapter supports structured JSON, plain-JSON fallback (still live Gemini, parsed by the same validator),
  bounded retries for 429/503/504 (`GEMINI_MAX_ATTEMPTS`).

### Ollama (live-verified 2026-12-15)

- Environment: Ollama 0.40.22 on Windows; RTX 3050 Laptop GPU (4 GB VRAM), 15.4 GB RAM (~3.2 GB free at
  inspection), 112 GB free disk. Chosen model **`qwen3.5:4b`** (3.3 GB installed) — fits the 4 GB VRAM and
  available RAM comfortably; `9b` was not pulled to avoid paging/heavy RAM pressure. Pulled once with
  `ollama pull qwen3.5:4b`; `ollama list` shows `qwen3.5:4b d8b0f5e9760c 3.3 GB`.
- Config (existing names only, in gitignored `.env`): `OLLAMA_BASE_URL=http://localhost:11434`,
  `OLLAMA_MODEL=qwen3.5:4b`, `OLLAMA_TIMEOUT_SECONDS=180`. The backend is not containerized, so `localhost`
  is the Windows host. No internet-facing exposure was created.
- Adapter hardening (`OllamaProvider`): health check now performs a **real generation probe** (cached 120 s)
  before reporting `connected_tested`; planning uses `/api/chat` with the same strict system prompt/schema
  as OpenRouter, structured JSON output, and one corrective retry on invalid JSON; token usage is recorded
  from `prompt_eval_count`/`eval_count`. Key diagnosis: with hybrid thinking enabled, a final-response
  generation timed out at 186 s — sending `"think": false` reduced it to ~6 s (probe 8 s, plan ~16 s).
- Direct API verification: `/api/tags` lists the model; plain chat returns `OK`; schema-constrained JSON
  returns a valid plan naming `github_get_readme`; native tool calling returns a `get_weather` tool call
  for Paris.
- Website verification: `/app/providers` → selected Ollama through the normal UI (`Active: ollama`,
  `Connected and tested`, last persisted probe `connected_tested`). Submitted via `/app/runs`:
  "Find a public GitHub repository related to AI-agent security…" → **`run-3fa80f42` COMPLETED** with
  `ai_provider=ollama`, `ai_model=qwen3.5:4b`, `provider_mode=local`, planner `ollama`,
  `github_research_readme` + `create_report` both `ALLOW / WITHIN_ASSIGNED_SCOPE`, receipt
  `exe-2e3cc518` `verified`, 5439 tokens cost 0, live local final answer, 17 ordered events, evidence
  2 receipts + 4 audit events; browser reload persisted all fields. Gateway proof under Ollama selection:
  unapproved MCP `DENY` Δ0 (`req-95219ae7`), approved `ALLOW` invoked Δ+1 (`req-83b32971`), revoked
  `DENY` Δ0 (`req-4ee07bac`).
- Limitations: local latency is seconds-to-tens-of-seconds per generation (vs ~1 s hosted); `4b` plan
  quality is weaker than frontier models (planner validation + gateway remain the enforcement boundary);
  if Ollama is down/model missing, selection and runs fail explicitly and the labelled sandbox fallback
  is used — never a silent provider switch. OpenRouter (`openrouter/free`) remains selectable separately.

## Provider manager interface

`backend/app/provider_manager.py` implements `BaseProvider` with:
`health_check()`, `generate_plan()`, `generate_response()`, `get_usage()`, `get_model_information()`, `close()`.
Adapters: `GeminiProvider`, `OpenRouterProvider`, `OllamaProvider`. Tenant selection is persisted in
`provider_selections` and the selected provider/model/mode is stored on every `agent_runs` row.

## Resend (transactional outbound email)

- Env: `RESEND_API_KEY`, `RESEND_FROM_EMAIL`.
- Implemented in `backend/app/resend_mail.py`; wired as primary sender in `app/mail.py` (SMTP fallback).
- Verified key is **send-restricted** (all management endpoints return 401 `restricted_api_key`), so sender-domain
  verification cannot be queried with it.
- **Status: BLOCKED BY CONFIG** — `RESEND_FROM_EMAIL` and an authorized verified test recipient were not supplied;
  no delivery is claimed. `POST /providers/resend/test-send` requires an explicit authorized recipient and records
  the real provider message id on success.
- Resend is outbound only; it is NOT used for Gmail inbox read/search.

## Gmail OAuth

- `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` are absent and no dedicated test account/consent exists (the
  redirect URI is present locally). To unblock: create an OAuth client with the Gmail API enabled, set the three
  values (redirect URI must match the API origin in use), then connect only a dedicated test account.
- `GOOGLE_API_KEY` (`AIza...`) is a Google Cloud API key, NOT Gmail OAuth credentials, and is never treated as such.
- **Status: BLOCKED BY CREDENTIALS.**

## GitHub (optional token)

- Env: `GITHUB_TOKEN` (optional), `GITHUB_API_BASE` (default `https://api.github.com`).
- Without a token, public read-only REST works within unauthenticated limits (core 60/hour,
  search 10/min per IP). Exhaustion surfaces honestly as
  `GitHub API rate limit reached. Configure GITHUB_TOKEN to raise the limit.` and the provider test
  records `service_unavailable` — never a fabricated success.
- With a token it is used **server-side only** (`Authorization: Bearer …` in `app/tools/registry.py`);
  it never reaches the frontend, logs, audit payloads or model context. Create a classic PAT with
  `public_repo` read scope (or fine-grained read-only Contents/Metadata), put it in the gitignored
  `.env` as `GITHUB_TOKEN=…`, restart the backend, then run **Test connection** on `/app/providers`.
  Never paste it into chat, issues or commits.
- Verified 2026-12-15 (no token configured): search/info/README tools live-tested, provider test
  `connected_tested` after quota reset, honest 403 recorded during exhaustion.

## Browser automation (local development)

- Env: `ENABLE_BROWSER=true`, `BROWSER_ALLOWED_DOMAINS=example.com` (narrow allowlist),
  optional `BROWSER_EXECUTABLE`. Disabled by default; enabling registers `browser_extract`
  (low risk) and `browser_fill_form` (high risk, approval-required before submission).
- Guards kept intact: HTTPS-only, SSRF `assert_public_url` + domain allowlist, isolated Playwright
  context, no credentials/CAPTCHA bypass. Non-allowlisted hosts fail in the adapter with no navigation.
- Verified 2026-12-15 on this machine: provider probe `connected_tested` (Chrome 158 launch),
  `browser_extract` on `https://example.com/` returned the real page text/screenshot (45,080 bytes),
  `http://` denied by schema, non-allowlisted host rejected, `browser_fill_form` paused at
  `REQUIRE_APPROVAL` (`BROWSER_FORM_SUBMISSION_APPROVAL`) and was rejected without execution.
  Keep disabled outside a safe test environment; never widen the allowlist to arbitrary sites for demos.

## API endpoints added

- `GET /api/v1/providers` — includes `ai_providers`, `active_provider`, `free_only_mode`.
- `PUT /api/v1/providers/select` — admin selects provider/model (free-only validated).
- `GET /api/v1/providers/usage` — tenant usage, tokens, cost, limits.
- `POST /api/v1/providers/resend/test-send` — real test email to an explicit authorized recipient.

## Local MCP demo server (live verification)

`MCP_SERVER_COMMAND` and an exact `MCP_ALLOWED_COMMANDS` entry in the gitignored root `.env` point at
`.venv-agt/Scripts/python.exe backend/mcp_demo_server.py`. Live on 2026-12-15: provider test discovered
`echo_ticket` + `customer_lookup`; an admin approved `echo_ticket` in the UI; a website run executed it
through the gateway with `ALLOW / WITHIN_ASSIGNED_SCOPE`, a `verified` receipt and a live final answer.
Unapproved `customer_lookup` is not exposed to the planner and a direct gateway call returns
`DENY / UNKNOWN_TOOL`. Discovery never grants execution permission.


## Ultimate audit provider statuses (2026-12-15)

Live health tests from the running backend: ollama `connected_tested` (active, `qwen3.5:4b`), openrouter `connected_tested` (`openrouter/free`), gemini `rate_limit` (429), github `service_unavailable` (unauthenticated HTTP 403), mcp `connected_tested` (2 tools), browser `connected_tested` (Chrome 158), google_workspace/resend/slack `disconnected`. `FREE_ONLY_MODE=true` retained; no paid calls.
