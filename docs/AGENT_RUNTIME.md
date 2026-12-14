# Agent Runtime

## Components

| Module | Role |
|---|---|
| `orchestrator.py` | Create → validate → plan → execute → verify → report; handles approval pauses, cancellation, recovery |
| `planner.py` | Builds a structured JSON plan from the task and the **actual** tool registry |
| `gemini_adapter.py` | Primary LLM (structured JSON output); labelled sandbox fallback; factual summaries |
| `lifecycle.py` | 9 explicit states and a strict transition table |
| `events.py` | Durable AIGuard custom SSE events (AG-UI-shaped, not AG-UI 1.0 compliant) with monotonic sequence |
| `memory.py` | short / long / task memory, tenant-isolated |
| `reliability.py` | Bounded retry with jitter, timeouts, checkpoints, startup recovery |

## Task lifecycle

```
CREATED → VALIDATING → PLANNING → RUNNING → VERIFYING → COMPLETED
                          │           │          │
                          │           ├─ WAITING_FOR_APPROVAL → RUNNING (after human decision)
                          │           ├─ FAILED / CANCELLED
                          └─ FAILED / CANCELLED
```

States live in `agent_runs.state`. Every transition writes a `run_events` row. The frontend never owns state.
`recover_stale_runs()` marks runs stuck beyond `MAX_RUN_SECONDS` as FAILED on startup and **never re-executes**
a possibly completed step.

## Planning

Plan JSON (example — generated dynamically, not hardcoded):

```json
{
  "task": "Look up GitHub repo info for octocat/Hello-World",
  "steps": [
    {"id":"step_1","action":"github_repo_info","tool":"github_repo_info",
     "arguments":{"repo":"octocat/Hello-World"},"risk":"low",
     "requires_approval":false,"reason":"Matched repository metadata intent"}
  ],
  "notes":"...", "planner":"sandbox|gemini"
}
```

- **Gemini path** (key configured): `generate_content` with `response_mime_type=application/json` and a
  declared response schema; only tool metadata and tenant-approved context are sent.
- **Sandbox path** (no key): deterministic intent matching derives arguments from the user's own clause and
  the live registry. It is labelled `sandbox` / `sandbox-fallback` everywhere, never called “live AI”.
- `validate_plan` is a security boundary: unknown tool names are rejected, arguments validated against JSON
  Schema, and **risk/approval are recomputed from the registry** — the model cannot widen its own permissions.
  A Gemini failure degrades to the labelled sandbox with a `NOTE` event; it never fabricates a result.

## Agent identity and authorization

Each workspace gets an `AIGuardAgent` identity with explicit tool grants and fail-closed core policies; custom
policies are tenant-scoped. Every proposed call goes through `run_gateway`, which re-validates identity, grants,
arguments, policy version, idempotency and approval before a single execution.

## Tool execution and verification

For each ALLOW step the orchestrator records a `ToolCall`, the real `ToolResult`, and an `ExecutionReceipt`
containing: execution id, tool, provider, input summary, status, provider reference, verification status/detail,
duration and error. Tools with a `verify` handler are re-fetched (bounded retry) and compared by provider id —
HTTP 200 alone is never treated as proof. Verification failures are reported honestly.

## Memory

- **short**: current run observations (tool results marked `trusted:false`), TTL via retention.
- **long**: admin-approved reusable context (`remember_long` requires `manage_agents`).
- **task**: prior successes/failures keyed by instruction prefix for planner context.

All reads/writes filter by `organization_id`. External content is data only; it cannot alter tools, policy or state.

## Reliability

- Retry only transient network errors, max 2 attempts, exponential backoff + full jitter.
- Per-tool and per-run timeouts; cancellation checked between steps.
- Checkpoint after each step; durable state survives server restarts.
- Idempotency keys on run creation and gateway calls prevent duplicate execution.
- Approvals are single-use and bound to exact arguments — no destructive operation is auto-repeated.

## Final report

`final_answer` is produced from observed step outcomes (Gemini when configured, otherwise a factual local
summary). Denied steps are described as denied; nothing is claimed successful without a result/receipt.
