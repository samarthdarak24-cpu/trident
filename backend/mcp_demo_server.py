"""Minimal MCP server used to verify AIGuard's MCP discovery adapter end-to-end.

Run standalone:  python mcp_demo_server.py
AIGuard discovers its tools when MCP_SERVER_COMMAND points at this file.
Tool invocation is intentionally not exposed outside the AIGuard gateway.
"""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

server = MCPServer("aiguard-demo-mcp")


@server.tool()
def echo_ticket(ticket_id: str) -> dict:
    """Return a synthetic support ticket (demo data only)."""
    return {"ticket_id": ticket_id, "status": "open", "subject": "Synthetic MCP ticket", "source": "mcp-demo-server"}


@server.tool()
def customer_lookup(query: str) -> dict:
    """Look up a synthetic customer by name (demo data only)."""
    return {"query": query, "matches": [{"customer_id": "C-101", "name": "Acme (synthetic)"}], "source": "mcp-demo-server"}


if __name__ == "__main__":
    server.run()
