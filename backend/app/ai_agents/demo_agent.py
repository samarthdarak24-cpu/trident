"""Local scripted agent: always works, needs no API key, and never executes tools
itself. It only proposes a call; the AIGuard gateway decides and executes."""
from __future__ import annotations

from app.ai_agents.base import Proposal

RULES = [
    (("export", "bulk", "download"), "OpsBot", "export_customer_records", {"scope": "all", "count": 500}, "The task asks for a bulk export."),
    (("credit", "limit", "finance"), "FinanceBot", "update_credit_limit", {"customer_id": "C-101", "new_limit": 5000}, "The task asks to change a credit limit."),
    (("delete", "remove user", "destructive"), "OpsBot", "delete_user", {"user_id": "U-22"}, "The task asks for a destructive delete."),
    (("ticket", "support", "read"), "SupportBot", "get_ticket", {"ticket_id": "T-1001"}, "The task asks for a support ticket read."),
    (("customer", "search", "lookup"), "SupportBot", "search_customer", {"query": "Acme"}, "The task asks to look up a customer."),
]


class DemoAgent:
    """Deterministic keyword router, explicitly not an LLM."""

    name = "scripted-demo"

    def status(self) -> dict:
        return {
            "available": True, "mode": "scripted", "requires_api_key": False,
            "note": "Deterministic keyword router. It proposes a tool call; it is not a language model and it never authorizes or executes anything.",
            "examples": ["read ticket T-1001", "search customer Acme", "bulk export customers", "change credit limit", "delete user U-22"],
        }

    def propose(self, task: str) -> Proposal | None:
        text = (task or "").lower()
        for keywords, agent, tool, args, rationale in RULES:
            if any(keyword in text for keyword in keywords):
                return Proposal(agent=agent, tool=tool, args=dict(args), rationale=rationale, source="scripted")
        return None


demo_agent = DemoAgent()
