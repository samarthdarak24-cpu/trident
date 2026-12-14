"""Governed execution of administrator-approved MCP tools."""
from __future__ import annotations

import asyncio

from sqlalchemy.orm import Session as DbSession

from app.ai_agents.mcp_adapter import mcp_adapter
from app.models_platform import MCPApprovedTool
from app.tools.registry import ToolSpec


def invoke(db: DbSession, organization_id: str, tool_name: str, args: dict) -> dict:
    row = db.query(MCPApprovedTool).filter(
        MCPApprovedTool.organization_id == organization_id,
        MCPApprovedTool.tool_name == tool_name,
        MCPApprovedTool.approved.is_(True),
        MCPApprovedTool.enabled.is_(True),
    ).first()
    if not row:
        raise RuntimeError("MCP tool is not approved for this workspace.")
    if row.server_key != mcp_adapter.server_key():
        raise RuntimeError("MCP server configuration changed; re-approve the tool.")
    result = asyncio.run(mcp_adapter.call_tool(tool_name, args or {}))
    if result.get("isError"):
        text = " ".join(str(x.get("text", "")) for x in result.get("content", []))[:300]
        raise RuntimeError(f"MCP tool reported an error: {text}")
    return result


def verify_shape(args: dict, result: dict) -> dict:
    has_payload = bool(result.get("structuredContent") is not None or result.get("content"))
    return {
        "status": "verified" if has_payload else "mismatch",
        "method": "result-shape",
        "provider_reference": str(result.get("tool", "mcp"))[:255],
        "detail": {"items": len(result.get("content", [])), "structured": result.get("structuredContent") is not None},
    }


def mcp_tool_spec(row: MCPApprovedTool) -> ToolSpec:
    def handler(args: dict) -> dict:
        from app.database import SessionLocal
        with SessionLocal() as db:
            return invoke(db, row.organization_id, row.tool_name, args)

    return ToolSpec(
        name=row.tool_name,
        description=f"Approved MCP tool from {row.server_key}: {row.description[:200]}",
        input_schema=row.input_schema or {"type": "object"},
        risk=row.risk,
        provider="mcp",
        permission=row.permission,
        handler=handler,
        verify=verify_shape,
        timeout_seconds=20,
        organization_id=row.organization_id,
        tags=["mcp", "approved", "governed"],
    )
