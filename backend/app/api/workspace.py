"""AI Agent Workspace: persisted conversations whose tool calls all cross the gateway.

The workspace is intentionally a thin layer over the LangGraph adapter. It never
executes a tool itself and it stores only what the adapter returns. If no live
model is configured, the response is labelled ``deterministic-demo``.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session as DbSession

from app.ai_agents.langgraph_adapter import langgraph_adapter
from app.core.config import settings
from app.core.exceptions import ApiError
from app.core.security import get_current_user, require_roles
from app.core.utils import now
from app.database import get_db
from app.models import Agent, AgentThread, AgentThreadMessage, Approval, SimulatedEmail, ToolDefinition, User, uid
from app.platform_security import org_id
from app.provider_manager import (
    FreeOnlyViolation, ProviderError, enforce_tenant_limits,
    generate_final_response, get_provider, resolve_selection,
)
from app.services import run_gateway
from app.tools.registry import public_registry

router = APIRouter(prefix="/workspace", tags=["agent-workspace"])

MAX_MESSAGE_CHARS = 2000


class ThreadIn(BaseModel):
    title: str = ""
    agent: str = "WorkspaceBot"


class ThreadPatch(BaseModel):
    title: str | None = None
    agent: str | None = None


class MessageIn(BaseModel):
    content: str = Field(default="", max_length=MAX_MESSAGE_CHARS)


def _thread_dict(thread: AgentThread, messages: list[AgentThreadMessage] | None = None) -> dict:
    payload = {
        "id": thread.id, "title": thread.title, "agent_name": thread.agent_name,
        "created_at": thread.created_at, "updated_at": thread.updated_at,
        "message_count": len(thread.messages or []),
    }
    if messages is not None:
        payload["messages"] = [_message_dict(m) for m in messages]
    return payload


def _message_dict(message: AgentThreadMessage) -> dict:
    return {
        "id": message.id, "role": message.role, "content": message.content,
        "steps": message.steps or [], "model_mode": message.model_mode,
        "created_at": message.created_at,
    }


def _active_unified_provider(db: DbSession, organization_id: str) -> tuple[str | None, str | None]:
    selection = resolve_selection(db, organization_id)
    name = selection.provider if selection else settings.active_ai_provider
    if name == "openrouter" and settings.openrouter_configured:
        model = selection.model if selection and selection.provider == "openrouter" else settings.openrouter_model
        return "openrouter", model
    if name == "gemini" and settings.gemini_configured and (not settings.free_only_mode or settings.gemini_free_tier_confirmed):
        model = selection.model if selection and selection.provider == "gemini" else settings.gemini_model
        return "gemini", model
    if name == "ollama" and settings.ollama_configured:
        model = selection.model if selection and selection.provider == "ollama" else settings.ollama_model
        return "ollama", model
    return None, None


@router.get("")
def workspace_status(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    framework = langgraph_adapter.status()
    langgraph_live = bool(framework.get("available") and framework.get("model") != "deterministic")
    provider_name, provider_model = _active_unified_provider(db, org_id(user))

    if langgraph_live:
        demo_mode = False
        engine = "langgraph"
        model_label = framework.get("model")
        note = "A live LangGraph model is configured. It proposes calls; the gateway authorizes them."
    elif provider_name and provider_model:
        demo_mode = False
        engine = "unified-provider-manager"
        model_label = f"{provider_name}/{provider_model}"
        mode_tag = "on" if settings.free_only_mode else "off"
        note = (
            f"Workspace uses {provider_name} ({provider_model}) via the unified provider manager "
            f"(FREE_ONLY_MODE={mode_tag}). Every tool call crosses the gateway."
        )
    else:
        demo_mode = True
        engine = "deterministic-demo"
        model_label = "deterministic"
        note = (
            "No live AI provider is configured, so the workspace runs the deterministic planner demo. "
            "Every tool call still crosses the gateway."
        )

    return {
        "framework": {**framework, "engine": engine, "provider": provider_name, "model": model_label},
        "engine": engine,
        "provider": provider_name,
        "mode": "deterministic-demo" if demo_mode else "live-model",
        "demo_mode": demo_mode,
        "live_model_ready": not demo_mode,
        "model": model_label,
        "note": note,
        "agents": [
            {"name": a.name, "status": a.status, "description": a.description}
            for a in db.query(Agent).filter(Agent.organization_id == org_id(user)).order_by(Agent.name).all()
        ],
        "tools": [
            {"name": t.name, "description": t.description, "sensitivity": t.sensitivity}
            for t in db.query(ToolDefinition).filter(
                ToolDefinition.organization_id == org_id(user), ToolDefinition.is_enabled.is_(True)
            ).order_by(ToolDefinition.name).all()
        ],
        "threads": db.query(AgentThread).filter(AgentThread.user_id == user.id).count(),
        "emails":     db.query(SimulatedEmail).filter(SimulatedEmail.organization_id == org_id(user)).count(),
    "pending_approvals": db.query(Approval).filter(
        Approval.organization_id == org_id(user), Approval.status == "pending"
    ).count(),
        "sse": "/api/v1/events/stream",
        "enforcement": "The model proposes; AIGuard decides, executes once or blocks, and audits every step.",
    }


@router.get("/threads")
def list_threads(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    rows = (
        db.query(AgentThread)
        .filter(AgentThread.organization_id == org_id(user), AgentThread.user_id == user.id)
        .order_by(desc(AgentThread.updated_at))
        .all()
    )
    return {"items": [_thread_dict(t) for t in rows]}


@router.post("/threads", status_code=201)
def create_thread(body: ThreadIn, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    from app.platform_security import require_capability
    require_capability(user, "run_tasks")
    agent = db.query(Agent).filter(
        Agent.organization_id == org_id(user), Agent.name == (body.agent or "WorkspaceBot")
    ).first()
    if not agent:
        raise ApiError(400, f'Agent "{body.agent}" is not registered. Choose a registered identity.')
    created = now()
    thread = AgentThread(
        id=uid("thr-"), organization_id=org_id(user), user_id=user.id, agent_name=agent.name,
        title=(body.title or "").strip()[:160] or "New session", created_at=created, updated_at=created,
    )
    db.add(thread)
    db.commit()
    db.refresh(thread)
    return _thread_dict(thread, [])


@router.get("/threads/{thread_id}")
def get_thread(thread_id: str, user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    thread = _owned_thread(db, thread_id, user)
    messages = (
        db.query(AgentThreadMessage)
        .filter(AgentThreadMessage.thread_id == thread.id)
        .order_by(AgentThreadMessage.created_at, AgentThreadMessage.id)
        .all()
    )
    return _thread_dict(thread, messages)


@router.patch("/threads/{thread_id}")
def patch_thread(thread_id: str, body: ThreadPatch, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    thread = _owned_thread(db, thread_id, user)
    if body.title is not None:
        thread.title = body.title.strip()[:160] or thread.title
    if body.agent is not None:
        agent = db.query(Agent).filter(
            Agent.organization_id == org_id(user), Agent.name == body.agent
        ).first()
        if not agent:
            raise ApiError(400, f'Agent "{body.agent}" is not registered.')
        thread.agent_name = agent.name
    thread.updated_at = now()
    db.commit()
    db.refresh(thread)
    return _thread_dict(thread)


@router.delete("/threads/{thread_id}")
def delete_thread(thread_id: str, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    thread = _owned_thread(db, thread_id, user)
    db.delete(thread)
    db.commit()
    return {"deleted": thread_id}


def _execute_gateway_plan(db: DbSession, thread: AgentThread, steps_plan: list[dict], *, mode: str, provider: str | None, model: str | None) -> dict:
    from app.tools.registry import get_tool

    executed: list[dict] = []
    for item in steps_plan:
        tool_name = str(item.get("tool") or "").strip()
        args = item.get("arguments") or {}
        if not tool_name or tool_name.lower() in ("none", "null", "n/a"):
            continue
        # Never send an unregistered/fabricated tool to the gateway from a model
        # plan; record the rejection honestly instead of executing anything.
        if not get_tool(tool_name, thread.organization_id):
            executed.append({
                "tool": tool_name, "arguments": args, "decision": "ERROR",
                "reason": "The model proposed an unregistered tool; nothing was executed.",
                "reason_code": "UNREGISTERED_TOOL", "request_id": None,
                "audit_event_ids": [], "result": None,
                "error": "unregistered tool", "duration_ms": 0,
                "note": item.get("reason", ""),
            })
            continue
        out = run_gateway(
            db, agent_name=thread.agent_name, tool_name=tool_name, args=args,
            organization_id=thread.organization_id,
        )
        out = out[0] if isinstance(out, tuple) else out
        dec = out.get("decision") or {}
        req = out.get("request") or {}
        apr = out.get("approval") or {}
        exe = out.get("execution") or {}
        executed.append({
            "tool": tool_name,
            "arguments": args,
            "decision": dec.get("decision", "ERROR"),
            "reason": dec.get("reason", ""),
            "reason_code": dec.get("reason_code", ""),
            "request_id": req.get("id"),
            "policy_id": dec.get("policy_id"),
            "policy_version": dec.get("policy_version"),
            "approval_id": apr.get("id"),
            "execution_id": exe.get("id"),
            "audit_event_ids": out.get("audit_event_ids") or [],
            "result": exe.get("result"),
            "error": exe.get("error"),
            "duration_ms": exe.get("duration_ms"),
            "note": item.get("reason", ""),
        })
    return executed


def _run_agent(db: DbSession, thread: AgentThread, task: str, history: list[dict]) -> dict:
    from app.agent_runtime.conversation import follow_up_answer, memory_context

    framework = langgraph_adapter.status()
    if framework.get("available") and framework.get("model") != "deterministic":
        try:
            return langgraph_adapter.run(task=task, agent_name=thread.agent_name, history=history)
        except RuntimeError as exc:
            raise ApiError(503, str(exc)) from exc
        except Exception as exc:
            raise ApiError(502, f"The agent run failed: {type(exc).__name__}") from exc

    provider_name, provider_model = _active_unified_provider(db, thread.organization_id)

    # Follow-up questions are answered strictly from persisted tool results in
    # this thread (and only this thread). No new tool call is proposed, so the
    # model can neither forget the previous result nor invent a new ID.
    memory_answer = follow_up_answer(task, history)
    if memory_answer:
        return {
            "final": memory_answer,
            "steps": [],
            "answered_from_memory": True,
            "framework": {
                "mode": "live" if (provider_name and provider_model) else "deterministic",
                "engine": "unified-provider-manager" if (provider_name and provider_model) else "deterministic-demo",
                "provider": provider_name,
                "model": f"{provider_name}/{provider_model}" if (provider_name and provider_model) else "deterministic",
                "memory": "thread-history",
            },
            "enforcement": "Follow-up answered from persisted tool results in this thread; no tool was called.",
        }

    if provider_name and provider_model:
        try:
            enforce_tenant_limits(db, organization_id=thread.organization_id)
            provider = get_provider(provider_name)
            tools_meta = public_registry(include_synthetic=True)
            plan_res = provider.generate_plan(
                instruction=task, tools=tools_meta,
                context={
                    "history": history[-6:],
                    "conversation": history[-12:],
                    "tool_results": memory_context(history),
                },
                model=provider_model,
            )
            executed = _execute_gateway_plan(
                db, thread, plan_res.plan.get("steps") or [],
                mode="live", provider=provider_name, model=provider_model,
            )
            final_state = "WAITING_FOR_APPROVAL" if any(s.get("decision") == "REQUIRE_APPROVAL" for s in executed) else "COMPLETED"
            final = generate_final_response(
                db, organization_id=thread.organization_id, instruction=task, steps=executed, state=final_state,
            )
            final_text = final.get("text") or "Completed."
            return {
                "final": final_text,
                "steps": executed,
                "framework": {
                    "mode": "live", "engine": "unified-provider-manager",
                    "provider": provider_name, "model": f"{provider_name}/{provider_model}",
                },
                "enforcement": "The model proposes; AIGuard decides, executes once or blocks, and audits every step.",
            }
        except (ProviderError, FreeOnlyViolation) as exc:
            raise ApiError(503, f"AI provider unavailable ({provider_name}): {exc}") from exc
        except ApiError:
            raise
        except Exception as exc:
            raise ApiError(502, f"The agent run failed: {type(exc).__name__}") from exc

    if framework.get("available"):
        try:
            return langgraph_adapter.run(task=task, agent_name=thread.agent_name, history=history)
        except RuntimeError as exc:
            raise ApiError(503, str(exc)) from exc
        except Exception as exc:
            raise ApiError(502, f"The agent run failed: {type(exc).__name__}") from exc

    # Deterministic fallback when neither a live provider nor langchain_core is available.
    from app.agent_runtime.planner import _local_plan
    from app.tools.registry import tool_names
    plan = _local_plan(task, tool_names(), thread.organization_id)
    executed = _execute_gateway_plan(
        db, thread, plan.get("steps") or [], mode="deterministic", provider=None, model="deterministic",
    )
    final_state = "WAITING_FOR_APPROVAL" if any(s.get("decision") == "REQUIRE_APPROVAL" for s in executed) else "COMPLETED"
    final = generate_final_response(
        db, organization_id=thread.organization_id, instruction=task, steps=executed, state=final_state,
    )
    return {
        "final": final.get("text") or "Completed.",
        "steps": executed,
        "framework": {"mode": "deterministic", "engine": "deterministic-demo", "model": "deterministic"},
        "enforcement": "The model proposes; AIGuard decides, executes once or blocks, and audits every step.",
    }


def _store_assistant(db: DbSession, thread: AgentThread, run: dict) -> AgentThreadMessage:
    assistant = AgentThreadMessage(
        id=uid("msg-"), thread_id=thread.id, role="assistant", content=run["final"],
        steps=run["steps"], model_mode=run["framework"]["mode"], created_at=now(),
    )
    db.add(assistant)
    thread.updated_at = assistant.created_at
    db.commit()
    db.refresh(assistant)
    db.refresh(thread)
    return assistant


@router.post("/threads/{thread_id}/messages", status_code=201)
def send_message(thread_id: str, body: MessageIn, user: User = Depends(require_roles("admin", "company_admin", "platform_admin")), db: DbSession = Depends(get_db)):
    thread = _owned_thread(db, thread_id, user)
    content = body.content.strip()
    if not content:
        raise ApiError(400, "Write a request for the agent.")
    if len(content) > MAX_MESSAGE_CHARS:
        raise ApiError(400, f"Keep the request under {MAX_MESSAGE_CHARS} characters.")

    history = [
        {"role": m.role, "content": m.content, "steps": m.steps or []}
        for m in db.query(AgentThreadMessage)
        .filter(AgentThreadMessage.thread_id == thread.id)
        .order_by(AgentThreadMessage.created_at, AgentThreadMessage.id)
        .all()
    ]
    created = now()
    user_message = AgentThreadMessage(
        id=uid("msg-"), thread_id=thread.id, role="user", content=content,
        steps=[], model_mode="", created_at=created,
    )
    db.add(user_message)
    if thread.title in ("", "New session"):
        thread.title = content[:80]
    thread.updated_at = created
    db.commit()

    run = _run_agent(db, thread, content, history)
    assistant = _store_assistant(db, thread, run)
    return {
        "thread": _thread_dict(thread),
        "user_message": _message_dict(user_message),
        "message": _message_dict(assistant),
        "framework": run["framework"],
        "enforcement": run["enforcement"],
    }


@router.post("/threads/{thread_id}/retry", status_code=201)
def retry_message(thread_id: str, user: User = Depends(require_roles("admin", "company_admin", "platform_admin")), db: DbSession = Depends(get_db)):
    """Re-run the agent for the last user turn without duplicating that turn."""
    thread = _owned_thread(db, thread_id, user)
    messages = (
        db.query(AgentThreadMessage)
        .filter(AgentThreadMessage.thread_id == thread.id)
        .order_by(AgentThreadMessage.created_at, AgentThreadMessage.id)
        .all()
    )
    last = messages[-1] if messages else None
    if not last or last.role != "user":
        raise ApiError(409, "There is no unanswered user message to retry.")
    if len(messages) > 40:
        raise ApiError(409, "This session is too long to retry; start a new session.")
    history = [{"role": m.role, "content": m.content, "steps": m.steps or []} for m in messages[:-1]]
    run = _run_agent(db, thread, last.content, history)
    assistant = _store_assistant(db, thread, run)
    return {
        "thread": _thread_dict(thread),
        "user_message": _message_dict(last),
        "message": _message_dict(assistant),
        "framework": run["framework"],
        "enforcement": run["enforcement"],
    }


@router.get("/emails")
def email_outbox(_user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    rows = (
        db.query(SimulatedEmail)
        .filter(SimulatedEmail.organization_id == org_id(_user))
        .order_by(desc(SimulatedEmail.created_at))
        .limit(50)
        .all()
    )
    return {
        "items": [
            {
                "id": e.id, "to": e.to_address, "subject": e.subject, "body": e.body,
                "status": e.status, "request_id": e.action_request_id, "created_at": e.created_at,
            }
            for e in rows
        ],
        "note": "Simulated outbox. Nothing was sent to a real address.",
    }


def _owned_thread(db: DbSession, thread_id: str, user: User) -> AgentThread:
    thread = (
        db.query(AgentThread)
        .filter(AgentThread.id == thread_id, AgentThread.organization_id == org_id(user))
        .first()
    )
    if not thread or (thread.user_id != user.id and user.role != "admin"):
        raise ApiError(404, "Agent session not found")
    return thread
