# DATABASE SCHEMA

## Storage and migration model

* Default: SQLite at `backend/data/aiguard.db` (`DATABASE_URL=sqlite:///...`).
* Deployment: PostgreSQL via `DATABASE_URL=postgresql+psycopg://...`. The SQL is SQLAlchemy 2.x and avoids
  backend-specific raw SQL.
* `init_db()` imports both `app.models` (original governance schema) and `app.models_platform` (additive platform
  schema) before `Base.metadata.create_all()`. The app therefore starts on an empty database with all 41 domain
  tables plus `alembic_version`.
* Managed upgrades use four Alembic revisions:

| Revision | File | Purpose |
|---|---|---|
| `5c8e35bc1c26` | `5c8e35bc1c26_initial_schema.py` | Original governance schema |
| `cb399ded1da6` | `cb399ded1da6_policy_matchers_tool_schema_audit_.py` | Policy matchers, tool JSON Schema, audit anchors |
| `d7e9f1a2b3c4` | `d7e9f1a2b3c4_autonomous_agent_platform.py` | Tenant/membership, runs, events, evidence, memory, connectors, evaluation |
| `a1b2c3d4e5f6` | `a1b2c3d4e5f6_live_integrations.py` | OAuth tokens/states, provider health tests, approved MCP tools |

Run `alembic upgrade head` before serving traffic on a managed database. Timestamps are ISO-8601 strings,
matching the existing console. IDs are prefixed strings (`org-`, `usr-`, `run-`, `tc-`, `rcp-`, …).

## Tenant model

`organizations` is the tenant root. `users.organization_id` determines the caller's workspace. Every platform-owned
table repeats `organization_id`, so tenant filters are simple and indexable. `org_id(user)` is the only supported
way to derive the value in application code; cross-tenant resource IDs are reported as `404`.

The evaluator is a seeded, isolated organization (`AIGuard Evaluator Workspace` by default). Registration creates
one new organization plus its first `company_admin`. `organization_members` and `invitations` record membership
history alongside the user's primary role.

## Original governance tables (20)

| Table | Contents |
|---|---|
| `organizations` | Tenant root: id, name, creation time |
| `users` | Email, Argon2id hash, display name, role, active flag, last login, organization |
| `sessions` | Opaque session token hash, expiry, IP/UA, revocation |
| `agents` | Registered agent identity and status |
| `tool_definitions` | Original governed tool catalogue, required args, sensitivity |
| `agent_tool_permissions` | Agent-to-tool grant pairs |
| `policies` / `policy_versions` | Core and custom rules, enabled flag, matcher/condition config, version snapshots |
| `action_requests` | One gateway submission: agent, tool, arguments hash, decision, reason code, policy version |
| `approvals` | Bound approval: request id, argument hash, expiry, status, reviewer and reason |
| `execution_records` | Single authorized execution result and provider/sandbox output |
| `audit_events` | Canonical decision/account event with sequence and SHA-256 chain hash |
| `audit_anchors` | Signed HMAC checkpoint of an audit head |
| `security_test_runs` / `security_test_results` | Bounded security-lab scenarios and their persisted outcomes |
| `integration_configurations` | Legacy integration records |
| `notifications` | In-app notifications scoped to user/role |
| `simulated_emails` | Sandbox email fixture store; never represents real delivery |
| `agent_threads` / `agent_thread_messages` | Workspace thread history and message roles |

## Platform tables (21)

### Identity and workspace

| Table | Contents | Key constraints |
|---|---|---|
| `organization_members` | Membership role, inviter, created time | unique (`organization_id`, `user_id`) |
| `invitations` | Email, role, hashed token, status, inviter, expiry, acceptance | unique `token_hash` |
| `password_reset_tokens` | Hashed token, user, expiry, use timestamp | unique `token_hash` |
| `email_verification_tokens` | Hashed token, user, expiry, verification timestamp | unique `token_hash` |

### Agent definitions and runs

| Table | Contents | Key constraints |
|---|---|---|
| `agent_definitions` | Name, description, model, system prompt, `allowed_tools` JSON allowlist, status | unique (`organization_id`, `name`) |
| `agent_runs` | Instruction, state, plan JSON, final answer, error, model mode, idempotency key, token usage, attempt, timings | unique `idempotency_key`; index (`organization_id`, `state`, `created_at`) |
| `run_events` | Durable AG-UI-shaped event envelope: sequence, event id, type, data JSON, timestamp | unique (`run_id`, `sequence`) |
| `execution_steps` | Planned step: key, position, action, tool, arguments, risk, approval flag, reason, status, timings | unique (`run_id`, `step_key`) |
| `tool_calls` | Proposed call: step key, tool, arguments, argument hash, gateway request id, decision, reason, provider, status | indexes on tenant, run, step, request |
| `tool_results` | Authorized result, provider reference, status | FK to `tool_calls` |
| `execution_receipts` | Material-operation evidence: execution id, provider, status, provider reference, verification status/detail, duration, error | FK to `tool_calls` and `agent_runs` |
| `artifacts` | Run outputs such as `execution-report` JSON | FK to `agent_runs` |
| `memories` | `short`, `long` or `task` scope; key, content JSON, expiry; external observations marked untrusted | index (`organization_id`, `scope`, `key`) |
| `connector_credentials` | Provider, display name, Fernet-encrypted secret, auth type, scopes, status, last success/error | unique (`organization_id`, `provider`) |
| `evaluation_scenarios` | Seeded evaluator instructions, expected tools and category | unique (`organization_id`, `key`) |
| `evaluation_runs` | Evaluator-to-run mapping, scenario (nullable for custom tasks), status, score JSON, notes | FKs to scenario, run, evaluator |
| `usage_records` | Tokens, tool usage or cost observations by tenant/run/user | indexes on tenant, run, user, kind |

### Live integration tables (4, migration `a1b2c3d4e5f6`)

| Table | Contents | Key constraints |
|---|---|---|
| `oauth_tokens` | Per-tenant provider OAuth tokens encrypted with Fernet, token type, scopes, expiry, status, last error | unique (`organization_id`, `provider`) |
| `oauth_states` | Short-lived single-use CSRF state hash, org, user, provider, expiry/use timestamp | unique `state_hash` |
| `provider_tests` | Persisted live health-check result: provider, status, detail, model, scopes, actor, timestamp | index (`organization_id`, `provider`, `checked_at`) |
| `mcp_approved_tools` | Discovered MCP tool: server key, name, description, input schema, admin-assigned risk/permission, approved/enabled, verification and error | unique (`organization_id`, `server_key`, `tool_name`) |

## Run lifecycle persisted in `agent_runs.state`

```
CREATED → VALIDATING → PLANNING → RUNNING → VERIFYING → COMPLETED
                              └→ WAITING_FOR_APPROVAL → RUNNING (after decision)
                    any active state → FAILED | CANCELLED
```

Strict transitions are enforced in `app/agent_runtime/lifecycle.py`. `run_events` records every transition and
tool observation. `recover_stale_runs()` marks interrupted active runs `FAILED` on startup and deliberately does
**not** replay possibly executed steps.

## Retention

`RETENTION_DAYS=90` is defined in configuration but **no automated purge job is implemented**. Retention must be
handled by the deployment until a scheduled cleanup is added. Deleting a tenant's data requires child-first
deletion (receipts/results → events → tool calls → steps/artifacts → evaluation runs → runs), as demonstrated by
the evaluator reset endpoint.
