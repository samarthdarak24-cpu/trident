# EVENT PROTOCOL

## Accurate claim

AIGuard's run event stream is **not fully AG-UI 1.0 compliant**. It is a custom, persisted SSE protocol whose
envelope is *AG-UI-shaped* (camelCase `runId`, event `type`, timestamp, structured `data`) so a future adapter can
map it. Documentation and code must call it **AIGuard custom SSE**, not “AG-UI protocol compliant”.

Official AG-UI (see `https://docs.ag-ui.com/spec/1.0/basic` and `https://docs.ag-ui.com/sdk/js/core/events`)
requires a base event with `type` and optional `timestamp` (milliseconds), uses `threadId`/`runId`/`messageId`/
`toolCallId`, and defines events such as `RUN_STARTED`, `RUN_FINISHED`, `RUN_ERROR`, `STEP_STARTED`,
`STEP_FINISHED`, `TEXT_MESSAGE_*`, `TOOL_CALL_START/ARGS/END/RESULT`, `STATE_SNAPSHOT`, `CUSTOM`, etc.

## Current AIGuard envelope

```json
{
  "eventId": "event-abc123",
  "runId": "run-...",
  "sequence": 7,
  "type": "TOOL_RESULT",
  "timestamp": "2026-12-14T17:00:00.000Z",
  "data": { "step": "step_1", "tool": "github_repo_info", "status": "success" }
}
```

SSE framing:

```
id: 7
event: run
data: {"eventId":"event-abc123","runId":"run-...","sequence":7,"type":"TOOL_RESULT",...}

```

Metadata frames use `event: ready`, `event: reconnect`, `event: stream_error`, plus comment heartbeats.
The `ready` frame includes `mode: "db-tail"` and replay position.

## Real event types

| Type | Emitted by | Meaning |
|---|---|---|
| `RUN_CREATED` | orchestrator `create_run` | Persisted task created |
| `VALIDATION_OK` | lifecycle | Input length validation passed |
| `PLAN_CREATED` | planner | Real plan persisted (planner mode included) |
| `TOOL_SELECTED` / `STEP_STARTED` | orchestrator | Step beginning |
| `TOOL_CALL` | orchestrator | Gateway request created with decision/reason |
| `TOOL_RESULT` | orchestrator | Authorized result, denial or rejection |
| `APPROVAL_REQUIRED` / `APPROVAL_DECIDED` | orchestrator | Human pause and bound decision |
| `VERIFICATION_STARTED` / `VERIFICATION_RESULT` | orchestrator | Verification phase and outcome |
| `RUN_COMPLETED` / `RUN_FAILED` / `RUN_CANCELLED` | lifecycle | Terminal state |
| `NOTE` | planner | Honest note such as Gemini fallback |

All rows come from persisted operations in `run_events`; no frontend animation or synthetic event is generated.

## Reconnection and ordering

* `GET /api/v1/events/runs/{run_id}` tails `run_events` by `sequence`.
* Reconnect with `Last-Event-ID` or `?last=<sequence>`.
* Sequence numbers are monotonic per run and unique (`run_id`, `sequence`).
* The SSE `id:` is the sequence number; the JSON `eventId` is a separate opaque id.
* `ready` reports `head` and `replayed_from`; only rows after `replayed_from` are streamed.
* Heartbeat comment every 15 seconds; the server asks the client to reconnect after 30 minutes.
* The stream is tenant-scoped and returns `404` for another tenant's run.

## Differences from official AG-UI

| Official AG-UI | AIGuard current |
|---|---|
| `type: RUN_STARTED` / `RUN_FINISHED` / `RUN_ERROR` | `RUN_CREATED` / `RUN_COMPLETED` / `RUN_FAILED` |
| `threadId` required on run events | not present |
| `timestamp` numeric milliseconds | ISO-8601 string |
| `TOOL_CALL_START/ARGS/END/RESULT` | `TOOL_SELECTED`, `TOOL_CALL`, `TOOL_RESULT` |
| `STEP_STARTED` / `STEP_FINISHED` | `STEP_STARTED` only |
| `CUSTOM` passthrough event | `data` payload on custom types |
| `eventId`/`sequence` not standard base fields | custom fields |

A future compatibility adapter would map these types and add `threadId` (run id is a suitable thread id) without
changing the persisted rows. That adapter is **not implemented**; clients must use the custom schema above.
