"""Tenant-scoped dynamic tool registry.

Discovered MCP tools and Gmail tools are registered here only after an explicit
admin action or a successful OAuth connection. They are never global.
"""
from __future__ import annotations

import contextvars
from contextvars import ContextVar
from typing import Iterable

from sqlalchemy.orm import Session as DbSession

from app.models_platform import MCPApprovedTool, OAuthToken
from app.tools.registry import REGISTRY, ToolSpec, get_tool as get_static_tool

_DYNAMIC: dict[tuple[str, str], ToolSpec] = {}
_org_context: contextvars.ContextVar[str | None] = ContextVar("aiguard_tool_org", default=None)


def set_organization(organization_id: str | None):
    return _org_context.set(organization_id)


def reset_organization(token) -> None:
    _org_context.reset(token)


def current_organization() -> str | None:
    return _org_context.get()


def register(organization_id: str, spec: ToolSpec) -> None:
    if not organization_id:
        raise ValueError("Dynamic tools require organization_id")
    spec.organization_id = organization_id
    _DYNAMIC[(organization_id, spec.name)] = spec


def unregister(organization_id: str, name: str) -> None:
    _DYNAMIC.pop((organization_id, name), None)


def get(organization_id: str | None, name: str) -> ToolSpec | None:
    if not organization_id:
        return None
    return _DYNAMIC.get((organization_id, name))


def names(organization_id: str | None) -> list[str]:
    if not organization_id:
        return []
    return sorted(name for (org, name) in _DYNAMIC if org == organization_id)


def specs(organization_id: str | None) -> list[ToolSpec]:
    if not organization_id:
        return []
    return [spec for (org, _), spec in _DYNAMIC.items() if org == organization_id]


def resolve(name: str, organization_id: str | None = None) -> ToolSpec | None:
    """Dynamic tenant tool first, then the static registry."""
    return get(organization_id or current_organization(), name) or get_static_tool(name)


def load_from_database(db: DbSession) -> dict:
    """Rehydrate approved dynamic tools after a worker restart."""
    from app.google_gmail import gmail_tool_specs
    from app.mcp_execution import mcp_tool_spec

    loaded = {"gmail": 0, "mcp": 0}
    connected = db.query(OAuthToken).filter(
        OAuthToken.provider == "google_workspace", OAuthToken.status.in_(("connected", "configured"))
    ).all()
    for row in connected:
        for spec in gmail_tool_specs(row.organization_id):
            register(row.organization_id, spec)
            loaded["gmail"] += 1
    for row in db.query(MCPApprovedTool).filter(
        MCPApprovedTool.approved.is_(True), MCPApprovedTool.enabled.is_(True)
    ).all():
        register(row.organization_id, mcp_tool_spec(row))
        loaded["mcp"] += 1
    return loaded
