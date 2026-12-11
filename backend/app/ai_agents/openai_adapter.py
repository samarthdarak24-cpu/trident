"""Optional OpenAI Agents SDK adapter.

The SDK and an API key are both optional: the local demo never depends on them.
This adapter only proposes a tool call; AIGuard still decides and executes.
"""
from __future__ import annotations

import os


class OpenAIAgentAdapter:
    name = "openai-agents"

    def _sdk(self):
        try:
            from agents import Agent, Runner  # type: ignore

            return Agent, Runner, None
        except Exception as exc:
            return None, None, f"{type(exc).__name__}: {exc}"

    def status(self) -> dict:
        _, _, error = self._sdk()
        has_key = bool(os.getenv("OPENAI_API_KEY"))
        return {
            "available": error is None and has_key,
            "mode": "openai-agents", "requires_api_key": True,
            "sdk_installed": error is None, "api_key_present": has_key,
            "error": error if error else (None if has_key else "OPENAI_API_KEY is not set"),
            "note": "Optional model-driven proposer. The model proposes; the gateway authorizes. Not verified in this environment when the SDK is absent.",
        }

    async def propose(self, task: str, tools: list[dict]):
        Agent, Runner, error = self._sdk()
        if error:
            raise RuntimeError(f"OpenAI Agents SDK unavailable: {error}")
        if not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError("OPENAI_API_KEY is not set; the local scripted agent works without it.")
        from pydantic import BaseModel

        class ProposalOut(BaseModel):
            agent: str
            tool: str
            args: dict
            rationale: str

        catalogue = "\n".join(f"- {t['name']}: {t.get('description', '')} (required: {t.get('required_args', [])})" for t in tools)
        agent = Agent(
            name="AIGuardProposer",
            instructions=(
                "You propose exactly one protected tool call for the task. "
                "Never claim the call was executed: AIGuard will decide.\nAvailable tools:\n" + catalogue
            ),
            output_type=ProposalOut,
        )
        result = await Runner.run(agent, task)
        output = result.final_output
        from app.ai_agents.base import Proposal

        return Proposal(agent=output.agent, tool=output.tool, args=output.args, rationale=output.rationale, source="openai-agents")


openai_adapter = OpenAIAgentAdapter()
