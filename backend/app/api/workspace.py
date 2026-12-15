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
from app.core.exceptions import ApiError
from app.core.security import get_current_user, require_roles
from app.core.utils import now
from app.database import get_db
from app.models import Agent, AgentThread, AgentThreadMessage, Approval, SimulatedEmail, ToolDefinition, User, uid
from app.platform_security import org_id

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


@router.get("")
def workspace_status(user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    framework = langgraph_adapter.status()
    demo_mode = framework.get("model") == "deterministic"
    return {
        "framework": framework,
        "mode": "deterministic-demo" if demo_mode else "live-model",
        "demo_mode": demo_mode,
        "live_model_ready": framework.get("live_model_ready", False),
        "model": framework.get("model"),
        "note": (
            "No model key is configured, so the workspace runs the deterministic planner demo. "
            "Every tool call still crosses the gateway."
            if demo_mode else "A live model is configured. It proposes calls; the gateway authorizes them."
        ),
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


def _run_agent(db: DbSession, thread: AgentThread, task: str, history: list[dict]) -> dict:
    framework = langgraph_adapter.status()
    if not framework.get("available"):
        raise ApiError(503, "LangGraph is not available: " + str(framework.get("error")))
    try:
        return langgraph_adapter.run(task=task, agent_name=thread.agent_name, history=history)
    except RuntimeError as exc:
        raise ApiError(503, str(exc)) from exc
    except Exception as exc:  # keep the thread usable and do not leak internals
        raise ApiError(502, f"The agent run failed: {type(exc).__name__}") from exc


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
def send_message(thread_id: str, body: MessageIn, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    thread = _owned_thread(db, thread_id, user)
    content = body.content.strip()
    if not content:
        raise ApiError(400, "Write a request for the agent.")
    if len(content) > MAX_MESSAGE_CHARS:
        raise ApiError(400, f"Keep the request under {MAX_MESSAGE_CHARS} characters.")

    history = [
        {"role": m.role, "content": m.content}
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
def retry_message(thread_id: str, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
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
    history = [{"role": m.role, "content": m.content} for m in messages[:-1]]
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
