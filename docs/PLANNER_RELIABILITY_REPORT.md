# Planner Reliability Report (BUG 1)

## Observed failure
The live QA audit recorded a transaction prompt that failed after ~107.8 s with an
invalid-JSON planner error. The plan never reached the gateway, and the run was
labelled `sandbox-fallback`. Root cause: `parse_plan_response` performed a bare
`json.loads` on raw model text, and `OpenRouterProvider.generate_plan` made a
single completion call with no repair loop.

## What changed
| File | Change |
|------|--------|
| `backend/app/agent_runtime/plan_parser.py` (new) | String/escape-aware balanced JSON-object extraction; Pydantic `PlanPayload` / `PlannedStep` validation; safe field aliases; malformed-argument rejection; `MAX_REPAIR_ATTEMPTS = 2`; size bound 200,000 chars. |
| `backend/app/ai_agents/gemini_adapter.py` | `parse_plan_response` delegates to the strict parser and converts `PlanParseError` to `GeminiError`; `GeminiAdapter.generate_plan` performs at most 2 corrective repair generations and raises a clear error after exhaustion. |
| `backend/app/provider_manager.py` | `PlanResult` now carries `latency_ms`, `attempts`, `repair_attempts`, `error`. OpenRouter and Ollama planners both use the bounded repair loop (1 initial + max 2 repairs), accumulate real token usage across attempts, and raise `ProviderError` with the exact failure if all attempts fail. OpenRouter still uses `response_format={"type":"json_object"}` when the free model does not support tools. |
| `backend/app/agent_runtime/planner.py` | `build_plan` records latency/attempt metrics in `planner_metrics`, a `PLAN_CREATED` event and a human-readable NOTE; provider failures are copied into the local plan's notes so the run reports a clear error. `validate_plan` never accepts non-dict arguments, never executes on malformed args, and forwards metrics. |

## Safety invariants preserved / added
- No silent tool substitution: `validate_plan` rejects unavailable tools and records the rejection in notes. The existing documented anti-fabrication correction (invented `owner/repo` → governed `github_research_readme`) is still explicit in notes.
- Malformed arguments are rejected before any `run_gateway` call.
- Risk, approval and tool identity remain server-derived from the registry, never from the model.
- A planner failure produces an explicit error/fallback label (`sandbox-fallback`) with the real exception text; nothing is claimed as live.

## Latency profiling
`PlanResult.latency_ms` measures the whole provider planning call including repair
attempts. `build_plan` emits `PLAN_CREATED` with `metrics` and a NOTE such as
`latency 842 ms, attempts 2 (repairs 1)`. This makes the 107.8 s class of failure
diagnosable from run events instead of only from server logs. Total provider call
attempts are bounded to 3 (1 + 2 repairs) per plan.

## Verification
`backend/tests/test_repair_regressions.py`:
- `test_parser_extracts_fenced_json_and_normalises_aliases` (fenced JSON, prose, `task`/`plan`, `tool_name`/`args` as JSON string)
- 4 parameterized `test_parser_rejects_malformed_output` cases
- `test_openrouter_bounded_repair_succeeds_and_profiles_latency` — 3 attempts, 2 repairs, usage merged (30 prompt tokens), plan recovered
- `test_openrouter_fails_clearly_after_max_repairs` — exactly 3 calls, clear `ProviderError`
- `test_validate_plan_never_executes_malformed_arguments`
- Existing `test_plan_parser_accepts_valid_json`, `test_plan_parser_rejects_malformed_output`, `test_ollama_generate_plan_retries_invalid_json_once`, `test_gemini_plain_json_fallback_is_still_a_live_plan` all still pass.

Full suite: **182 passed, 1 skipped**.
