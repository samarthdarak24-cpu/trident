# SECURITY

## Trust boundary

The **AIGuard gateway and governance engine are the only authority**. The browser, the language model, MCP
adapters, retrieved documents and the agent framework are all *proposers*. They cannot grant permission,
execute a tool directly, or override a policy decision.

The model sees tool metadata (names, descriptions, JSON Schemas) and tenant-scoped memory selected by the
runtime. It never receives connector credentials. Every proposed tool call is revalidated and submitted through
`run_gateway()`; the gateway validates arguments, evaluates policy, creates an approval when required, executes
the registered handler exactly once, and appends the audit event.

## Identity, sessions and authorization

| Control | Implementation |
|---|---|
| Password hashing | Argon2id (`time_cost=2`, `memory_cost=19456`, `parallelism=1`, 32-byte hash, 16-byte salt) |
| Sessions | Opaque 256-bit token; only its SHA-256 hash is stored. HttpOnly cookie, `SameSite=Lax`, `Secure` in production, configurable expiry (8 h default), revocation on logout and password reset |
| Registration | `POST /auth/register` creates an isolated organization and its first `company_admin`; workspace tools/agent/policies are bootstrapped for that tenant only |
| Reset / verification | Single-use, hashed, expiring tokens. Delivered by SMTP when configured; dev-only token returned in non-production when mail is unavailable. Production startup refuses to run without SMTP configuration |
| Revocation | `POST /auth/logout-all` revokes every active session; password change revokes all other sessions; password reset revokes all sessions; Google revoke endpoint clears local tokens and calls Google revocation |
| Production guard | `AIGUARD_ENV=production` refuses to start if `ENCRYPTION_KEY`/`ANCHOR_KEY` are weak/missing, demo login is enabled, evaluator credentials are weak while enabled, cookies are not secure, CORS origins are not HTTPS, SMTP is unconfigured, an MCP command is not explicitly allowlisted, or browser automation lacks allowed domains |
| Roles | Four platform roles (`platform_admin`, `company_admin`, `employee`, `evaluator`) plus three legacy governance roles (`admin`, `analyst`, `approver`) |
| Capability matrix | `backend/app/platform_security.py::CAPABILITIES` is the server-side source of truth. UI checks are convenience only |
| Tenant isolation | Every platform table carries `organization_id`. `org_id(user)` derives the tenant from the authenticated session; cross-tenant resources return `404`, not `403`, to avoid existence leaks |
| Evaluator isolation | The evaluator signs in to a separate seeded tenant. Its reset endpoint deletes only evaluator-owned runs/evidence and refuses non-evaluator callers |
| Origin / body / rate limits | Unsafe methods require an allowed `Origin`; bodies are capped at 256 KB; in-process per-IP/path rate limit (240/min default, disabled in tests) |

Legacy `/auth/me` capability booleans still reflect the original three-role console. Protected platform routes use
the newer capability matrix directly, so a stale UI flag cannot widen server access.

## Tool and model safety

* Tool definitions live in `backend/app/tools/registry.py`. Each declares a JSON Schema, risk level, required
  capability, provider, timeout, handler and verification method.
* `validate_plan()` rejects unknown tool names, invalid argument shapes and model-supplied risk/approval claims
  that contradict the registry. Risk and approval requirements are derived from the registry, not trusted from
  the model.
* The gateway applies identity, agent assignment, policy precedence and an 8 KB argument cap before any handler
  runs. DENY never executes; ALLOW executes once.
* The prompt explicitly treats documents, tool results and web content as untrusted data. Tool observations stored
  in short-term memory are marked `trusted: False`.
* **Prompt injection is not “detected” by a classifier.** Its blast radius is bounded: no credentials reach the
  model, only registered tools can be called, and the gateway re-evaluates every call.
* Two GitHub tools use the official public REST API and are genuinely live. All other non-GitHub tools are
  synthetic and are labelled `synthetic: true` in the registry and UI. They never claim to be live company data.
* Browser automation (`browser_extract`) is opt-in via `ENABLE_BROWSER=false` by default. When enabled it is
  restricted to an allowlist via `assert_public_url()`; it was not exercised here because Chromium is blocked by
  this host's Application Control policy.

## Approvals

Sensitive steps pause the run in `WAITING_FOR_APPROVAL`. The approval record binds `SHA-256(canonical(arguments))`,
expires after `APPROVAL_TTL_MINUTES` (15 default), is single-use, and is re-evaluated against current policy before
execution. A changed argument, expiry, policy change or replay returns `409`/`410` and does not execute. Approve or
reject resumes the paused run exactly once; rejection is recorded in the receipt and final answer.

## Credentials

| Surface | Handling |
|---|---|
| Connector secrets | Fernet-encrypted at rest in `connector_credentials`; plaintext is never returned by the API |
| Encryption key | Derived from `ENCRYPTION_KEY`; production fails closed with `503` if unset. A clearly-labelled local dev key is used only outside production |
| Model key | `GEMINI_API_KEY` is read server-side from the environment and is never exposed through status or logs |
| GitHub token | Optional; raises rate limit. Public data works without it |
| Redaction | `platform_security.redact()` masks password/secret/token/authorization/api_key/credential fields before previews; spans filter the same keys |
| Webhooks | `webhooks.verify_signature()` validates `t=...,v1=...` HMAC-SHA256 with a 5-minute tolerance and constant-time comparison. No production webhook receiver is enabled by default |

## Audit and integrity

* Governance decisions and account events append to an organization-scoped SHA-256 hash chain
  (`audit_events`), with signed HMAC checkpoints (`audit_anchors`).
* Agent runs add durable `run_events` with **AIGuard custom SSE** envelopes (AG-UI-shaped but not AG-UI 1.0
  compliant; see [`EVENT_PROTOCOL.md`](EVENT_PROTOCOL.md)). The SSE endpoint tails persisted rows and supports
  `Last-Event-ID`; no event is emitted without a stored record.
* Execution receipts record provider, provider reference, status, verification status, duration and errors.
  Verification for GitHub uses a re-fetch/result-shape check and reports `failed` or `mismatch` honestly.
* Metrics are computed from persisted records and return `null` when there is no data.

## Network and input protection

CORS allowlist (`CLIENT_ORIGIN`), unsafe-method `Origin` check, request body cap, rate limiting, Pydantic schemas,
tool-name regex, per-tool JSON Schema, GitHub repo/query validation, `follow_redirects=False`, and SSRF-safe URL
checking (HTTPS only, no embedded credentials, private ranges rejected). SQL access uses SQLAlchemy
parameterized queries. Error responses are generic; correlation IDs are returned instead of stack traces.

## Known limitations — honest

- No SSO/SAML/OIDC, MFA, SCIM, custom roles or four-eyes/dual-control approval.
- No external secret manager; `ENCRYPTION_KEY` and `ANCHOR_KEY` must be protected by the deployment.
- Rate limiting is per-process memory, not edge/distributed limiting.
- The local audit chain is tamper-evident and signed anchors detect a full rewrite **if the anchor key is
  protected**. External WORM/timestamp anchoring is not configured.
- CSV export quoting exists but formula-injection mitigation is not implemented.
-Changing a password does **not** revoke other sessions; password reset does.
- Live Gemini planning is implemented with structured JSON output and a live provider test, but was not exercised
  here: no `GEMINI_API_KEY` was available. Sandbox planning is explicitly labelled and never reported as live.
- Google OAuth/Gmail is implemented against official REST endpoints with encrypted tokens, refresh, revoke,
  approval-bound send and re-fetch verification, but no live consent/delivery test was possible without client
  credentials and a test account.
- MCP discovery, admin approval and governed execution are live-tested against the repository's local stdio MCP
  server. `MCP_SERVER_COMMAND` is trusted admin configuration with optional exact allowlist and no shell. A
  third-party MCP server was not configured. Slack is not implemented.
- Browser automation now launches the system Chrome 158 headlessly through Playwright, renders a probe, extracts
  `example.com`, and captures a screenshot. Form filling is implemented as a separate high-risk tool; form
  submission was not live-tested against a real third-party form.
- External WORM/timestamp audit anchoring, SSO/MFA/SCIM, managed secret manager, HA and a full chaos restart test
  are not implemented. Retention is available as a dry-run-by-default script, not an automatic scheduler.
- No independent security review or penetration test has been performed. Do not claim one.

## Production hardening checklist

1. Set `AIGUARD_ENV=production`, real `ENCRYPTION_KEY`, `ANCHOR_KEY`, `SESSION_COOKIE`, and disable demo/evaluator
   login unless explicitly required.
2. Use PostgreSQL with TLS, backups and least-privilege credentials; run Alembic migrations before accepting traffic.
3. Terminate HTTPS at a trusted proxy, set `COOKIE_SECURE=true`, set `CLIENT_ORIGIN` to the real origin, and add an
   edge rate limiter.
4. Ship the signed audit anchor head to an external WORM store or timestamp authority.
5. Configure a mail provider so reset/verification tokens are delivered rather than returned in API responses.
6. Register only real tools with narrow scopes; keep browsers/discretionary network egress disabled unless needed.
7. Add MFA/SSO, session listing/revocation, and password-change session invalidation before broad internal rollout.
8. Commission an independent security review before any external deployment.
