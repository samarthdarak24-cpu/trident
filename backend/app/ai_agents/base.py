"""Agent proposal types shared by the scripted, OpenAI and MCP adapters."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Proposal:
    agent: str
    tool: str
    args: dict = field(default_factory=dict)
    rationale: str = ""
    source: str = "scripted"

    def to_dict(self) -> dict:
        return {
            "agent": self.agent, "tool": self.tool, "args": self.args,
            "rationale": self.rationale, "source": self.source,
        }
