"""Agent integration endpoints. Every proposed call still crosses the gateway."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session as DbSession

from app.ai_agents.demo_agent import demo_agent
from app.ai_agents.langgraph_adapter import DEFAULT_AGENT, ensure_langgraph_agent, langgraph_adapter
from app.ai_agents.mcp_adapter import mcp_adapter
from app.ai_agents.openai_adapter import openai_adapter
from app.core.exceptions import ApiError
from app.core.security import get_current_user, require_roles
from app.database import get_db
from app.models import Agent, AuditEvent, ToolDefinition, User
from app.serializers import tool_dict
from app.services import run_gateway

router = APIRouter(prefix="/ai-agents", tags=["ai-agents"])


class AgentTaskIn(BaseModel):
    task: str = ""


class LangGraphRunIn(BaseModel):
    task: str = ""
    agent: str = DEFAULT_AGENT


def _trace(db: DbSession, *, agent: str, task: str, proposal, out: dict) -> dict:
    events = (
        db.query(AuditEvent)
        .filter(AuditEvent.action_request_id == out["request"]["id"])
        .order_by(AuditEvent.sequence_number)
        .all()
    )
    return {
        "agent": agent, "task": task, "proposed_tool": proposal.tool,
        "arguments": proposal.args, "request_id": out["request"]["id"],
        "policy_id": out["decision"]["policy_id"], "policy_version": out["decision"]["policy_version"],
        "decision": out["decision"]["decision"], "reason_code": out["decision"]["reason_code"],
        "approval_id": (out.get("approval") or {}).get("id"),
        "execution": out["execution"], "duration_ms": out["request"]["duration_ms"],
        "audit_event_ids": [e.id for e in events],
        "note": "The agent proposed; the AIGuard gateway decided and executed (or did not).",
    }


@router.get("")
def integrations(_user: User = Depends(get_current_user)):
    return {
        "scripted": demo_agent.status(),
        "langgraph": langgraph_adapter.status(),
        "openai": openai_adapter.status(),
        "mcp": mcp_adapter.status(),
        "enforcement": "AIGuard gateway. An agent, model or MCP server never authorizes a protected operation.",
    }


@router.post("/demo/run")
def run_scripted(body: AgentTaskIn, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    proposal = demo_agent.propose(body.task)
    if not proposal:
        raise ApiError(400, "The scripted agent could not map that task. Try: read ticket, search customer, bulk export customers, change credit limit, delete user.")
    out = run_gateway(db, agent_name=proposal.agent, tool_name=proposal.tool, args=proposal.args)
    return {"proposal": proposal.to_dict(), "gateway": out, "trace": _trace(db, agent=proposal.agent, task=body.task, proposal=proposal, out=out)}


@router.post("/openai/run")
async def run_openai(body: AgentTaskIn, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    status = openai_adapter.status()
    if not status["available"]:
        raise ApiError(503, "The OpenAI Agents SDK is optional and not available here: " + str(status["error"]))
    tools = [
        tool_dict(db, t, user.organization_id)
        for t in db.query(ToolDefinition)
        .filter(ToolDefinition.organization_id == user.organization_id).all()
    ]
    proposal = await openai_adapter.propose(body.task, tools)
    out = run_gateway(db, agent_name=proposal.agent, tool_name=proposal.tool, args=proposal.args)
    return {"proposal": proposal.to_dict(), "gateway": out, "trace": _trace(db, agent=proposal.agent, task=body.task, proposal=proposal, out=out)}


@router.post("/langgraph/run")
def run_langgraph(body: LangGraphRunIn, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    """Run a real LangGraph ReAct agent. Every tool call crosses the gateway."""
    status = langgraph_adapter.status()
    if not status["available"]:
        raise ApiError(503, "LangGraph is optional and not available here: " + str(status["error"]))
    task = body.task.strip()
    if not task:
        raise ApiError(400, "Describe the task for the LangGraph agent, for example: read ticket T-1001.")

    agent_name = (body.agent or DEFAULT_AGENT).strip()
    agent = db.query(Agent).filter(Agent.name == agent_name).first()
    if agent_name == DEFAULT_AGENT and not agent:
        agent = ensure_langgraph_agent(db)
    if not agent:
        raise ApiError(400, f'Agent "{agent_name}" is not registered. Register it first so identity and tool grants are enforced.')

    try:
        result = langgraph_adapter.run(task=task, agent_name=agent.name)
    except RuntimeError as exc:
        raise ApiError(503, str(exc)) from exc
    return {**result, "integration": status, "agent_status": agent.status}


@router.get("/mcp/tools")
async def mcp_tools(_user: User = Depends(require_roles("admin", "analyst"))):
    try:
        return {"tools": await mcp_adapter.list_tools(), "note": "Discovery only. Register a tool and authorize an agent before invocation."}
    except RuntimeError as exc:
        raise ApiError(503, str(exc)) from exc
