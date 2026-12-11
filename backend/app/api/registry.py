"""Agent registry and protected-tool registry (admin writes, authenticated reads)."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session as DbSession

from app.audit import append_audit
from app.core.exceptions import ApiError
from app.core.security import get_current_user, require_roles
from app.core.utils import now
from app.database import get_db
from app.governance import SENSITIVITIES
from app.models import Agent, AgentToolPermission, ToolDefinition, User, uid
from app.schemas import AgentIn, AgentPatch, ToolIn, ToolPatch
from app.serializers import agent_dict, tool_dict

router = APIRouter(tags=["registry"])


@router.get("/agents")
def list_agents(_user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    return [agent_dict(a) for a in db.query(Agent).order_by(Agent.created_at).all()]


@router.post("/agents", status_code=201)
def create_agent(body: AgentIn, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    name = body.name.strip()
    if not name:
        raise ApiError(400, "Agent name is required.")
    if db.query(Agent).filter(Agent.name.ilike(name)).first():
        raise ApiError(409, "An agent with that name already exists.")
    tool_names = [t for t in (body.tools or []) if db.query(ToolDefinition).filter(ToolDefinition.name == t).first()]
    agent = Agent(
        organization_id="org-1", name=name, description=body.description[:300],
        owner=user.display_name, status="disabled" if body.status == "disabled" else "active",
        environment="demo", last_seen_at=now(), created_at=now(),
    )
    db.add(agent)
    db.flush()
    for tool_name in tool_names:
        db.add(AgentToolPermission(agent_id=agent.id, tool_name=tool_name))
    append_audit(db, event_type="agent.created", organization_id="org-1", actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="AGENT_CREATED")
    db.commit()
    db.refresh(agent)
    return agent_dict(agent)


@router.get("/agents/{agent_id}")
def get_agent(agent_id: str, _user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise ApiError(404, "Agent not found")
    return agent_dict(agent)


@router.patch("/agents/{agent_id}")
def patch_agent(agent_id: str, body: AgentPatch, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise ApiError(404, "Agent not found")
    if body.name is not None:
        name = body.name.strip()
        if not name:
            raise ApiError(400, "Agent name cannot be empty.")
        clash = db.query(Agent).filter(Agent.name.ilike(name), Agent.id != agent.id).first()
        if clash:
            raise ApiError(409, "An agent with that name already exists.")
        agent.name = name
    if body.status is not None:
        agent.status = "active" if body.status == "active" else "disabled"
    if body.tools is not None:
        agent.permissions.clear()
        db.flush()
        for tool_name in body.tools:
            if db.query(ToolDefinition).filter(ToolDefinition.name == tool_name).first():
                db.add(AgentToolPermission(agent_id=agent.id, tool_name=tool_name))
    if body.description is not None:
        agent.description = body.description[:300]
    append_audit(db, event_type="agent.updated", organization_id="org-1", actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="AGENT_UPDATED")
    db.commit()
    db.refresh(agent)
    return agent_dict(agent)


@router.put("/agents/{agent_id}/permissions")
def set_permissions(agent_id: str, tool_names: list[str], user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise ApiError(404, "Agent not found")
    agent.permissions.clear()
    db.flush()
    for tool_name in tool_names:
        if db.query(ToolDefinition).filter(ToolDefinition.name == tool_name).first():
            db.add(AgentToolPermission(agent_id=agent.id, tool_name=tool_name))
    append_audit(db, event_type="agent.permissions_changed", organization_id="org-1", actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="PERMISSIONS_CHANGED")
    db.commit()
    db.refresh(agent)
    return agent_dict(agent)


@router.get("/tools")
def list_tools(_user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    return [tool_dict(db, t) for t in db.query(ToolDefinition).order_by(ToolDefinition.created_at).all()]


@router.post("/tools", status_code=201)
def create_tool(body: ToolIn, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    name = body.name.strip()
    if not re.fullmatch(r"[a-z][a-z0-9_]{2,49}", name):
        raise ApiError(400, "Tool name must be snake_case (3–50 chars, a–z, 0–9, _).")
    if db.query(ToolDefinition).filter(ToolDefinition.name == name).first():
        raise ApiError(409, "A tool with that name already exists.")
    required = [str(x).strip() for x in body.required_args if str(x).strip()][:12]
    tool = ToolDefinition(
        organization_id="org-1", name=name, description=(body.description or "Synthetic protected tool")[:300],
        sensitivity=body.sensitivity if body.sensitivity in SENSITIVITIES else "medium",
        required_args=required, args_schema=body.args_schema, adapter_name="synthetic",
        is_enabled=body.is_enabled, created_at=now(),
    )
    db.add(tool)
    append_audit(db, event_type="tool.created", organization_id="org-1", actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="TOOL_CREATED")
    db.commit()
    db.refresh(tool)
    return tool_dict(db, tool)


@router.get("/tools/{tool_id}")
def get_tool(tool_id: str, _user: User = Depends(get_current_user), db: DbSession = Depends(get_db)):
    tool = db.get(ToolDefinition, tool_id)
    if not tool:
        raise ApiError(404, "Tool not found")
    return tool_dict(db, tool)


@router.patch("/tools/{tool_id}")
def patch_tool(tool_id: str, body: ToolPatch, user: User = Depends(require_roles("admin")), db: DbSession = Depends(get_db)):
    tool = db.get(ToolDefinition, tool_id)
    if not tool:
        raise ApiError(404, "Tool not found")
    if body.is_enabled is not None:
        tool.is_enabled = body.is_enabled
    if body.description is not None:
        tool.description = body.description[:300]
    if body.sensitivity is not None and body.sensitivity in SENSITIVITIES:
        tool.sensitivity = body.sensitivity
    if body.required_args is not None:
        tool.required_args = [str(x).strip() for x in body.required_args if str(x).strip()][:12]
    if body.args_schema is not None:
        tool.args_schema = body.args_schema or None
    append_audit(db, event_type="tool.updated", organization_id="org-1", actor_type="user", actor_id=user.id, decision="ALLOW", reason_code="TOOL_UPDATED")
    db.commit()
    db.refresh(tool)
    return tool_dict(db, tool)
