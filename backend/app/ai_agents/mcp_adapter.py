"""Official MCP Python SDK adapter (discovery only).

Protected invocation stays behind AIGuard: this module can list an MCP server's
tools, but it deliberately exposes no direct call path that would bypass the
gateway. Register a discovered tool as a protected tool to invoke it.
"""
from __future__ import annotations

import os
import shlex


class MCPAdapter:
    name = "mcp"

    def __init__(self) -> None:
        self.command = os.getenv("MCP_SERVER_COMMAND", "").strip()

    def _sdk(self):
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client

            return ClientSession, StdioServerParameters, stdio_client, None
        except Exception as exc:
            return None, None, None, f"{type(exc).__name__}: {exc}"

    def status(self) -> dict:
        _, _, _, error = self._sdk()
        return {
            "available": error is None and bool(self.command),
            "mode": "mcp", "requires_api_key": False,
            "sdk_installed": error is None, "server_configured": bool(self.command),
            "error": error if error else (None if self.command else "MCP_SERVER_COMMAND is not set"),
            "note": "Discovery only. Tool invocation must go through the AIGuard gateway after the tool is registered and the agent is authorized.",
        }

    async def list_tools(self) -> list[dict]:
        ClientSession, StdioServerParameters, stdio_client, error = self._sdk()
        if error:
            raise RuntimeError(f"MCP SDK unavailable: {error}")
        if not self.command:
            raise RuntimeError("MCP_SERVER_COMMAND is not set.")
        parts = shlex.split(self.command, posix=False)
        params = StdioServerParameters(command=parts[0], args=parts[1:])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listed = await session.list_tools()
                return [
                    {"name": tool.name, "description": tool.description or "", "schema": getattr(tool, "inputSchema", None)}
                    for tool in listed.tools
                ]


mcp_adapter = MCPAdapter()
