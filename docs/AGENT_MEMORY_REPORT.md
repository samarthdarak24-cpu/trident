# Agent Workspace Memory Report (BUG 4)

## Observed bug
Live QA: after a customer lookup, the follow-up "What was the customer's ID?"
proposed tool `none` (`req-d17eb484`) instead of answering from the earlier
result. `send_message` passed only `{role, content}` as history, so persisted
tool results were invisible to the planner and to the final answer.

## Implementation
- `backend/app/agent_runtime/conversation.py` (new):
  - `collect_tool_results(messages)` — extracts every stored tool result with tool name, arguments, decision, `request_id`, `execution_id`, `approval_id`;
  - `memory_context(messages)` — compact tool-result memory for a live planner;
  - `is_follow_up` / `follow_up_answer` — answers follow-up questions **only** from persisted results (customer ID/name/email/credit limit/region/tier, ticket, sandbox transfer/receipt, generic last-result summary). Returns `None` when nothing grounded exists.
- `backend/app/api/workspace.py`:
  - history now includes `steps` (`{"role","content","steps"}`);
  - `_run_agent` answers a grounded follow-up **before** planning — no tool call is proposed, no model hallucination; returns `answered_from_memory: true` and an explicit enforcement note;
  - live provider calls now receive `context={"history", "conversation", "tool_results"}`;
  - `_execute_gateway_plan` skips `none`/`null`/`n/a` and records unregistered tools as `ERROR` without calling the gateway; steps now persist `execution_id`.
- `backend/app/services.py`: `ExecutionRecord` is created with an explicit id and returned in `execution.id` for both direct execution and approval-driven execution, so tool calls, execution IDs and results are all linked in persisted messages.
- Isolation: histories are queried by `thread_id`; `_owned_thread` still enforces organization + user ownership (non-admin gets 404). A new thread starts with empty memory.

## Five-turn conversation test
`test_workspace_five_turn_conversation_memory` in
`backend/tests/test_repair_regressions.py` (all 5 requests returned 201):

| Turn | Message | Expected outcome |
|------|---------|------------------|
| 1 | "Search for customer Aarav" | governed `search_customer` → `CUST-QA-1001` |
| 2 | "Get customer details for CUST-QA-1001" | governed `get_customer_details` → Aarav Mehta + credit limit/email |
| 3 | "What was the customer's ID?" | answer contains `CUST-QA-1001`, no tool call |
| 4 | "What is their credit limit?" | answer contains "credit limit" and INR 250,000 |
| 5 | "What is the customer's email?" | answer contains `aarav.mehta@example.test` |

Evidence asserted: 10 persisted messages (5 user + 5 assistant), first tool step
contains `result.matches[0].customer_id == "CUST-QA-1001"` and a non-empty
`execution_id`; a fresh thread's identical follow-up does **not** contain
`CUST-QA-1001`; an `approver` account receives 404 for the admin's thread.

## Not changed
`AgentThread` / `AgentThreadMessage` schema was not altered (no destructive
migration). The existing `steps` JSON column already stores tool calls, request
IDs, approval IDs and results; we only added `execution_id` to those step dicts.
