# MCP & Integrations

## Tool registry (`app/tools/registry.py`)

Each tool declares: name, description, JSON Schema, required permission, risk, provider, handler, timeout,
verification callable and a `synthetic` flag. The console shows the full registry at
`GET /api/v1/connectors/registry/tools`, including schema and verification method.

### Implemented tools

| Tool | Provider | Credentials | Verification |
|---|---|---|---|
| `github_repo_info` | GitHub public REST API | none (optional token) | re-fetch, compare provider `id` |
| `github_search_repos` | GitHub public REST API | none (optional token) | result-shape + provider ids/URLs |
| `get_ticket`, `search_customer`, `get_customer_details`, `send_email`, `export_customers`, `read_external_document` | sandbox | none | gateway decision only; clearly labelled synthetic |
| `create_report` | AIGuard | none | internal record |
| `browser_extract` | Playwright (optional) | none | navigation evidence; disabled by default |

**Only GitHub tools are genuine external integrations.** Synthetic tools exist for the original governance
security lab and evaluator scenarios; every response and the registry marks them `synthetic: true`, and the
UI never presents them as live company data.

## MCP client and governed execution (`app/ai_agents/mcp_adapter.py`, `app/mcp_execution.py`)

Uses the official MCP Python SDK over stdio. `MCP_SERVER_COMMAND` is trusted administrator configuration; optional
`MCP_ALLOWED_COMMANDS` requires an exact match. Commands are parsed without a shell and shell metacharacters are
rejected. `POST /connectors/mcp/discover` persists discovered tools as **unapproved** with their real schema.
An administrator must then approve each tool with an explicit risk and permission through
`POST /connectors/mcp/tools/{name}/approve`. Approval creates the governed `ToolDefinition`, assigns it to the
tenant's `AIGuardAgent`, registers a tenant-scoped dynamic tool, and (for high/critical risk) creates an approval
policy. Execution only happens through the AIGuard gateway; results are stored and verified by result shape.

Live-tested against the repository's local stdio server: discovery (`echo_ticket`, `customer_lookup`), approval,
gateway execution, stored result and receipt `verified`; unapproved and revoked tools cannot execute. A
third-party MCP server was not configured here.

## Integration centre (`/app/connectors`)

`GET /api/v1/connectors` reports each provider's status. **A connector is never shown as connected unless a
live test succeeded and credentials/config exist.** Google Workspace, Slack and MCP appear as `disconnected`
or `available` with an explicit hint about what is required. Secrets are encrypted with Fernet from
`ENCRYPTION_KEY` and never returned to the browser.

- `POST /connectors/{provider}/test` — real GitHub API call (or honest failure for unconfigured providers).
- `POST /connectors/connect` — stores an encrypted credential (admin only).
- `POST /connectors/{provider}/disconnect` — clears the credential (admin only).

### Credentials required by provider

| Provider | Credential | How to configure |
|---|---|---|
| GitHub | none for public data; optional `GITHUB_TOKEN` | env or Integration Centre (raises rate limit) |
| Gemini | `GEMINI_API_KEY` | `.env` / deployment secret — enables live planning |
| Google Workspace / Gmail | OAuth client id/secret, redirect URI, test-account consent | Implemented: `/connectors/google_workspace/oauth/start` → callback; tokens encrypted; Gmail tools registered after connection. Live test blocked by missing credentials |
| Slack | bot token (OAuth) | not implemented; provider remains disconnected |
| MCP server | `MCP_SERVER_COMMAND` + optional `MCP_ALLOWED_COMMANDS` | env; discover then admin-approve individual tools |

## Browser automation (optional, live-tested)

`app/tools/browser.py` uses Playwright with system Chrome/Chromium (auto-detected or `BROWSER_EXECUTABLE`):
https-only, `BROWSER_ALLOWED_DOMAINS` allowlist, private-IP/SSRF checks, isolated context per call, no credentials,
no CAPTCHA bypass. `browser_fill_form` is a separate high-risk tool; submission requires a bound approval.
Disabled unless `ENABLE_BROWSER=true` and a domain allowlist is set. Live-tested in this environment: Chrome
158.0.8127.108 launched headlessly, rendered a local probe, extracted `https://example.com` and captured a
45,080-byte screenshot. The earlier Application Control blocker did not affect this system Chrome probe.
