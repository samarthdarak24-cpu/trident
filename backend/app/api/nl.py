"""Natural-language interpretation endpoints.

These endpoints convert plain-English requests into the exact payloads the
existing REST APIs accept. They are read-only: nothing is stored, evaluated or
executed here. Normal backend validation and governance still apply when the
resulting payload is submitted to the existing endpoints.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session as DbSession

from app.core.security import get_current_user
from app.database import get_db
from app.models import Agent, ToolDefinition, User
from app.natural_language import (
    interpret_agent_request,
    interpret_conditions_request,
    interpret_gateway_request,
    interpret_policy_rule,
    interpret_tool_request,
)
from app.platform_security import org_id
from app.schemas import NLInterpretIn
from app.serializers import agent_dict, tool_dict

router = APIRouter(prefix="/nl", tags=["natural-language"])


def _org_agents(db: DbSession, organization_id: str) -> list[dict]:
    rows = (
        db.query(Agent)
        .filter(Agent.organization_id == organization_id)
        .order_by(Agent.created_at)
        .all()
    )
    return [agent_dict(a) for a in rows]


def _org_tools(db: DbSession, organization_id: str) -> list[dict]:
    rows = (
        db.query(ToolDefinition)
        .filter(ToolDefinition.organization_id == organization_id)
        .order_by(ToolDefinition.created_at)
        .all()
    )
    return [tool_dict(db, t, organization_id) for t in rows]


@router.post("/interpret/gateway")
def interpret_gateway(
    body: NLInterpretIn,
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
):
    org = org_id(user)
    return interpret_gateway_request(
        body.text,
        organization_id=org,
        agents=_org_agents(db, org),
        tools=_org_tools(db, org),
        answers=body.answers,
    )


@router.post("/interpret/policy")
def interpret_policy(
    body: NLInterpretIn,
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
):
    org = org_id(user)
    return interpret_policy_rule(
        body.text,
        agents=_org_agents(db, org),
        tools=_org_tools(db, org),
        answers=body.answers,
    )


@router.post("/interpret/policy-conditions")
def interpret_policy_conditions(
    body: NLInterpretIn,
    user: User = Depends(get_current_user),
):
    return interpret_conditions_request(body.text, tool_hint=body.tool_hint)


@router.post("/interpret/tool")
def interpret_tool(
    body: NLInterpretIn,
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
):
    org = org_id(user)
    names = [str(t.get("name")) for t in _org_tools(db, org)]
    return interpret_tool_request(
        body.text, answers=body.answers, available_tools=names,
    )


@router.post("/interpret/agent")
def interpret_agent(
    body: NLInterpretIn,
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
):
    org = org_id(user)
    return interpret_agent_request(
        body.text,
        agents=_org_agents(db, org),
        tools=_org_tools(db, org),
        answers=body.answers,
    )
