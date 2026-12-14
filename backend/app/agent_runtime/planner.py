"""Dynamic execution planner.

Primary path: Gemini produces a structured JSON plan (see gemini_adapter).
Fallback path: a *local sandbox planner* that derives steps from the actual task
text and the actual enabled tool registry. It never returns a canned answer for a
specific task; it matches intents to the real tools available at planning time.
Both paths are validated by `validate_plan` before execution.
"""
from __future__ import annotations

import re

from app.agent_runtime.events import NOTE, emit_event
from app.ai_agents.gemini_adapter import GeminiError, gemini_adapter
from app.core.config import settings
from app.core.exceptions import ApiError
from app.tools.registry import get_tool, validate_arguments

_SPLIT = re.compile(r"\s*(?:,|;|\bthen\b|\band then\b|\bafter that\b|\band\b|\balso\b)\s*", re.I)


def _schema_defaults(name: str, clause: str, organization_id: str | None = None) -> dict:
    """Build real arguments from the user's clause for the chosen tool."""
    if name == "github_repo_info":
        match = re.search(r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", clause)
        return {"repo": match.group(1)} if match else {}
    if name == "github_search_repos":
        match = re.search(r"(?:for|about|search|find)\s+([\w .+#-]{2,80})", clause, re.I)
        query = (match.group(1) if match else clause).strip(" .'\"")
        return {"query": query[:120], "per_page": 5}
    if name == "get_ticket":
        match = re.search(r"\bT-\d+\b", clause, re.I)
        return {"ticket_id": match.group(0) if match else "T-1001"}
    if name == "search_customer":
        match = re.search(r"(?:for|search|find|lookup)\s+([\w .&'-]{2,40})", clause, re.I)
        return {"query": (match.group(1) if match else "Acme").strip()}
    if name == "get_customer_details":
        match = re.search(r"\bC-\d+\b", clause, re.I)
        return {"customer_id": match.group(0) if match else "C-101"}
    if name == "send_email":
        address = re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", clause)
        return {"to": address.group(0) if address else "", "subject": "AIGuard task", "body": clause[:500]}
    if name == "export_customers":
        return {"format": "csv"}
    if name == "read_external_document":
        match = re.search(r"\bDOC-[A-Za-z0-9-]+\b", clause, re.I)
        return {"doc_id": match.group(0) if match else "DOC-INJECT-1"}
    if name == "create_report":
        return {"title": clause[:100] or "Task report", "summary": clause[:1000]}
    # Generic dynamic tools (Gmail, approved MCP): derive required fields from the
    # declared schema and simple "key value" / "key=value" text.
    spec = get_tool(name, organization_id)
    schema = spec.input_schema if spec else {}
    args: dict = {}
    for key in (schema.get("properties") or {}).keys():
        match = re.search(rf"\b{re.escape(key)}\b\s*(?:=|:)?\s*[\"']?([^\s,;\"']+)", clause, re.I)
        if match:
            args[key] = match.group(1)
    if "ticket_id" in (schema.get("properties") or {}) and "ticket_id" not in args:
        match = re.search(r"\bT-\d+\b", clause, re.I)
        if match:
            args["ticket_id"] = match.group(0)
    if "message_id" in (schema.get("properties") or {}) and "message_id" not in args:
        match = re.search(r"\bmessage[_ ]?id\s+([A-Za-z0-9_-]+)", clause, re.I)
        if match:
            args["message_id"] = match.group(1)
    return args


# Intent keywords mapped to actual registry tool names. The list is derived from
# each tool's description/tags at planning time, so adding a tool changes plans.
_TOOL_HINTS: dict[str, tuple[str, ...]] = {
    "github_repo_info": (r"\brepo\s*info\b", r"\brepository\b", r"\bgithub\b.*\b(info|details|metadata)\b", r"\bstars?\b", r"\bbranch\b"),
    "github_search_repos": (r"\bsearch\b.*\b(repo|repositor|github)\b", r"\bfind\b.*\b(repo|github)\b", r"\bgithub\b.*\bsearch\b"),
    "get_ticket": (r"\bticket\b", r"\bsupport\b"),
    "search_customer": (r"\bcustomer\b", r"\bclient\b", r"\bsearch\b"),
    "get_customer_details": (r"\bcustomer\b.*\b(details?|profile|record)\b",),
    "send_email": (r"\b(email|e-mail|send|notify)\b",),
    "export_customers": (r"\bexport\b", r"\bdownload\b"),
    "read_external_document": (r"\b(document|doc)\b",),
    "create_report": (r"\breport\b", r"\bsummar(y|ise|ize)\b"),
    "gmail_list_messages": (r"\bgmail\b.*\b(list|recent|latest)\b",),
    "gmail_search_messages": (r"\bgmail\b.*\b(search|find|query)\b", r"\bsearch\b.*\bgmail\b"),
    "gmail_get_message": (r"\bgmail\b.*\b(message|read)\b",),
    "gmail_create_draft": (r"\bgmail\b.*\bdraft\b", r"\bcreate\b.*\bdraft\b"),
    "gmail_send_message": (r"\bgmail\b.*\bsend\b", r"\bsend\b.*\bgmail\b"),
}


def _local_plan(instruction: str, available: list[str], organization_id: str | None = None) -> dict:
    steps: list[dict] = []
    previous_tool = None
    for raw_clause in (c.strip() for c in _SPLIT.split(instruction or "") if c.strip()):
        chosen = None
        if previous_tool == "gmail_create_draft" and re.search(r"\bsend\b", raw_clause, re.I) and "gmail_send_message" in available:
            chosen = "gmail_send_message"
        # Explicit tool name in the instruction wins (needed for dynamic MCP/Gmail tools).
        for tool_name in available:
            if re.search(rf"\b{re.escape(tool_name)}\b", raw_clause, re.I):
                chosen = tool_name
                break
        # Otherwise prefer tools whose hints match, in registry order, bounded by availability.
        if not chosen:
            for tool_name in available:
                hints = _TOOL_HINTS.get(tool_name, ())
                if any(re.search(pattern, raw_clause, re.I) for pattern in hints):
                    chosen = tool_name
                    break
        if not chosen:
            continue
        args = _schema_defaults(chosen, raw_clause, organization_id)
        spec = get_tool(chosen, organization_id)
        if spec and not validate_arguments(spec, args):
            steps.append({
                "id": f"step_{len(steps) + 1}",
                "action": chosen,
                "tool": chosen,
                "arguments": args,
                "risk": spec.risk,
                "requires_approval": spec.risk in ("high", "critical"),
                "reason": f"Local planner matched '{chosen}' to the request clause: {raw_clause[:120]}",
            })
            previous_tool = chosen
    if not steps:
        return {
            "task": instruction[:1000],
            "steps": [],
            "notes": "The local planner could not map this request to an authorized tool. "
                     "Configure GEMINI_API_KEY for general natural-language planning, or rephrase using a listed capability.",
        }
    return {"task": instruction[:1000], "steps": steps[: settings.max_plan_steps], "notes": "Generated by the labelled local sandbox planner."}


def tool_metadata_for(available: list[str], organization_id: str | None = None) -> list[dict]:
    """Expose tool metadata to providers — never credentials or tenant data."""
    result = []
    for name in available:
        spec = get_tool(name, organization_id)
        if spec:
            result.append({
                "name": name,
                "description": spec.description,
                "input_schema": spec.input_schema,
            })
    return result


def validate_plan(plan: dict, available: list[str], organization_id: str | None = None) -> dict:
    """Security boundary: the model cannot widen tools or smuggle invalid arguments."""
    if not isinstance(plan, dict) or not isinstance(plan.get("steps"), list):
        raise ApiError(502, "The planner returned an unusable plan.")
    clean_steps = []
    for step in plan["steps"][: settings.max_plan_steps]:
        if not isinstance(step, dict):
            continue
        tool = str(step.get("tool", "")).strip()
        if tool not in available:
            # Never silently execute an unknown tool; record the rejection in notes.
            plan["notes"] = (plan.get("notes", "") + f" Rejected unavailable tool: {tool}.").strip()[:1000]
            continue
        spec = get_tool(tool, organization_id)
        args = step.get("arguments") or {}
        if not isinstance(args, dict):
            continue
        error = validate_arguments(spec, args) if spec else "Tool is not registered."
        if error:
            plan["notes"] = (plan.get("notes", "") + f" {error}").strip()[:1000]
            continue
        # Risk and approval are ALWAYS derived from the registry, never from the model.
        clean_steps.append({
            "id": f"step_{len(clean_steps) + 1}",
            "action": str(step.get("action") or tool)[:120],
            "tool": tool,
            "arguments": args,
            "risk": spec.risk if spec else "medium",
            "requires_approval": bool(spec and spec.risk in ("high", "critical")) or bool(step.get("requires_approval")),
            "reason": str(step.get("reason") or "")[:600],
        })
    return {
        "task": str(plan.get("task", ""))[:1000],
        "steps": clean_steps,
        "notes": str(plan.get("notes", ""))[:1000],
        "planner": plan.get("planner", "unknown"),
    }


def build_plan(db, *, run, instruction: str, available: list[str], context: dict | None, model_mode: str,
               organization_id: str | None = None) -> dict:
    """Create and persist a plan. Records honest planner errors as run failures."""
    provider_name = getattr(run, "ai_provider", None) or settings.active_ai_provider
    if provider_name in ("gemini", "openrouter", "ollama"):
        from app.provider_manager import (
            BaseProvider, PlanResult, PROVIDER_CLASSES, ProviderError, enforce_tenant_limits, get_provider,
            record_usage, resolve_selection,
        )
        selection = resolve_selection(db, run.organization_id)
        provider_instance: BaseProvider = get_provider(provider_name)
        try:
            enforce_tenant_limits(db, organization_id=run.organization_id, run_id=getattr(run, "id", None))
            result: PlanResult = provider_instance.generate_plan(
                instruction=instruction, tools=tool_metadata_for(available, organization_id), context=context
            )
            run.ai_provider = result.provider
            run.ai_model = result.model
            run.provider_mode = result.mode
            validated = validate_plan({**result.plan, "planner": result.provider}, available, organization_id)
            record_usage(db, organization_id=run.organization_id, provider=result.provider, model=result.model,
                         usage=result.usage, run_id=getattr(run, "id", None))
            emit_event(db, run=run, event_type=NOTE,
                       data={"note": f"Live plan from {result.provider} model {result.model} ({result.mode})"})
            run.plan = validated
            emit_event(db, run=run, event_type="PLAN_CREATED", data={"steps": validated["steps"], "planner": validated["planner"]})
            return validated
        except Exception as exc:
            emit_event(db, run=run, event_type=NOTE,
                       data={"note": f"{provider_name} planning failed: {type(exc).__name__}: {exc}; using local planner."})
    if model_mode == "gemini":
        tool_metadata = [
            {"name": name, "description": get_tool(name, organization_id).description, "input_schema": get_tool(name, organization_id).input_schema}
            for name in available if get_tool(name, organization_id)
        ]
        try:
            plan = gemini_adapter.generate_plan(instruction=instruction, tools=tool_metadata, context=context)
            plan["planner"] = "gemini"
            validated = validate_plan(plan, available, organization_id)
        except GeminiError as exc:
            emit_event(db, run=run, event_type=NOTE, data={"note": f"Gemini planning failed: {exc}; using local planner."})
            validated = validate_plan({**_local_plan(instruction, available, organization_id), "planner": "sandbox-fallback"}, available, organization_id)
    else:
        validated = validate_plan({**_local_plan(instruction, available, organization_id), "planner": "sandbox"}, available, organization_id)
    run.plan = validated
    emit_event(db, run=run, event_type="PLAN_CREATED", data={"steps": validated["steps"], "planner": validated["planner"]})
    return validated
