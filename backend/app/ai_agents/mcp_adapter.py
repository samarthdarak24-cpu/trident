"""Official MCP Python SDK adapter: discovery, connection test and tool invocation.

Execution is only reachable through the AIGuard gateway after an administrator has
approved a discovered tool. The server command is trusted administrator configuration,
not model-controlled input; no shell is used.
"""
from __future__ import annotations

import hashlib
import re
import shlex

from app.core.config import settings

_SHELL_META = re.compile(r"[|;&`$<>\n\r]")


class MCPAdapter:
    name = "mcp"

    def __init__(self) -> None:
        self.command = settings.mcp_server_command

    def _effective_command(self) -> str:
        return (self.command or "").strip()

    def _sdk(self):
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
            return ClientSession, StdioServerParameters, stdio_client, None
        except Exception as exc:
            return None, None, None, f"{type(exc).__name__}: {exc}"

    def status(self) -> dict:
        _, _, _, error = self._sdk()
        command_error = self._command_error()
        return {
            "available": error is None and bool(self._effective_command()) and command_error is None,
            "mode": "mcp", "requires_api_key": False,
            "sdk_installed": error is None, "server_configured": bool(self._effective_command()),
            "server_key": self.server_key(),
            "error": error or command_error or (None if self._effective_command() else "MCP_SERVER_COMMAND is not set"),
            "note": "Trusted admin command only. Discovered tools require approval and always execute through the gateway.",
        }

    def server_key(self) -> str:
        return hashlib.sha256(self._effective_command().encode("utf-8")).hexdigest()[:16]

    def _command_error(self) -> str | None:
        command = self._effective_command()
        if not command:
            return None
        if _SHELL_META.search(command):
            return "MCP_SERVER_COMMAND contains shell metacharacters and was rejected."
        allowed = tuple(x.strip() for x in settings.mcp_allowed_commands if x.strip())
        if allowed and command not in allowed:
            return "MCP_SERVER_COMMAND is not in MCP_ALLOWED_COMMANDS."
        try:
            parts = self._split(command)
        except ValueError as exc:
            return f"Invalid MCP command: {exc}"
        if not parts:
            return "MCP_SERVER_COMMAND is empty after parsing."
        return None

    @staticmethod
    def _split(command: str) -> list[str]:
        parts = shlex.split(command, posix=False)
        return [p[1:-1] if len(p) >= 2 and p[0] == p[-1] and p[0] in "\"'" else p for p in parts]

    def command_parts(self) -> list[str]:
        if self._command_error():
            raise RuntimeError(self._command_error() or "MCP command is not permitted.")
        return self._split(self._effective_command())

    async def list_tools(self) -> list[dict]:
        ClientSession, StdioServerParameters, stdio_client, error = self._sdk()
        if error:
            raise RuntimeError(f"MCP SDK unavailable: {error}")
        parts = self.command_parts()
        params = StdioServerParameters(command=parts[0], args=parts[1:])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listed = await session.list_tools()
                return [
                    {
                        "name": tool.name,
                        "description": tool.description or "",
                        "schema": getattr(tool, "inputSchema", None) or getattr(tool, "input_schema", None) or {"type": "object"},
                    }
                    for tool in listed.tools
                ]

    async def call_tool(self, name: str, args: dict) -> dict:
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", name):
            raise RuntimeError("Invalid MCP tool name.")
        ClientSession, StdioServerParameters, stdio_client, error = self._sdk()
        if error:
            raise RuntimeError(f"MCP SDK unavailable: {error}")
        parts = self.command_parts()
        params = StdioServerParameters(command=parts[0], args=parts[1:])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(name, args or {})
        content = getattr(result, "content", None) or []
        structured = getattr(result, "structuredContent", None)
        return {
            "tool": name,
            "structuredContent": structured,
            "content": [
                {"type": getattr(item, "type", "text"), "text": getattr(item, "text", "")[:8000]}
                for item in content[:20]
            ],
            "isError": bool(getattr(result, "isError", False)),
            "source": "mcp",
        }


mcp_adapter = MCPAdapter()
