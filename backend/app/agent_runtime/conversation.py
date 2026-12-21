"""Conversation memory helpers for the Agent Workspace.

Persisted assistant messages already carry their governed tool steps and
results. These helpers turn that persisted history into (a) planner context and
(b) grounded answers to follow-up questions such as "What was the customer's
ID?" — so a follow-up never depends on the model guessing or on a tool call.
"""
from __future__ import annotations

import re

FOLLOW_UP = re.compile(
    r"^\s*(?:and\s+|so\s+|then\s+)?(?:what|which|who|whose|when|where|how|why|"
    r"tell me|remind me|show me|give me|can you (?:tell|remind|confirm)|"
    r"do you remember|what about|what's|whats)\b",
    re.I,
)


def collect_tool_results(messages: list[dict]) -> list[dict]:
    """Return every successful tool result recorded in prior assistant turns."""
    results: list[dict] = []
    for message in messages or []:
        if message.get("role") != "assistant":
            continue
        for step in message.get("steps") or []:
            if not isinstance(step, dict):
                continue
            result = step.get("result")
            if not isinstance(result, dict) or not result:
                continue
            results.append({
                "tool": step.get("tool"),
                "arguments": step.get("arguments") or {},
                "decision": step.get("decision"),
                "request_id": step.get("request_id"),
                "execution_id": step.get("execution_id"),
                "approval_id": step.get("approval_id"),
                "result": result,
            })
    return results


def memory_context(messages: list[dict], limit: int = 12) -> list[dict]:
    """Compact tool-result memory handed to a live planner as context."""
    return [
        {
            "tool": item["tool"],
            "arguments": item["arguments"],
            "decision": item["decision"],
            "result": item["result"],
        }
        for item in collect_tool_results(messages)[-limit:]
    ]


def _customer_records(tool_results: list[dict]) -> list[dict]:
    records: list[dict] = []
    for item in tool_results:
        result = item.get("result") or {}
        if item.get("tool") == "get_customer_details" and result.get("customer_id"):
            # A "not found" lookup is not a customer fact. Never let an unknown
            # legacy ID (for example C-101) displace a real synthetic CRM record
            # in conversation memory.
            if result.get("found") is False or not result.get("name"):
                continue
            records.append({
                "customer_id": result.get("customer_id"), "name": result.get("name"),
                "email": result.get("email"), "phone": result.get("phone"),
                "region": result.get("region"), "tier": result.get("tier"),
                "credit_limit": result.get("credit_limit"), "status": result.get("status"),
                "found": result.get("found", True),
            })
        for match in result.get("matches") or []:
            if isinstance(match, dict) and match.get("customer_id"):
                records.append({
                    "customer_id": match.get("customer_id"), "name": match.get("name"),
                    "region": match.get("region"), "tier": match.get("tier"),
                    "status": match.get("status"), "found": True,
                })
    # De-duplicate, keeping the most recent richer record per customer ID.
    by_id: dict[str, dict] = {}
    for record in records:
        existing = by_id.get(record["customer_id"], {})
        merged = {**existing}
        for key, value in record.items():
            if value is not None:
                merged[key] = value
        by_id[record["customer_id"]] = merged
    return list(by_id.values())


def _last_transfer(tool_results: list[dict]) -> dict | None:
    for item in reversed(tool_results):
        result = item.get("result") or {}
        if item.get("tool") == "simulate_sandbox_transfer" and result.get("transfer_id"):
            return result
    return None


def _last_ticket(tool_results: list[dict]) -> dict | None:
    for item in reversed(tool_results):
        result = item.get("result") or {}
        if item.get("tool") == "get_ticket" and result.get("ticket_id"):
            return result
    return None


def is_follow_up(task: str) -> bool:
    text = (task or "").strip()
    if not text:
        return False
    if text.endswith("?") or FOLLOW_UP.match(text):
        return True
    return bool(re.search(r"\b(that|the previous|previous|earlier|above|same)\s+(customer|ticket|transfer|result|record)\b", text, re.I))


def follow_up_answer(task: str, messages: list[dict]) -> str | None:
    """Answer a follow-up question strictly from persisted tool results.

    Returns None when the message is not a follow-up or no stored result can
    answer it — the normal planner then handles the request.
    """
    if not is_follow_up(task):
        return None
    tool_results = collect_tool_results(messages)
    if not tool_results:
        return None
    low = (task or "").lower()
    customers = _customer_records(tool_results)
    # Prefer the richest grounded record (a detail lookup) over a bare search
    # match, so answers never depend on dictionary insertion order.
    detailed = [c for c in customers if c.get("email") or c.get("credit_limit") is not None]
    customer = (detailed or customers)[-1] if customers else None
    transfer = _last_transfer(tool_results)
    ticket = _last_ticket(tool_results)

    asks_customer_id = bool(re.search(r"\b(customer|client)\b.*\b(id|identifier|number|code)\b|\b(id|identifier)\b.*\b(customer|client)\b|\bwhich customer\b|\bwho (?:was|is) the customer\b|\bwhat was the customer'?s? (?:id|identifier)\b", low))
    asks_name = bool(re.search(r"\b(customer'?s? name|name of (?:the|that) customer|who (?:was|is) (?:the|that) customer)\b", low))
    asks_credit = bool(re.search(r"\bcredit limit\b", low))
    asks_email = bool(re.search(r"\b(e-?mail|contact)\b", low))
    asks_region = bool(re.search(r"\bregion\b|\bwhere\b", low))
    asks_tier = bool(re.search(r"\btier\b", low))
    asks_transfer = bool(re.search(r"\b(transfer|transaction|receipt|payment|sandbox)\b", low))
    asks_ticket = bool(re.search(r"\b(ticket|case)\b", low))
    asks_generic = bool(re.search(r"\b(result|outcome|details|record|that|it|they|them|their|his|her)\b", low)) and not asks_transfer and not asks_ticket

    if customer:
        if asks_customer_id:
            return f"The customer's ID is {customer['customer_id']} ({customer.get('name', 'unknown name')})."
        if asks_credit:
            if customer.get("credit_limit") is not None:
                return (
                    f"{customer.get('name', customer['customer_id'])} ({customer['customer_id']}) has a credit limit of "
                    f"INR {int(customer['credit_limit']):,}."
                )
            return (
                f"I have the customer {customer['customer_id']} ({customer.get('name')}) in context, "
                "but no credit-limit value was returned. Ask for the customer details to retrieve it."
            )
        if asks_email:
            if customer.get("email"):
                return f"The email on file for {customer.get('name', customer['customer_id'])} ({customer['customer_id']}) is {customer['email']}."
            return f"No email was returned for {customer['customer_id']}. Ask for the customer details to retrieve it."
        if asks_region and customer.get("region"):
            return f"{customer.get('name', customer['customer_id'])} ({customer['customer_id']}) is in {customer['region']}."
        if asks_tier and customer.get("tier"):
            return f"{customer.get('name', customer['customer_id'])} ({customer['customer_id']}) is on the {customer['tier']} tier."
        if asks_name:
            return f"The customer is {customer.get('name')} ({customer['customer_id']})."
        if asks_generic:
            parts = [f"Customer {customer['customer_id']} — {customer.get('name', 'unknown')}"]
            if customer.get("region"):
                parts.append(f"region {customer['region']}")
            if customer.get("tier"):
                parts.append(f"{customer['tier']} tier")
            if customer.get("credit_limit") is not None:
                parts.append(f"credit limit INR {int(customer['credit_limit']):,}")
            if customer.get("email"):
                parts.append(f"email {customer['email']}")
            return "From the previous tool result: " + ", ".join(parts) + "."
    if asks_transfer and transfer:
        return (
            f"The sandbox transfer {transfer.get('transfer_id')} posted {transfer.get('amount_display', '')} "
            f"from {transfer.get('from_account')} to {transfer.get('to_account')} "
            f"(receipt {transfer.get('receipt_id')}). {transfer.get('label', 'SANDBOX SIMULATION — NO REAL MONEY TRANSFERRED.')}"
        )
    if asks_ticket and ticket:
        return f"Ticket {ticket.get('ticket_id')} is {ticket.get('status')}: {ticket.get('subject', '')}."
    if is_follow_up(task) and not (asks_customer_id or asks_name or asks_credit or asks_email or asks_transfer or asks_ticket):
        # A generic question about the last action: summarize the most recent result.
        last = tool_results[-1]
        result = last.get("result") or {}
        facts = [f"{k}: {v}" for k, v in result.items() if isinstance(v, (str, int, float, bool))][:6]
        if facts:
            return f"From the previous {last.get('tool')} result — " + "; ".join(facts) + "."
    return None
