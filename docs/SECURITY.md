# SECURITY

## Trust boundary

The **gateway and the governance engine are the only authority**. The browser, the AI model, the MCP server and
the agent framework are all untrusted proposers. None of them can submit a decision or execute a protected tool.

## Controls implemented

| Control | Implementation |
|---|---|
| Password hashing | Argon2id (`argon2-cffi`, OWASP baseline parameters) |
| Sessions | Opaque 256-bit token, only its SHA-256 stored server-side; HttpOnly, SameSite=Lax, Secure in production; 8 h expiry; revocation on logout |
| CSRF | SameSite cookie + Origin allowlist on every unsafe method |
| Authorization | FastAPI dependencies for every protected route; role checks + API-level 403; UI hiding is not the boundary |
| Organization scoping | `organization_id` on all organization-owned tables; the demo runs one organization |
| Fail-closed policy | Unknown agent/tool, disabled agent/tool, missing permission, invalid arguments, oversized arguments or no match → DENY. Custom rules with matchers compile into the evaluator (DENY > REQUIRE_APPROVAL > ALLOW). |
| Approval binding | SHA-256 of canonical arguments, 15-min expiry, single use, conditional DB update, policy re-evaluation before execution |
| Audit | Org-scoped SHA-256 hash chain, verification endpoint, first-failure reporting, signed checkpoint anchors, JSON/CSV export |
| Idempotency | Unique idempotency key at the execution boundary; replay returns the original request |
| Input validation | Pydantic schemas, length caps, tool-name regex, required-argument checks, optional per-tool JSON Schema, 8 KB argument cap, 256 KB body limit |
| Rate limiting | In-memory per-IP/path window (240/min default; disabled in the test environment) |
| Secret handling | No plaintext credentials in the DB; argument keys matching password/secret/token are masked in previews |
| Error responses | Generic 500 body; correlation ID; no stack traces to clients |
| SQL injection | SQLAlchemy parameterized queries throughout |
| CSV export | Field quoting; no formula-injection mitigation (documented gap) |

## Prompt injection

AIGuard does not claim prompt-injection detection. It limits blast radius structurally: the model has no tool
credentials, only registered tools with explicit agent permissions can run, and arguments are validated and
hashed. A successful injection is still bounded by the same permissions as the agent.

## Known limitations (honest)

- Synthetic protected tools only; no external system is connected.
- Single organization in the demo. Cross-org isolation is modelled in the schema but not exercised by a second tenant.
- No MFA/SSO/SCIM, no custom roles, no dual control (four-eyes) for approvals.
- Changing a password does not revoke other sessions.
- The local audit chain is tamper-evident against edits/removals/reordering. Signed anchors (HMAC checkpoints) also
  detect a full rewrite that rebuilds every hash, provided the anchor key is protected. Shipping the anchor head to an
  external WORM store or timestamp authority is still required for third-party immutability.
- Argument validation supports per-tool JSON Schema when configured, plus built-in checks and an 8 KB cap; it is not
  a formal proof of tool safety.
- The Microsoft AGT adapter is optional and is not the decision authority. OpenAI Agents SDK imports were verified in
  an isolated venv but no live model run was possible without an API key. MCP tool discovery is verified against a
  local server; invocation stays behind registration and the gateway.
- Rate limiting is per-process memory, not edge-limited.
- No independent security review or penetration test exists. Do not claim one.
- Demo credentials (`demo1234`) are public knowledge; demo login is disabled in production unless explicitly allowed.

## Production hardening checklist

1. Replace `ALLOW_DEMO_LOGIN` and seeded accounts; rotate `JWT`/session secrets.
2. Run PostgreSQL with backups, TLS, and least-privilege credentials.
3. Put the API behind HTTPS and a real edge rate limiter.
4. Ship the signed audit anchor head to an external WORM store/timestamp authority and define retention/legal hold.
5. Add MFA/SSO, session listing/revocation, password-change session invalidation.
6. Add per-tool JSON Schema, payload caps and canonicalisation limits.
7. Register only real tools with narrow adapters; never give agents direct credentials.
8. Commission an independent review before any external deployment.
