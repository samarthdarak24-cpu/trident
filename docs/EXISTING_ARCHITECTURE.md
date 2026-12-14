# Existing Architecture (as found, before this work stream)

This is the architecture that was present at the start. See `docs/AGENT_ARCHITECTURE.md` for the target.

## System shape

```
React console (Vite :8000) ── fetch /api/v1 (HttpOnly session cookie) ──► FastAPI (:9000)
                                                                           │
                        RBAC ─ organization scoping ─ rate limit ─ origin check
                                                                           │
                                                                  AIGuard gateway
                                                                           │
                    deterministic governance engine (fail closed)
                       ├─ ALLOW            ──► synthetic tool executes once
                       ├─ DENY             ──► tool never runs
                       └─ REQUIRE_APPROVAL ──► hash-bound, expiring, single-use approval
                                                    │
                                              human decision ─► re-evaluate ─► execute once
                                                                           │
                                                     SHA-256 hash-chain audit log
                                                                           │
                                                  SQLAlchemy 2.x ─ SQLite / PostgreSQL
```

## Layers

| Layer | Modules | Responsibility |
|---|---|---|
| Entry | `app/main.py` | FastAPI app, lifespan seed, CORS, correlation IDs, origin/body-size checks, rate limit, error handlers, health |
| Config | `app/core/config.py` | Env-driven settings dataclass |
| Security | `app/core/security.py` | Argon2id, opaque server sessions (hashed), cookie, RBAC, capabilities |
| Data | `app/database.py`, `app/models.py`, `migrations/` | Engine/session, 19 ORM models, Alembic revisions |
| Governance | `app/governance.py` | Policy evaluator, synthetic tools, 13 security scenarios, optional AGT adapter |
| Domain services | `app/services.py` | `run_gateway`, approval decide, scenario runner, dashboard/report aggregates, seeding |
| Audit | `app/audit.py` | Canonical JSON, hash-chain append/verify, signed anchors |
| Agents | `app/ai_agents/` | LangGraph ReAct adapter, scripted agent, OpenAI/MCP adapters |
| API | `app/api/` | 16 route modules under `/api/v1` |
| Serialization | `app/serializers.py` | Stable JSON contracts for the React pages |
| Frontend | `client/src/` | Pages, `AuthContext`, `LiveContext`, `api.js`, Tailwind design system |

## Request flow: gateway execution (`POST /api/v1/gateway/execute`)

1. Session cookie → active user (admin role required).
2. Resolve agent by name/id; require `status == active`.
3. Resolve tool in registry; validate required args, types, JSON Schema, 8 KB cap.
4. Check agent→tool grant.
5. Evaluate policies in a documented precedence: custom DENY → core prohibitions → custom approval →
   finance approval → custom ALLOW → assigned read ALLOW → otherwise DENY (fail closed).
6. Persist `ActionRequest` with decision, reason code, policy id **and version**.
7. ALLOW → tool function runs once + `ExecutionRecord`; DENY → no execution;
   REQUIRE_APPROVAL → `Approval` with canonical-arg SHA-256 hash + expiry, no execution.
8. Append `gateway.decision` and (when executed) `tool.executed` audit events.
9. Response reports actual outcomes; the client cannot submit a decision.

## Agent flow: LangGraph adapter (`POST /api/v1/ai-agents/langgraph/run`)

1. Real `langgraph.graph.StateGraph` with `agent` and `tools` nodes, `tools_condition` edge, recursion cap 24.
2. Default model is `DeterministicPlannerModel`: pattern-matches the task into ≤4 tool calls and emits
   one `AIMessage` tool call per turn. Optional `ChatOpenAI` when configured.
3. Each LangChain tool wraps `run_gateway` on a **fresh** DB session (safe under ToolNode worker threads).
4. Tool observations (decision, reason, approval/request ids) return as `ToolMessage`; final answer is a
   factual summary of what the gateway allowed/denied/paused.
5. Trace with exact arguments/results is returned to the Workspace page.

## Approval integrity

Bound to org, request, agent, tool, canonical arg hash, policy version and expiry (default 15 min).
Consumption uses conditional `UPDATE ... WHERE status='pending'` (second attempt affects 0 rows → 409).
Policy is re-evaluated on approval; changed policy invalidates. Argument mismatch → 409. Rejections terminal.
Signed HMAC anchors detect chain truncation/rewrite.

## Live events

`GET /api/v1/events/stream` is a **database tail**, not in-process pub/sub: it polls new `audit_events`
rows for the caller's org, supports `Last-Event-ID`/`?last=` reconnect, `ready` metadata with head sequence,
15 s heartbeats, and a 30-minute keepalive reconnect. Nothing is streamed that is not persisted.

## Data model (19 tables at audit time)

`organizations`, `users`, `sessions`, `agents`, `agent_tool_permissions`, `tool_definitions`, `policies`,
`policy_versions`, `action_requests`, `approvals`, `execution_records`, `audit_events`, `audit_anchors`,
`security_test_runs`, `security_test_results`, `integration_configurations`, `notifications`,
`agent_threads`, `agent_thread_messages`.

Every org-owned table has `organization_id`, but the service layer frequently ignores it and writes `org-1`.
Timestamps are ISO-8601 strings consumed directly by the React client.

## Known limitations of the existing architecture

- Single seeded organization (`org-1`); tenant isolation modelled but not enforced.
- All protected tools return synthetic fixtures; no real external side effects.
- No persisted task state machine, dynamic plan, execution receipt, verification or memory.
- No registration / password reset / evaluator role or workspace.
- Role set (`admin`/`analyst`/`approver`) does not match the required four-role model.
- Frontend is JavaScript, not TypeScript; no AG-UI event envelope yet.
