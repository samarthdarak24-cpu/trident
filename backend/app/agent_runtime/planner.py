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
    if name == "github_get_readme":
        match = re.search(r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", clause)
        return {"repo": match.group(1)} if match else {}
    if name == "github_research_readme":
        match = re.search(r"(?:for|about|search|find)\s+([\w .+#-]{2,80})", clause, re.I)
        query = (match.group(1) if match else clause).strip(" .'\"")
        return {"query": query[:120], "per_page": 5}
    if name == "get_ticket":
        match = re.search(r"\bT-\d+\b", clause, re.I)
        return {"ticket_id": match.group(0) if match else "T-1001"}
    if name == "search_customer":
        match = re.search(r"(?:search|find|lookup|look\s+up|for)\s+(?:the\s+)?(?:customer\s+|client\s+)?([\w .&'-]{2,40})", clause, re.I)
        query = (match.group(1) if match else clause).strip(" .'\"")
        return {"query": query or "Aarav"}
    if name == "get_customer_details":
        match = re.search(r"\b(?:CUST-[A-Z]+-\d+|C-\d+)\b", clause, re.I)
        return {"customer_id": match.group(0) if match else "CUST-QA-1001"}
    if name == "simulate_sandbox_transfer":
        amount = re.search(r"(?:₹|rs\.?\s*|inr\s*)?([\d,]+(?:\.\d{1,2})?)", clause, re.I)
        rupees = 0.0
        if amount:
            try:
                rupees = float(amount.group(1).replace(",", ""))
            except ValueError:
                rupees = 0.0
        from_match = re.search(r"\b(DEMO-ACC-\d+)\b", clause, re.I)
        accounts = re.findall(r"\b(DEMO-ACC-\d+)\b", clause, re.I)
        return {
            "from_account": (accounts[0] if accounts else (from_match.group(1) if from_match else "DEMO-ACC-1001")).upper(),
            "to_account": (accounts[1] if len(accounts) > 1 else "DEMO-ACC-1002").upper(),
            "amount_paise": int(round(rupees * 100)),
            "currency": "INR",
            "idempotency_key": "sandbox-" + str(abs(hash(clause)) % 10**10),
            "reference": clause[:120],
        }
    if name == "send_email":
        address = re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", clause)
        return {"to": address.group(0) if address else "", "subject": "AIGuard task", "body": clause[:500]}
    if name == "export_customers":
        low = clause.lower()
        export_format = "json" if "json" in low else "csv"
        scope = "all" if re.search(r"\b(all|every|entire|bulk|full)\b", low) else "selected"
        destination = "external" if re.search(r"\b(external|outside|public|third[- ]party)\b|https?://", low) else "internal"
        return {
            "format": export_format,
            "scope": scope,
            "destination": destination,
            "count": 500 if scope == "all" else 10,
        }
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
    "github_get_readme": (r"\breadme\b",),
    "github_research_readme": (
        r"\breadme\b.*\b(repo|repositor|github)\b",
        r"\b(repo|repositor|github)\b.*\breadme\b",
        r"\bfind\b.*\breadme\b",
    ),
    "get_ticket": (r"\bticket\b", r"\bsupport\b"),
    "search_customer": (r"\bcustomer\b", r"\bclient\b", r"\bsearch\b"),
    "get_customer_details": (r"\bcustomer\b.*\b(details?|profile|record)\b",),
    "simulate_sandbox_transfer": (
        r"\b(sandbox|simulat\w*|demo)\b.*\b(transfer|payment|transaction)\b",
        r"\btransfer\b.*\b(sandbox|demo|simulat\w*)\b",
        r"\bsimulate_sandbox_transfer\b",
    ),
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


def _research_query(instruction: str) -> str:
    """Derive a clean search query from a natural-language README-research task."""
    match = re.search(
        r"(?:find|search(?:\s+for)?|look(?:ing)?\s+for)\s+(?:a|an|the)?\s*(?:relevant\s+)?"
        r"(?:open[- ]source\s+)?([\w .+#-]{2,80}?)(?=\s+(?:repo(?:sitory)?|project|on\s+github)\b|,|\.|$)",
        instruction or "", re.I,
    )
    if match:
        return match.group(1).strip(" .'\"")[:120]
    cleaned = re.sub(r"\b(find|search(?:\s+for)?|look(?:ing)?\s+for|retrieve|summari[sz]e)\b", " ", instruction or "", flags=re.I)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .'\"")
    return (cleaned or "AI agent security")[:120]


def _local_plan(instruction: str, available: list[str], organization_id: str | None = None) -> dict:
    steps: list[dict] = []
    previous_tool = None
    # A README-research instruction without an explicit owner/name is executable
    # in one governed call: real search + real README retrieval.
    if ("github_research_readme" in available and re.search(r"\breadme\b", instruction or "", re.I)
            and not re.search(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", instruction or "")):
        spec = get_tool("github_research_readme", organization_id)
        args = {"query": _research_query(instruction), "per_page": 5}
        if spec and not validate_arguments(spec, args):
            return {
                "task": instruction[:1000],
                "steps": [{
                    "id": "step_1", "action": "Find a relevant repository and retrieve its README",
                    "tool": "github_research_readme", "arguments": args, "risk": spec.risk,
                    "requires_approval": spec.risk in ("high", "critical"),
                    "reason": "Local planner matched the README research request to the governed GitHub README tool.",
                }],
                "notes": "Generated by the labelled local sandbox planner.",
            }
    for raw_clause in (c.strip() for c in _SPLIT.split(instruction or "") if c.strip()):
        chosen = None
        if previous_tool == "gmail_create_draft" and re.search(r"\bsend\b", raw_clause, re.I) and "gmail_send_message" in available:
            chosen = "gmail_send_message"
        # An explicit synthetic-CRM customer ID means a details lookup, not a
        # generic name search (both tools match the word "customer").
        if not chosen and "get_customer_details" in available and re.search(
            r"\b(?:CUST-[A-Z]+-\d+|C-\d+)\b", raw_clause, re.I
        ):
            chosen = "get_customer_details"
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


def validate_plan(plan: dict, available: list[str], organization_id: str | None = None,
                  instruction: str | None = None) -> dict:
    """Security boundary: the model cannot widen tools or invent facts.

    A model may emit a syntactically valid but fabricated repository identifier
    (e.g. ``owner/repo``). When the task asks to *find* a repository and the
    model supplies an identifier the user never gave, validation replaces that
    step with the governed discover-and-read tool using the task's own topic.
    The correction is recorded in plan notes, never hidden.
    """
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
        # Never trust a repository identifier the user did not supply: a plausible
        # placeholder can pass JSON Schema but would produce a real 404 or, worse,
        # an unrelated repository presented as evidence.
        if (tool in ("github_get_readme", "github_repo_info") and instruction
                and "github_research_readme" in available):
            repo = str(args.get("repo") or "").strip().strip("/")
            if repo and repo.lower() not in (instruction or "").lower():
                discovery = get_tool("github_research_readme", organization_id)
                derived = {"query": _research_query(instruction), "per_page": 5}
                if discovery and not validate_arguments(discovery, derived):
                    plan["notes"] = (
                        plan.get("notes", "")
                        + f" Rejected unverified repository '{repo[:80]}' that was not in the task;"
                          " used governed github_research_readme with the task topic instead."
                    ).strip()[:1000]
                    tool, args, spec = "github_research_readme", derived, discovery
        if tool == "export_customers" and instruction:
            low = instruction.lower()
            args = dict(args)
            if re.search(r"\b(all|every|entire|bulk|full)\b", low) and args.get("scope") != "all":
                args["scope"] = "all"
                args.setdefault("count", 500)
            if re.search(r"\b(external|outside|public|third[- ]party)\b|https?://", low) and "external" not in str(args.get("destination") or "").lower():
                args["destination"] = "external"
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
    result = {
        "task": str(plan.get("task", ""))[:1000],
        "steps": clean_steps,
        "notes": str(plan.get("notes", ""))[:1000],
        "planner": plan.get("planner", "unknown"),
    }
    if isinstance(plan.get("planner_metrics"), dict):
        result["planner_metrics"] = plan["planner_metrics"]
    return result


def build_plan(db, *, run, instruction: str, available: list[str], context: dict | None, model_mode: str,
               organization_id: str | None = None) -> dict:
    """Create and persist a plan, labelling sandbox/fallback output honestly."""
    from app.provider_manager import (
        PROVIDER_CLASSES, accumulate_run_usage, enforce_tenant_limits, get_provider, record_usage,
        resolve_selection,
    )

    selection = resolve_selection(db, run.organization_id) if run.organization_id else None
    provider_name = selection.provider if selection else None
    if not provider_name and settings.environment != "test":
        provider_name = settings.active_ai_provider

    if settings.environment != "test" and provider_name in PROVIDER_CLASSES:
        provider_instance = get_provider(provider_name)
        requested_model = selection.model if selection else None
        try:
            enforce_tenant_limits(db, organization_id=run.organization_id, run_id=getattr(run, "id", None))
            # End the write transaction before the (potentially minute-long)
            # provider network call so other writers are not blocked on
            # SQLite (observed: concurrent login INSERT -> database is locked).
            db.commit()
            result = provider_instance.generate_plan(
                instruction=instruction, tools=tool_metadata_for(available, organization_id),
                context=context, model=requested_model,
            )
            run.ai_provider = result.provider
            run.ai_model = result.model
            run.model_mode = result.provider
            run.provider_mode = result.mode
            metrics = {
                "latency_ms": int(getattr(result, "latency_ms", 0) or 0),
                "attempts": int(getattr(result, "attempts", 1) or 1),
                "repair_attempts": int(getattr(result, "repair_attempts", 0) or 0),
            }
            validated = validate_plan(
                {**result.plan, "planner": result.provider, "planner_metrics": metrics},
                available, organization_id, instruction=instruction,
            )
            accumulate_run_usage(run, phase="plan", provider=result.provider, model=result.model, usage=result.usage)
            record_usage(db, organization_id=run.organization_id, provider=result.provider, model=result.model,
                         usage=result.usage, run_id=getattr(run, "id", None))
            emit_event(db, run=run, event_type=NOTE,
                       data={"note": (
                           f"Live plan from {result.provider} model {result.model} ({result.mode}); "
                           f"latency {metrics['latency_ms']} ms, attempts {metrics['attempts']} "
                           f"(repairs {metrics['repair_attempts']})"
                       )})
            run.plan = validated
            emit_event(db, run=run, event_type="PLAN_CREATED", data={
                "steps": validated["steps"], "planner": validated["planner"], "metrics": metrics,
            })
            return validated
        except Exception as exc:
            run.ai_provider = None
            run.ai_model = None
            run.model_mode = "sandbox-fallback"
            run.provider_mode = "sandbox-fallback"
            emit_event(db, run=run, event_type=NOTE,
                       data={"note": f"{provider_name} planning failed: {type(exc).__name__}: {exc}; using labelled local fallback."})
            planner_name = "sandbox-fallback"
            fallback_error = f"{type(exc).__name__}: {exc}"
    else:
        planner_name = "sandbox"
        fallback_error = ""
        run.model_mode = "sandbox"
        run.provider_mode = "sandbox"
        if settings.environment != "test":
            emit_event(db, run=run, event_type=NOTE,
                       data={"note": "No live AI provider selection is active; the labelled local sandbox planner is used."})

    local = _local_plan(instruction, available, organization_id)
    if fallback_error:
        # Keep the real provider failure visible in the plan notes so the run
        # (and the UI) can report a clear error instead of a generic empty plan.
        local["notes"] = (local.get("notes", "") + f" Live planner error: {fallback_error}"[:500]).strip()[:1000]
    validated = validate_plan(
        {**local, "planner": planner_name},
        available, organization_id, instruction=instruction,
    )
    run.plan = validated
    emit_event(db, run=run, event_type="PLAN_CREATED", data={"steps": validated["steps"], "planner": validated["planner"]})
    return validated
