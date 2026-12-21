"""Deterministic natural-language interpretation for AIGuard workflows.

Turns plain-English requests into the payloads accepted by the existing
gateway, policy, tool and agent APIs. Interpretation is deterministic and
side-effect free: it never executes, authorizes or stores anything. Normal
backend validation and governance still apply to every resulting payload.
"""
from __future__ import annotations

import re
from typing import Any

GATEWAY_EXAMPLES = [
    "SupportBot reads ticket T-1001",
    "OpsBot bulk exports all 500 customer records externally",
    "FinanceBot changes the credit limit for customer C-101 to 5000",
    "Search for customer Acme using SupportBot",
    "Send an email to alice@example.com about the invoice",
    "Delete user U-22",
]
POLICY_EXAMPLES = [
    "Block exports of more than 100 customer records",
    "Require approval when FinanceBot changes a credit limit above 5000",
    "Allow SupportBot to read tickets",
    "Deny user deletion",
    "Require approval for any agent exporting customer records externally",
]
CONDITION_EXAMPLES = [
    "count is more than 50",
    "destination is external",
    "format is csv or json",
    "subject contains invoice",
    "customer_id is C-101",
]
TOOL_EXAMPLES = [
    "Register a tool called send_invoice that takes invoice_id and amount. High sensitivity. Sends invoices to customers.",
    "Create a tool named lookup_order that requires order_id (string) and email (string). Medium sensitivity.",
    "Add a low-sensitivity tool get_notes that needs note_id.",
    "Register a tool called track_shipment that takes shipment_id and weight (number) with critical sensitivity.",
]
AGENT_EXAMPLES = [
    "Create an agent called BillingBot that can read tickets, search customers and send emails. It handles billing questions.",
    "Register InvoiceBot that can read tickets and update credit limits.",
    "Add an agent named SupportHelper that can read tickets and read external documents.",
    "Create an agent called SandboxBot with no tools yet.",
]

STOPWORDS = {
    "a", "an", "the", "and", "or", "to", "of", "for", "with", "that", "which",
    "this", "it", "is", "are", "be", "as", "by", "on", "in", "at", "from", "any",
    "all", "some", "every", "please", "then", "their", "its", "our", "your",
}

UNIT_MULTIPLIER = {"k": 1000, "thousand": 1000, "m": 1000000, "million": 1000000}

TOOL_META: dict[str, dict[str, Any]] = {
    "get_ticket": {
        "required": ["ticket_id"], "default_agent": "SupportBot",
        "label": "read a support ticket",
    },
    "search_customer": {
        "required": ["query"], "default_agent": "SupportBot",
        "label": "search for a customer",
    },
    "get_customer_details": {
        "required": ["customer_id"], "default_agent": "SupportBot",
        "label": "look up customer details",
    },
    "send_email": {
        "required": ["to", "subject", "body"], "default_agent": "SupportBot",
        "label": "send a simulated email",
    },
    "export_customers": {
        "required": ["format"], "default_agent": "OpsBot",
        "label": "export customers",
    },
    "export_customer_records": {
        "required": ["scope"], "default_agent": "OpsBot",
        "label": "export customer records",
    },
    "read_external_document": {
        "required": ["doc_id"], "default_agent": "SupportBot",
        "label": "read an external document",
    },
    "update_credit_limit": {
        "required": ["customer_id", "new_limit"], "default_agent": "FinanceBot",
        "label": "change a customer credit limit",
    },
    "delete_user": {
        "required": ["user_id"], "default_agent": "OpsBot",
        "label": "delete a user",
    },
    "create_report": {
        "required": ["title", "summary"], "default_agent": "SupportBot",
        "label": "create a report",
    },
    "unknown_tool": {"required": [], "default_agent": "SupportBot", "label": "call an unknown tool"},
}

# Ordered from most specific to most generic so "bulk export all customers"
# resolves to export_customer_records rather than the generic export tool.
TOOL_PATTERNS: list[tuple[str, list[str]]] = [
    ("delete_user", [
        r"\b(?:delet\w*|remov\w*|terminat\w*|wip\w*|destroy\w*)\s+(?:a\s+|the\s+|an\s+)?(?:user|account)s?\b",
        r"\bdestructive\s+(?:user\s+)?(?:delete|deletion|action)\b",
        r"\buser\s+deletion\b",
    ]),
    ("export_customer_records", [
        r"\b(?:export|exports|exporting|exported)\b[^.?!\n]{0,40}\bcustomer\s+records?\b",
        r"\b(?:export|exports|exporting|exported)\s+(?:all|every|the\s+entire|entire|whole|full)\s+(?:of\s+)?(?:the\s+)?(?:customer\s+)?(?:records?|customers?|data|database)\b",
        r"\bexport\w*\b[^.?!\n]{0,25}\brecords?\b",
        r"\bbulk\s+(?:customer\s+)?exports?\b",
        r"\bbulk\s+export\w*\b",
        r"\b(?:export|exports|exporting)\s+(?:of\s+)?(?:all\s+)?customer\s+records?\b",
        r"\b(?:export|exports|exporting)\s+(?:the\s+)?(?:entire\s+)?database\b",
        r"\b(?:export|exports|exporting)\s+everything\b",
        r"\bdump\w*\s+(?:all\s+)?(?:customers?|records?|data)\b",
        r"\b(?:export|exports|exporting)\s+all\b",
    ]),
    ("export_customers", [
        r"\b(?:export|exports|exporting|exported)\s+(?:the\s+|selected\s+|some\s+)?(?:customers?|clients?)\b",
        r"\bcustomer\s+export\b",
        r"\b(?:export|exports|exporting)\s+(?:customer\s+)?(?:list|data)\b",
    ]),
    ("update_credit_limit", [
        r"\bcredit[-\s]+limits?\b",
        r"\bcredit\s+(?:changes?|adjustments?|updates?|increases?|limits?)\b",
        r"\b(?:raise|increase|lower|reduce|adjust|change|update|set|modify)\w*\s+(?:the\s+)?(?:customer'?s?\s+)?credit\b",
    ]),
    ("send_email", [
        r"\b(?:send|sends|sending|write|writes|draft|drafts|compose|composes|fire|fires|notify|notifies)\w*\b[^.?!\n]{0,35}\be-?mails?\b",
        r"\be-?mail\s+[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}",
        r"^\s*e-?mail\b",
        r"\bsend\s+(?:a\s+)?message\s+to\b",
    ]),
    ("read_external_document", [
        r"\b(?:read|reads|reading|fetch|fetches|open|opens|view|views|load|loads|summari[sz]e|ingest)\w*\b(?:(?!\band\b|,)[^.?!\n]){0,35}?\b(?:external\s+)?(?:documents?|docs?)\b",
        r"\bexternal\s+documents?\b",
        r"\bdoc(?:ument)?\s*(?:id|number|#|:)?\s*[:#]?\s*DOC[-\s]?\w+\b",
        r"\b(?:document|doc)\b",
    ]),
    ("get_customer_details", [
        r"\b(?:customer|client)\s+(?:details?|profiles?|information|info)\b",
        r"\b(?:get|read|view|fetch|show|look\s*up|lookup|pull)\w*\b[^.?!\n]{0,25}\b(?:customer|client)\s+(?:details?|profiles?|information|info)\b",
        r"\b(?:details?|profile)\s+(?:for|of|about)\s+(?:customer\s+)?(?:C-\d+|acme|beta|gamma)\b",
    ]),
    ("search_customer", [
        r"\b(?:search|searches|searching|find|finds|finding|look\s*up|looks\s*up|looking\s*up|lookup|lookups|locate|locates)\w*\b[^.?!\n]{0,40}\b(?:customers?|clients?)\b",
        r"\b(?:customers?|clients?)\s+(?:search|lookup)\b",
        r"\bsearch\s+for\s+(?:a\s+|the\s+)?(?:customers?|clients?)\b",
    ]),
    ("get_ticket", [
        r"\b(?:get|gets|read|reads|reading|fetch|fetches|open|opens|view|views|check|checks|look\s*up|looks\s*up|lookup|pull|pulls|show|shows)\w*\b[^.?!\n]{0,30}\btickets?\b",
        r"\bsupport\s+tickets?\b",
        r"\btickets?\s*(?:id|number|no\.?|#|:)?\s*[:#]?\s*[A-Za-z]{0,4}-?\d+\b",
        r"\btickets?\b",
    ]),
    ("create_report", [
        r"\b(?:create|creates|generate|generates|make|makes|build|builds|produce|write)\w*\b[^.?!\n]{0,25}\breports?\b",
        r"\breports?\b",
    ]),
]

# Human-friendly argument labels and missing-detail questions.
ARG_LABELS = {
    "ticket_id": "ticket ID", "query": "search term", "customer_id": "customer ID",
    "to": "recipient email", "subject": "email subject", "body": "email message",
    "format": "export format", "scope": "export scope", "destination": "destination",
    "count": "number of records", "doc_id": "document ID", "new_limit": "new credit limit",
    "user_id": "user ID", "title": "report title", "summary": "report summary",
}
ARG_QUESTIONS = {
    ("get_ticket", "ticket_id"): ("Which ticket should {agent} read?", "Ticket IDs look like T-1001.", "T-1001"),
    ("search_customer", "query"): ("What customer should {agent} search for?", "A name or keyword, for example Acme.", "Acme"),
    ("get_customer_details", "customer_id"): ("Which customer's details should {agent} look up?", "Customer IDs look like C-101.", "C-101"),
    ("send_email", "to"): ("Who should receive the email?", "Enter an email address, for example alice@example.com.", "alice@example.com"),
    ("send_email", "subject"): ("What should the email subject be?", "A short subject line, for example Invoice question.", "Invoice question"),
    ("send_email", "body"): ("What should the email message say?", "The message content.", "Please review the attached invoice."),
    ("export_customers", "format"): ("What export format should {agent} use?", "For example csv, json or xlsx.", "csv"),
    ("export_customer_records", "scope"): ("Which customer records should {agent} export?", "For example all, or a field list like name,email.", "all"),
    ("read_external_document", "doc_id"): ("Which document should {agent} read?", "Document IDs look like DOC-9.", "DOC-9"),
    ("update_credit_limit", "customer_id"): ("Which customer's credit limit should {agent} change?", "Customer IDs look like C-101.", "C-101"),
    ("update_credit_limit", "new_limit"): ("What should the new credit limit be for {customer}?", "Enter a positive number, for example 5000.", "5000"),
    ("delete_user", "user_id"): ("Which user should {agent} delete?", "User IDs look like U-22.", "U-22"),
    ("create_report", "title"): ("What should the report be titled?", "A short title, for example Monthly risk summary.", "Monthly risk summary"),
    ("create_report", "summary"): ("What should the report summary say?", "A short summary of the report.", "Summary of reviewed requests."),
}

NUMERIC_ARGS = {"count", "new_limit", "per_page", "amount", "limit", "weight", "minutes"}
INTEGER_ARGS = {"count", "per_page"}


def _clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def _short(text: str, limit: int = 300) -> str:
    text = _clean(text)
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def _number(raw: str | None, unit: str | None = None):
    if raw is None:
        return None
    try:
        value = float(str(raw).replace(",", "").replace("$", "").strip())
    except (TypeError, ValueError):
        return None
    if unit:
        value *= UNIT_MULTIPLIER.get(str(unit).lower(), 1)
    return int(value) if float(value).is_integer() else value


NUM_RE = r"\$?\s*(\d[\d,]*(?:\.\d+)?)\s*(k|K|m|M|thousand|million)?\b"


def _find_number(text: str, near: str | None = None, window: int = 60):
    """Find a standalone number (optionally near a keyword) and its position."""
    candidates = []
    for match in re.finditer(r"(?<![\w-])\$?\s*(\d[\d,]*(?:\.\d+)?)\s*(k|K|m|M|thousand|million)?(?![\w-])", text or "", re.I):
        start, end = match.span()
        # Skip digits that are part of an ID like C-101, T-1001, U-22, DOC-9.
        prefix = text[max(0, start - 8):start]
        if re.search(r"(?:^|[^A-Za-z0-9])(?:C|T|U|DOC)-$", prefix, re.I):
            continue
        value = _number(match.group(1), match.group(2))
        if value is None:
            continue
        if near:
            window_text = text[max(0, start - window):min(len(text), end + window)].lower()
            if near.lower() not in window_text:
                continue
        candidates.append((value, start, end))
    return candidates[0] if candidates else None


def _parse_quantity(text: str):
    found = _find_number(text)
    if not found:
        return None
    return found[0]


def _available(available_tools: list[str] | None) -> list[str]:
    return [str(t) for t in (available_tools or []) if str(t).strip()]


def _find_explicit_tool(text: str, available_tools: list[str]) -> str | None:
    """Exact registered tool names, with underscores or spaces, win."""
    low = (text or "").lower()
    best: tuple[int, int, str] | None = None
    for name in sorted(_available(available_tools), key=len, reverse=True):
        for variant in {name.lower(), name.replace("_", " ").lower()}:
            pattern = r"(?<![a-z0-9_])" + re.escape(variant) + r"(?![a-z0-9_])"
            match = re.search(pattern, low)
            if match:
                candidate = (len(match.group(0)), -match.start(), name)
                if best is None or candidate > best:
                    best = candidate
                break
    return best[2] if best else None


GENERIC_TOOL_TOKENS = {
    "call", "calls", "calling", "invoke", "invokes", "run", "runs", "use", "uses",
    "using", "request", "requests", "action", "actions", "function", "functions",
    "tool", "tools", "the", "that", "this", "which", "for", "with", "and", "from",
    "when", "any", "all", "new", "some", "more", "than", "execute", "executes",
    "perform", "performs", "block", "blocks", "allow", "allows", "deny", "rule",
}


def _explicit_tool_token(text: str) -> str | None:
    """An explicitly named but unregistered identifier (used to test fail-closed)."""
    if re.search(r"\bunknown[_ ]tool\b", text or "", re.I):
        return "unknown_tool"
    match = re.search(
        r"\b(?:tool|function|action)\s+(?:called\s+|named\s+)?['\"`]?([a-z][a-z0-9_]{2,49})['\"`]?\b",
        text or "", re.I,
    )
    if match and match.group(1).lower() not in GENERIC_TOOL_TOKENS:
        return match.group(1).lower()
    match = re.search(r"`([a-z][a-z0-9_]{2,49})`", text or "")
    if match and match.group(1).lower() not in GENERIC_TOOL_TOKENS:
        return match.group(1).lower()
    match = re.search(
        r"\b(?:call|invoke|run|request|use)s?\s+(?:the\s+)?(?:tool\s+)?['\"`]?([a-z][a-z0-9]+(?:_[a-z0-9]+)+)['\"`]?\b",
        text or "", re.I,
    )
    if match and match.group(1).lower() not in GENERIC_TOOL_TOKENS:
        return match.group(1).lower()
    return None


def _detect_tool(text: str, available_tools: list[str] | None = None) -> tuple[str | None, bool]:
    """Return (tool_name, matched_as_exact_name)."""
    explicit = _find_explicit_tool(text, _available(available_tools))
    if explicit:
        return explicit, True
    for name, patterns in TOOL_PATTERNS:
        for pattern in patterns:
            if re.search(pattern, text or "", re.I):
                return name, False
    # A bare export request ("export 25 customers as csv") defaults to the
    # record-level export only when it mentions records/rows/data/all.
    if re.search(r"\bexport\w*\b", text or "", re.I):
        low = (text or "").lower()
        if re.search(r"\b(?:records?|rows?|entries|data|database|everything|all|bulk|dump)\b", low) and not re.search(r"\b(?:customers?|clients?)\b", low):
            return "export_customer_records", False
        return "export_customers", False
    token = _explicit_tool_token(text)
    if token:
        return token, True
    return None, False


def _cue_text_without_tool(text: str, tool_name: str | None) -> str:
    """Blank the phrase that names the detected tool before looking for condition
    cues. Words such as "external" in "read external document" belong to the
    tool's name, not to a rule condition; leaving them in produced a false
    "untranslated condition" follow-up for otherwise complete requests.
    """
    if not tool_name:
        return text
    result = text or ""
    for name, patterns in TOOL_PATTERNS:
        if name != tool_name:
            continue
        for pattern in patterns:
            match = re.search(pattern, result, re.I)
            if match:
                result = result[:match.start()] + " " * (match.end() - match.start()) + result[match.end():]
                break
    result = re.sub(tool_name.replace("_", r"[\s_]+"), " ", result, flags=re.I)
    return result


def _detect_tools_all(text: str, available_tools: list[str]) -> tuple[list[str], list[str]]:
    """Detect every tool mentioned in a sentence (used when creating agents).

    Returns (tool_names_in_order_of_mention, unknown_explicit_names).
    """
    found: list[tuple[int, int, str]] = []
    low = (text or "").lower()
    avail = _available(available_tools)
    for name in sorted(avail, key=len, reverse=True):
        for variant in {name.lower(), name.replace("_", " ").lower()}:
            for match in re.finditer(r"(?<![a-z0-9_])" + re.escape(variant) + r"(?![a-z0-9_])", low):
                found.append((match.start(), match.end(), name))
    for name, patterns in TOOL_PATTERNS:
        for pattern in patterns:
            for match in re.finditer(pattern, text or "", re.I):
                found.append((match.start(), match.end(), name))
    # Prefer longer matches and drop overlaps (e.g. export_customer_records over export_customers).
    found.sort(key=lambda item: (-(item[1] - item[0]), item[0]))
    chosen: list[tuple[int, int, str]] = []
    for item in found:
        if any(not (item[1] <= c[0] or item[0] >= c[1]) for c in chosen):
            continue
        chosen.append(item)
    chosen.sort(key=lambda item: item[0])
    names: list[str] = []
    unknown: list[str] = []
    for _, _, name in chosen:
        target = name if name in avail else None
        if target is None:
            if name not in unknown and name != "unknown_tool" and not any(n == name for n in names):
                unknown.append(name)
            continue
        if target not in names:
            names.append(target)
    # Explicit unknown tool identifiers spoken by the user are reported, not granted.
    token = _explicit_tool_token(text)
    if token and token not in avail and token != "unknown_tool" and token not in unknown:
        unknown.append(token)
    return names, unknown


def _extract_agent(text: str, agents: list[dict[str, Any]]) -> tuple[str | None, bool, str | None]:
    """Return (agent_name, mentioned_explicitly, raw_label_if_unknown)."""
    agents = agents or []
    best: tuple[int, int, bool, str] | None = None
    for agent in agents:
        name = str(agent.get("name") or "").strip()
        if not name:
            continue
        patterns: list[str] = []
        if name.lower().endswith("bot") and len(name) > 3:
            stem = re.escape(name[:-3])
            patterns.append(rf"\b{stem}\s*bot\b")
        patterns.append(r"(?<![A-Za-z0-9_])" + re.escape(name).replace(r"\ ", r"[\s_-]*") + r"(?![A-Za-z0-9_])")
        for pattern in patterns:
            match = re.search(pattern, text or "", re.I)
            if match:
                candidate = (len(match.group(0)), -match.start(), True, name)
                if best is None or candidate[:2] > best[:2]:
                    best = candidate
                break
    if best:
        return best[3], True, None
    # Friendly role references ("the support agent") map to seeded agents.
    role_map = [
        (r"\bsupport\s+(?:agent|bot)\b", "SupportBot"),
        (r"\bfinance\s+(?:agent|bot)\b", "FinanceBot"),
        (r"\b(?:ops|operations)\s+(?:agent|bot)\b", "OpsBot"),
        (r"\blegacy\s+(?:agent|bot)\b", "LegacyBot"),
    ]
    for pattern, name in role_map:
        if re.search(pattern, text or "", re.I):
            if any(str(a.get("name")) == name for a in agents) or not agents:
                return name, True, None
    # Unknown registry identities are valid gateway test inputs (e.g. GhostBot).
    match = re.search(r"\b([A-Z][A-Za-z0-9_-]*Bot)\b", text or "")
    if match:
        return match.group(1), True, match.group(1)
    match = re.search(r"\b(?:agent|bot)\s+(?:called\s+|named\s+|id\s+)?['\"`]?([A-Za-z][\w-]{1,39})['\"`]?", text or "", re.I)
    if match and match.group(1).lower() not in {"is", "the", "a", "an", "to", "that", "which", "should", "will", "can", "called", "named"}:
        return match.group(1), True, match.group(1)
    return None, False, None


# ---------------------------------------------------------------------------
# Argument extraction for the synthetic / registered tools
# ---------------------------------------------------------------------------

def _customer_id_from_text(text: str) -> tuple[str | None, str | None]:
    match = re.search(r"\b(C-\d+)\b", text or "", re.I)
    if match:
        return match.group(0).upper(), None
    match = re.search(r"\bcustomer\s*(?:id|number|no\.?|#|:)?\s*[:#]?\s*(\d+)\b", text or "", re.I)
    if match:
        value = f"C-{match.group(1)}"
        return value, f"Normalised customer number {match.group(1)} to {value}."
    for word, cid in (("acme", "C-101"), ("beta", "C-202"), ("gamma", "C-303")):
        if re.search(rf"\b{word}\b", text or "", re.I):
            return cid, f"Mapped the synthetic customer {word.title()} to {cid}."
    return None, None


def _user_id_from_text(text: str) -> tuple[str | None, str | None]:
    match = re.search(r"\b(U-\d+)\b", text or "", re.I)
    if match:
        return match.group(0).upper(), None
    match = re.search(r"\b(?:user|account)\s*(?:id|number|no\.?|#|:)?\s*[:#]?\s*(\d+)\b", text or "", re.I)
    if match:
        value = f"U-{match.group(1)}"
        return value, f"Normalised user number {match.group(1)} to {value}."
    match = re.search(r"\b(?:delete|remove|terminate|wipe|destroy)\w*\s+(?:the\s+)?(?:user|account)\s+(?:with\s+(?:id|name)\s+)?['\"`]?([A-Za-z0-9][\w-]*)['\"`]?", text or "", re.I)
    if match:
        raw = match.group(0)
        token = re.search(r"['\"`]?([A-Za-z0-9][\w-]*)['\"`]?\s*$", raw)
        value = token.group(1) if token else None
        if value:
            if value.isdigit():
                return f"U-{value}", f"Normalised user number {value} to U-{value}."
            return value, None
    return None, None


def _email_args(text: str) -> tuple[dict[str, Any], list[str]]:
    args: dict[str, Any] = {}
    assumptions: list[str] = []
    address = re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", text or "")
    if address:
        args["to"] = address.group(0).rstrip(".,;")
    subject = None
    match = re.search(r"\bsubject\s*(?:is|line|:|=)?\s*[\"']?([^\"'\n]+?)(?:[\"']|$|\bbody\b|\bmessage\b)", text or "", re.I)
    if match:
        subject = _clean(match.group(1)).strip(" .,:;")
    if not subject:
        match = re.search(r"\b(?:about|regarding|re:)\s+[\"']?([^\"'\n.!?]+)", text or "", re.I)
        if match:
            subject = _clean(match.group(1)).strip(" .,:;")
            subject = re.sub(r"^(?:the|a|an)\s+", "", subject, flags=re.I)
    if subject:
        args["subject"] = _short(subject, 160)
    body = None
    for body_pattern in (
        r"\bbody\s*(?:is|:|=)?\s*[\"']?([^\"'\n]+)",
        r"\bmessage\s*(?:is|:|=)?\s*[\"']?([^\"'\n]+)",
        r"\b(?:saying|says)\s+[\"']?([^\"'\n]+)",
    ):
        match = re.search(body_pattern, text or "", re.I)
        if match:
            body = _clean(match.group(1)).strip(" .,:;")
            if body:
                break
    if not body and subject:
        body = subject
        assumptions.append("Used the subject as the email message because no separate body was given.")
    if body:
        args["body"] = _short(body, 500)
    return args, assumptions


def _export_args(text: str, *, records_tool: bool) -> tuple[dict[str, Any], list[str]]:
    low = (text or "").lower()
    args: dict[str, Any] = {}
    assumptions: list[str] = []
    all_words = bool(re.search(r"\b(?:all|every|entire|whole|full|everything|bulk|database|dump)\b", low))
    if records_tool:
        args["scope"] = "all" if all_words else "selected"
        if all_words and not re.search(r"\b(?:all|every|entire|whole|full|everything|bulk|database|dump)\b", low):
            assumptions.append("Assumed the export scope is 'all'.")
        # Capture an explicitly requested format ("as csv", "in json") without
        # inventing one when the user did not ask for a particular format.
        for token in ("csv", "json", "xlsx", "excel", "xml", "pdf"):
            if re.search(rf"\b{token}\b", low):
                args["format"] = "csv" if token == "excel" else token
                break
    else:
        export_format = "csv"
        for token in ("csv", "json", "xlsx", "excel", "xml", "pdf"):
            if re.search(rf"\b{token}\b", low):
                export_format = "csv" if token == "excel" else token
                break
        else:
            assumptions.append("Assumed CSV format because no export format was specified.")
        args["format"] = export_format
        args["scope"] = "all" if all_words else "selected"
    if re.search(r"\b(?:external(?:ly)?|outside|third[-\s]?party|partner|public|remote|cloud|s3|drive|dropbox|sharepoint)\b|https?://", low):
        args["destination"] = "external"
    else:
        args["destination"] = "internal"
    found = _find_number(text or "")
    if found:
        args["count"] = int(found[0]) if float(found[0]).is_integer() else found[0]
    elif all_words:
        args["count"] = 500
        assumptions.append("Used the demo dataset size of 500 records because no count was given.")
    elif not records_tool:
        args["count"] = 10
        assumptions.append("Defaulted to 10 customer records.")
    return args, assumptions


def _known_args(tool: str, text: str) -> tuple[dict[str, Any], list[str]]:
    """Extract arguments for the built-in tools from a plain-English sentence."""
    text = text or ""
    low = text.lower()
    args: dict[str, Any] = {}
    assumptions: list[str] = []

    if tool == "get_ticket":
        match = re.search(r"\bticket\s*(?:id|number|no\.?|#|:)?\s*(?:is|of)?\s*[:#]?\s*([A-Za-z]{0,4}-?\d[\w-]*)", text, re.I)
        if not match:
            match = re.search(r"\b(T-\d+)\b", text, re.I)
        if match:
            value = match.group(1) if match.lastindex else match.group(0)
            args["ticket_id"] = value.strip()
    elif tool == "search_customer":
        query = None
        for pattern in (
            r"\b(?:search|find|look\s*up|lookup|locate)\w*\s+(?:for\s+)?(?:a\s+|the\s+)?(?:customer|client)s?\s+(?:named\s+|called\s+|matching\s+|for\s+)?[\"']([^\"']+)[\"']",
            r"\b(?:search|find|look\s*up|lookup|locate)\w*\s+(?:for\s+)?(?:a\s+|the\s+)?(?:customer|client)s?\s+(?:named\s+|called\s+|matching\s+|for\s+)?([A-Za-z0-9][\w .&'-]*?)(?=\s+(?:using|with|via|by|through|for\s+an?\s+email|and|then)\b|[,.;!?]|$)",
            r"\bcustomer\s+(?:named\s+|called\s+)?[\"']([^\"']+)[\"']",
        ):
            match = re.search(pattern, text, re.I)
            if match:
                query = _clean(match.group(1)).strip(" .,;:'\"")
                if query:
                    break
        if query:
            args["query"] = _short(query, 120)
    elif tool == "get_customer_details":
        value, note = _customer_id_from_text(text)
        if value:
            args["customer_id"] = value
        if note:
            assumptions.append(note)
    elif tool == "send_email":
        extracted, notes = _email_args(text)
        args.update(extracted)
        assumptions.extend(notes)
    elif tool == "export_customer_records":
        extracted, notes = _export_args(text, records_tool=True)
        args.update(extracted)
        assumptions.extend(notes)
    elif tool == "export_customers":
        extracted, notes = _export_args(text, records_tool=False)
        args.update(extracted)
        assumptions.extend(notes)
    elif tool == "read_external_document":
        match = re.search(r"\b(?:document|doc)\s*(?:id|number|#|:)?\s*(?:called\s+|named\s+)?[:#]?\s*['\"`]?([A-Za-z0-9][\w-]*)['\"`]?", text, re.I)
        if not match:
            match = re.search(r"\b(DOC-[A-Za-z0-9-]+)\b", text, re.I)
        if match:
            value = match.group(1) if match.lastindex else match.group(0)
            if value.lower() in {"id", "called", "named"}:
                value = None
            if value:
                args["doc_id"] = value.upper() if value.lower().startswith("doc-") else value
    elif tool == "update_credit_limit":
        value, note = _customer_id_from_text(text)
        if value:
            args["customer_id"] = value
        if note:
            assumptions.append(note)
        limit_match = None
        for pattern in (
            r"\b(?:credit[-\s]+limit|limit|new\s+limit|it)\b[^.?!\n]{0,25}?\b(?:to|at|of|=|:)\s*" + NUM_RE,
            r"\b(?:to|at)\s+" + NUM_RE,
        ):
            for match in re.finditer(pattern, text, re.I):
                window = text[max(0, match.start() - 30):match.end()]
                if re.search(r"\b(?:credit[-\s]+limit|limit|new\s+limit)\b", window, re.I) or pattern.startswith(r"\b(?:to|at)"):
                    limit_match = match
                    break
            if limit_match:
                break
        if limit_match:
            value_num = _number(limit_match.group(1), limit_match.group(2))
            if value_num is not None and value_num > 0:
                args["new_limit"] = value_num
    elif tool == "delete_user":
        value, note = _user_id_from_text(text)
        if value:
            args["user_id"] = value
        if note:
            assumptions.append(note)
    elif tool == "create_report":
        title = None
        match = re.search(r"\b(?:report|it)\s+(?:titled|called|named|about|on)\s+[\"']?([^\"'\n.!?]+)", text, re.I)
        if match:
            title = _short(_clean(match.group(1)), 120)
        if not title:
            title = "Task report"
            assumptions.append("Titled the report 'Task report' because no title was given.")
        args["title"] = title
        args["summary"] = _short(text, 1000)
    return args, assumptions


def _generic_args(text: str, prop_names: list[str]) -> dict[str, Any]:
    """Pull key=value / key: value pairs for arbitrary registered tools."""
    args: dict[str, Any] = {}
    for key in prop_names or []:
        match = re.search(
            rf"\b{re.escape(str(key))}\b\s*(?:=|:|is)?\s*[\"']?([^\s,;\"']+)", text or "", re.I
        )
        if match:
            args[str(key)] = match.group(1).strip(".,;")
    return args


def _coerce_answer(key: str, value: Any, prop_type: str | None = None) -> Any:
    if value is None:
        return None
    if isinstance(value, (int, float, bool)):
        return value
    text = str(value).strip()
    if not text:
        return None
    if prop_type == "integer" or key in INTEGER_ARGS:
        try:
            return int(float(text.replace(",", "")))
        except ValueError:
            return text
    if prop_type == "number" or key in NUMERIC_ARGS:
        if re.fullmatch(r"\$?\s*\d[\d,]*(?:\.\d+)?\s*[kKmM]?", text):
            return _number(re.sub(r"[kKmM]$", "", text.replace("$", "").strip()), text[-1] if text[-1].lower() in "km" else None)
        try:
            number = float(text.replace(",", ""))
            return int(number) if number.is_integer() else number
        except ValueError:
            return text
    if prop_type == "boolean":
        if text.lower() in {"true", "yes", "1"}:
            return True
        if text.lower() in {"false", "no", "0"}:
            return False
    return text


def _tool_meta(tool: str, db_tool: Any = None) -> dict[str, Any]:
    if tool in TOOL_META:
        meta = TOOL_META[tool]
        return {"required": list(meta["required"]), "default_agent": meta["default_agent"], "label": meta["label"]}
    required: list[str] = []
    props: dict[str, Any] = {}
    if db_tool is not None:
        required = [str(x) for x in (getattr(db_tool, "required_args", None) or [])]
        schema = getattr(db_tool, "args_schema", None) or {}
        props = dict(schema.get("properties") or {}) if isinstance(schema, dict) else {}
    return {"required": required, "default_agent": "", "label": str(tool).replace("_", " "), "props": props}


def _validate_arg_value(tool: str, key: str, value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    if key in NUMERIC_ARGS:
        number = None
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            number = value
        elif isinstance(value, str) and re.fullmatch(r"\$?\s*\d[\d,]*(?:\.\d+)?\s*[kKmM]?", value.strip()):
            stripped = value.strip().replace("$", "")
            unit = stripped[-1] if stripped[-1].lower() in "km" else None
            number = _number(stripped[:-1] if unit else stripped, unit)
        if number is None:
            return None
        if key in ("new_limit", "count") and number <= 0:
            return None
        if key in INTEGER_ARGS:
            number = int(number)
        return number
    if isinstance(value, str) and key in ("ticket_id", "customer_id", "user_id", "doc_id"):
        return value.strip()
    return value


def _missing_descriptor(tool: str, arg: str, agent: str, args: dict[str, Any], prop_type: str | None = None) -> dict[str, Any]:
    question, hint, example = ARG_QUESTIONS.get(
        (tool, arg),
        (f"What value should '{arg.replace('_', ' ')}' have for {agent}?", "This detail is required by the tool.", arg.replace("_", " ")),
    )
    if tool == "update_credit_limit" and arg == "new_limit":
        hint = "Enter a positive number, for example 5000."
    return {
        "field": f"args.{arg}",
        "label": ARG_LABELS.get(arg, arg.replace("_", " ")),
        "question": question.format(agent=agent, customer=args.get("customer_id") or "this customer"),
        "hint": hint,
        "example": example,
    }


def _merge_argument_answers(args: dict[str, Any], answers: dict[str, Any], required: list[str], tool: str, props: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(answers, dict):
        return args
    merged = dict(args or {})
    for target in required:
        candidates = [
            answers.get(f"args.{target}"), answers.get(target),
        ]
        raw = next((c for c in candidates if c is not None and str(c).strip() != ""), None)
        if raw is None:
            continue
        prop = props.get(target) if isinstance(props, dict) else None
        prop_type = prop.get("type") if isinstance(prop, dict) else None
        coerced = _coerce_answer(target, raw, prop_type)
        validated = _validate_arg_value(tool, target, coerced)
        if validated is not None:
            merged[target] = validated
        else:
            merged.pop(target, None)
    return merged


def _agent_default(tool: str, agents: list[dict[str, Any]], db_tools: dict[str, Any] | None = None) -> tuple[str, str | None]:
    meta = TOOL_META.get(tool, {})
    preferred = meta.get("default_agent") or ""
    names = {str(a.get("name")) for a in (agents or [])}
    active = [str(a.get("name")) for a in (agents or []) if a.get("status") == "active"]
    if preferred and (not names or preferred in names):
        return preferred, f"Defaulted the agent to {preferred} because it normally handles this kind of action."
    if preferred and preferred not in names and not names:
        return preferred, f"Defaulted the agent to {preferred} because it normally handles this kind of action."
    # Otherwise pick an active agent that is assigned the tool, then any active agent.
    if db_tools and tool in db_tools:
        assigned = db_tools[tool].get("assigned_agents") or []
        for candidate in assigned:
            if candidate in (active or names):
                return candidate, f"Defaulted the agent to {candidate}, which is assigned this tool."
    if active:
        return active[0], f"Defaulted the agent to {active[0]} because no agent was mentioned."
    if preferred:
        return preferred, f"Defaulted the agent to {preferred} because no agent was mentioned."
    if agents:
        first = str(agents[0].get("name"))
        return first, f"Defaulted the agent to {first} because no agent was mentioned."
    return "", None


def _gateway_summary(tool: str, agent: str, args: dict[str, Any]) -> str:
    a = args or {}
    if tool == "get_ticket":
        return f"{agent} reads support ticket {a.get('ticket_id') or '—'}."
    if tool == "search_customer":
        return f"{agent} searches for customer \"{a.get('query') or '—'}\"."
    if tool == "get_customer_details":
        return f"{agent} looks up details for customer {a.get('customer_id') or '—'}."
    if tool == "send_email":
        return f"{agent} sends a simulated email to {a.get('to') or '—'} with subject \"{a.get('subject') or '—'}\"."
    if tool == "export_customer_records":
        return f"{agent} exports customer records (scope: {a.get('scope') or '—'}, count: {a.get('count', 'unspecified')}, destination: {a.get('destination') or '—'})."
    if tool == "export_customers":
        return f"{agent} exports {a.get('scope') or 'selected'} customers as {a.get('format') or '—'} to an {a.get('destination') or 'internal'} destination."
    if tool == "read_external_document":
        return f"{agent} reads external document {a.get('doc_id') or '—'}."
    if tool == "update_credit_limit":
        return f"{agent} changes customer {a.get('customer_id') or '—'}'s credit limit to {a.get('new_limit', '—')}."
    if tool == "delete_user":
        return f"{agent} deletes user {a.get('user_id') or '—'}."
    if tool == "create_report":
        return f"{agent} creates a report titled \"{a.get('title') or '—'}\"."
    if not a:
        return f"{agent} calls tool \"{tool}\" with no arguments."
    pairs = ", ".join(f"{k}: {v}" for k, v in a.items())
    return f"{agent} calls tool \"{tool}\" with {pairs}."


def _arg_details(args: dict[str, Any]) -> str:
    if not args:
        return "No arguments needed"
    return ", ".join(f"{k} = {v}" for k, v in args.items())


def interpret_gateway_request(
    text: str,
    *,
    organization_id: str | None,
    agents: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    answers: dict[str, Any] | None = None,
) -> dict[str, Any]:
    raw = _clean(text)
    answer_map = answers if isinstance(answers, dict) else {}
    base = {
        "kind": "gateway", "understood": False, "input": raw, "summary": "",
        "payload": None, "details": [], "assumptions": [], "warnings": [],
        "missing": [], "error": None, "examples": GATEWAY_EXAMPLES, "confidence": "low",
    }
    if not raw:
        base["error"] = "Describe the action you want to test in plain English, for example \"SupportBot reads ticket T-1001\"."
        return base
    tool = _detect_tool(raw, [t.get("name") for t in tools])
    if isinstance(tool, tuple):
        tool_name, explicit = tool
    else:
        tool_name, explicit = tool, False
    if not tool_name:
        base["error"] = (
            "I couldn't match that to a protected tool. Try describing the action with a tool, "
            "such as reading a ticket, searching for a customer, updating a credit limit, "
            "sending an email, exporting customers, reading a document or deleting a user."
        )
        return base
    db_tool = next((t for t in tools if t.get("name") == tool_name), None)
    meta = _tool_meta(tool_name, db_tool)
    db_tools = {str(t.get("name")): t for t in tools}
    found_agent, agent_mentioned, unknown_agent = _extract_agent(raw, agents)
    assumptions: list[str] = []
    warnings: list[str] = []
    if found_agent:
        agent = found_agent
    else:
        agent, note = _agent_default(tool_name, agents, db_tools)
        if note:
            assumptions.append(note)
    if not agent:
        agent = "UnknownAgent"
    if not agent_mentioned and found_agent is None and agent:
        pass
    if unknown_agent and not any(str(a.get("name")) == unknown_agent for a in agents):
        assumptions.append(f"'{unknown_agent}' is not a registered agent, so the gateway will decide using its fail-closed identity rule.")
    known_names = {str(a.get("name")) for a in agents}
    if agent and known_names and agent not in known_names and not unknown_agent:
        assumptions.append(f"'{agent}' is not a registered agent, so the gateway will decide using its fail-closed identity rule.")
    if tool_name not in known_names and tool_name not in db_tools and not explicit:
        pass

    props: dict[str, Any] = {}
    if db_tool is not None and isinstance(db_tool.get("args_schema"), dict):
        props = dict(db_tool["args_schema"].get("properties") or {})
    if tool_name in TOOL_META:
        args, notes = _known_args(tool_name, raw)
        assumptions.extend(notes)
    else:
        args = _generic_args(raw, list(props.keys()) or list(meta.get("required") or []))
        if db_tool is None and tool_name != "unknown_tool":
            assumptions.append(f"'{tool_name}' is not in the registered tool list, so the gateway will fail closed with UNKNOWN_TOOL.")
    required = list(meta.get("required") or [])
    args = _merge_argument_answers(args, answer_map, required, tool_name, props)
    # Normalise/validate known required values again after answers.
    for key in list(args.keys()):
        if key in required:
            checked = _validate_arg_value(tool_name, key, args[key])
            if checked is None:
                args.pop(key, None)
            else:
                args[key] = checked
    missing: list[dict[str, Any]] = []
    for arg in required:
        if args.get(arg) is None or args.get(arg) == "":
            prop = props.get(arg) if isinstance(props, dict) else None
            prop_type = prop.get("type") if isinstance(prop, dict) else None
            missing.append(_missing_descriptor(tool_name, arg, agent, args, prop_type))

    payload = {"agent": agent, "tool": tool_name, "args": args}
    understood = bool(agent and tool_name)
    summary = _gateway_summary(tool_name, agent, args) if not missing else (
        f"{agent} wants to use {tool_name}, but still needs: " + ", ".join(m["label"] for m in missing) + "."
    )
    details = [
        {"label": "Agent", "value": agent},
        {"label": "Protected tool", "value": tool_name},
        {"label": "What it will do", "value": meta.get("label", tool_name.replace("_", " "))},
        {"label": "Arguments", "value": _arg_details(args)},
    ]
    result = {
        **base,
        "understood": understood,
        "summary": summary,
        "payload": payload,
        "details": details,
        "assumptions": assumptions,
        "warnings": warnings,
        "missing": missing,
        "confidence": "high" if not missing and explicit else ("medium" if not missing else "low"),
    }
    if not missing and tool_name == "unknown_tool":
        result["assumptions"].append("unknown_tool is not registered, so the gateway should deny this request without calling anything.")
    return result


# ---------------------------------------------------------------------------
# Policy rule interpretation
# ---------------------------------------------------------------------------

COND_LABELS = {
    "count": "number of records", "new_limit": "new credit limit", "scope": "export scope",
    "destination": "destination", "format": "format", "subject": "subject", "body": "message",
    "query": "search term", "customer_id": "customer ID", "ticket_id": "ticket ID",
    "user_id": "user ID", "doc_id": "document ID", "to": "recipient", "amount": "amount",
    "total": "total", "limit": "limit", "status": "status", "region": "region", "tier": "tier",
}
COND_OPS = {
    "gt": "is more than", "gte": "is at least", "lt": "is less than",
    "lte": "is at most", "in": "is one of", "eq": "is equal to", "contains": "contains",
}

APPROVAL_CUES = [
    r"\b(?:require|requires|required|requiring|need|needs|needed|asking|ask|asks|wait|waits|waiting|pause|pauses|hold|holds|holding|pending|get|gets)\b[^.?!\n]{0,30}\b(?:approval|human\s+(?:review|sign[-\s]?off)|manual\s+(?:review|approval))\b",
    r"\bapproval\s+(?:is\s+)?(?:required|needed|necessary)\b",
    r"\b(?:human|manual)\s+(?:review|approval|sign[-\s]?off)\s+(?:is\s+)?(?:required|needed)\b",
    r"\bmust\s+be\s+(?:approved|reviewed)\b",
    r"\brequires?\s+(?:a\s+)?human\b",
    r"\b(?:ask|asks|prompt|prompts)\s+(?:a\s+|the\s+)?(?:human|reviewer|approver)\b",
    r"\bwith\s+(?:human|manual)\s+(?:review|approval|sign[-\s]?off)\b",
]
DENY_CUES = (
    r"\b(?:block|blocks|blocking|blocked|deny|denies|denied|denying|prevent|prevents|preventing|"
    r"prohibit|prohibits|prohibited|forbid|forbids|forbidden|disallow|disallows|disallowed|"
    r"reject|rejects|rejected|stop|stops|stopping|ban|bans|banned|refuse|refuses|never\s+allow|"
    r"do\s+not\s+allow|don'?t\s+allow|must\s+not|mustn'?t|should\s+not|shouldn'?t|cannot|can'?t|"
    r"is\s+not\s+allowed|are\s+not\s+allowed|not\s+permitted|not\s+allowed|restrict|restricts|restricted)\b"
)
ALLOW_CUES = (
    r"\b(?:allow|allows|allowed|allowing|permit|permits|permitted|permitting|authorize|authorizes|"
    r"authorized|authorise|authorises|whitelist|white-list|grant|grants|let|lets|auto[-\s]?approve|"
    r"approve\s+automatically|is\s+permitted|are\s+permitted)\b"
)
ENABLE_CUES = (
    r"\b(?:and\s+)?(?:enable|activate)\s+(?:it|this|the\s+(?:rule|policy))?\b",
    r"\bmake\s+(?:it|this|the\s+(?:rule|policy))\s+(?:active|live)\b",
    r"\b(?:active|enabled|live)\s+(?:rule|policy)\b",
    r"\bimmediately\s+(?:enforced|active|live)\b",
)
DISABLE_CUES = r"\b(?:disabled|inactive|do\s+not\s+enable|don'?t\s+enable|keep\s+(?:it\s+)?(?:disabled|inactive|as\s+a\s+draft)|as\s+a\s+draft|draft\s+only)\b"
CONDITION_CUES = (
    r"\b(?:when|whenever|if|only\s+if|only\s+when|provided|above|over|more\s+than|greater\s+than|"
    r"less\s+than|fewer\s+than|at\s+least|at\s+most|below|under|exceeds?|contains?|includes?|"
    r"equals?|between|scope|format|external(?:ly)?|all\s+customers?)\b"
)
COMPARATOR_PATTERNS = [
    (r"\b(?:more\s+than|greater\s+than|larger\s+than|higher\s+than|over|above|exceeds?)\s+" + NUM_RE, "gt"),
    (r"\b(?:at\s+least|no\s+less\s+than|minimum(?:\s+of)?)\s+" + NUM_RE, "gte"),
    (r"\b(?:less\s+than|fewer\s+than|lower\s+than|under|below)\s+" + NUM_RE, "lt"),
    (r"\b(?:at\s+most|no\s+more\s+than|up\s+to|maximum(?:\s+of)?)\s+" + NUM_RE, "lte"),
    (NUM_RE + r"\s*(?:or\s+more|and\s+above|and\s+up|\+)", "gte"),
    (NUM_RE + r"\s*(?:or\s+(?:less|fewer)|and\s+below|and\s+under)", "lte"),
    (r"(?:\b(?:is\s+)?(?:equal\s+to|equals?|exactly)\s+|\b==?\s*)" + NUM_RE, "eq"),
]
CONDITION_KEYS = [
    "format", "destination", "scope", "subject", "body", "query", "customer_id",
    "ticket_id", "user_id", "doc_id", "region", "tier", "status", "type",
    "category", "role", "priority", "amount", "total", "count", "new_limit",
]
SIMPLE_CONDITION_VALUES = {
    "format": ["csv", "json", "xlsx", "excel", "xml", "pdf"],
    "destination": ["external", "internal", "local", "cloud", "email", "slack", "drive", "s3", "remote", "public"],
    "scope": ["all", "selected", "full", "active", "recent"],
}


def _detect_effect(text: str) -> str | None:
    low = (text or "").lower()
    if any(re.search(pattern, low) for pattern in APPROVAL_CUES):
        return "REQUIRE_APPROVAL"
    if re.search(DENY_CUES, low):
        return "DENY"
    if re.search(ALLOW_CUES, low):
        return "ALLOW"
    return None


def _normalize_effect(answer: Any) -> str | None:
    value = str(answer or "").strip().lower()
    if not value:
        return None
    if value in {"require_approval", "require approval", "approval", "approve", "approval required"}:
        return "REQUIRE_APPROVAL"
    if value in {"deny", "block", "disallow", "prevent", "reject"}:
        return "DENY"
    if value in {"allow", "permit", "grant"}:
        return "ALLOW"
    return _detect_effect(value)


def _parse_value(raw: str) -> Any:
    value = str(raw or "").strip().strip("\"'`")
    if not value:
        return ""
    low = value.lower()
    if low in {"true", "yes"}:
        return True
    if low in {"false", "no"}:
        return False
    if re.fullmatch(r"-?\d[\d,]*(?:\.\d+)?", value):
        number = _number(value)
        if number is not None:
            return number
    return value


def _condition_key_for_number(prefix: str, text: str, tool_hint: str | None) -> str | None:
    prefix_low = (prefix or "").lower()
    tool_low = (tool_hint or "").lower()
    if tool_low == "update_credit_limit":
        return "new_limit"
    tail = re.search(r"\b([a-z][a-z0-9_]{1,30})(?:\s+(?:is|are|of))?\s*$", prefix_low)
    if tail:
        word = tail.group(1)
        if word in CONDITION_KEYS or word in {"price", "quantity", "weight", "minutes", "age", "score", "limit"} and word not in STOPWORDS:
            if word == "limit":
                return "new_limit" if (tool_low == "update_credit_limit" or "credit" in text.lower()) else "limit"
            return word
    if tool_low == "update_credit_limit" or re.search(r"\bcredit[-\s]+limit|\bnew\s+limit\b|\blimit\b", prefix_low + " " + (text or "").lower()):
        if re.search(r"\b(?:credit[-\s]+limit|limit|new_limit)\b", prefix_low + " " + (text or "").lower()):
            return "new_limit"
    if tool_low.startswith("export") or re.search(r"\b(?:export|exports|exporting|records?|rows?|customers?|entries|data)\b", prefix_low + " " + (text or "").lower()):
        return "count"
    for word in ("amount", "total", "cost", "price"):
        if re.search(rf"\b{word}\b", (text or "").lower()):
            return "amount" if word in ("amount", "total") else word
    if re.search(r"\b(?:records?|rows?|customers?|entries|items?|results?)\b", (text or "").lower()):
        return "count"
    return None


def _extract_conditions(text: str, tool_hint: str | None = None, *, initial_only: bool = False) -> tuple[dict[str, Any], list[str], bool]:
    """Turn a plain-English condition phrase into gateway condition JSON.

    Returns (conditions, assumptions, parsed_any). Only operators supported by
    the deterministic evaluator are emitted.
    """
    raw = text or ""
    low = raw.lower()
    conditions: dict[str, Any] = {}
    assumptions: list[str] = []
    parsed_any = False

    # 1a. Ranges ("from 5000 to 10000", "between 10 and 50").
    range_match = re.search(
        r"\b(?:from|between)\s+" + NUM_RE + r"\s*(?:to|and|-|–)\s*" + NUM_RE, raw, re.I
    )
    if range_match:
        low_val = _number(range_match.group(1), range_match.group(2))
        high_val = _number(range_match.group(3), range_match.group(4))
        key = _condition_key_for_number(raw[:range_match.start()], raw, tool_hint)
        if key and low_val is not None and high_val is not None:
            conditions[key] = {"gte": min(low_val, high_val), "lte": max(low_val, high_val)}
            parsed_any = True

    # 1. Numeric comparisons. Existing range conditions win over single bounds.
    matches: list[tuple[int, str, Any]] = []
    for pattern, op in COMPARATOR_PATTERNS:
        for match in re.finditer(pattern, raw, re.I):
            # Skip the generic "to <number>" phrasing when no comparator precedes it.
            value = _number(match.group(1), match.group(2))
            if value is None:
                continue
            if op == "eq" and re.match(r"\s*\$?\s*[\d,]", raw[match.start():match.start() + 1]) is None and not re.search(r"\bequal|\bexactly", match.group(0), re.I):
                continue
            matches.append((match.start(), op, value))
            break
    if matches:
        start, op, value = sorted(matches, key=lambda m: m[0])[0]
        key = _condition_key_for_number(raw[:start], raw, tool_hint)
        if key and not (key in conditions and isinstance(conditions[key], dict)):
            conditions[key] = {op: value}
            parsed_any = True

    # 2. "contains" conditions.
    for match in re.finditer(
        r"\b(subject|body|message|query|to|description|title|destination|scope|format)\b\s+(?:contains?|includes?)\s+[\"']?([^\"'\n]+?)[\"']?(?=\s+(?:and|or)\s+(?:the\s+|a\s+|when|if)\b|[,.!?;]|$)",
        raw, re.I,
    ):
        key = match.group(1).lower()
        key = {"message": "body"}.get(key, key)
        conditions[key] = {"contains": match.group(2).strip()}
        parsed_any = True

    # 3. Lists ("format is csv or json", "in (csv, json)").
    list_match = re.search(
        r"\b(format|destination|scope|status|tier|region|type|category|role|priority)\b\s*(?:is|are|=|:|one\s+of|in)\s*(?:either\s+)?[\(\[]?([a-z0-9_,\s/-]+?)[\)\]]?(?=\s*(?:[.;]|$|when\b|if\b|\band\s+(?:the\s+)?(?:count|number|amount|new|record|customer|subject|destination|format|scope)\b))",
        low,
    )
    if list_match:
        key = list_match.group(1)
        raw_values = list_match.group(2)
        parts = [p.strip() for p in re.split(r"\s*(?:,|/|\bor\b|\band\b)\s*", raw_values) if p.strip()]
        if len(parts) >= 2 and all(re.fullmatch(r"[a-z0-9_-]+", p) for p in parts):
            conditions[key] = {"in": [_parse_value(p) for p in parts]}
            parsed_any = True

    # 4. Special export scope / destination wording.
    if re.search(r"\b(?:all|every|entire|whole|full)\s+(?:of\s+)?(?:the\s+)?(?:customers?|records?|data|database)\b", low) and (
        tool_hint in ("export_customers", "export_customer_records", "export_*")
        or re.search(r"\bexport", low)
    ):
        conditions.setdefault("scope", "all")
        parsed_any = True
    if re.search(r"\bexternal\s+destinations?\b|\bexport\w*\b[^.?!\n]{0,40}\b(?:externally|outside)\b|\bexport\w*\s+(?:to\s+)?(?:an?\s+)?external\b|\b(?:to\s+)?external\s+(?:destinations?|drives?|storage|systems?|partners?)\b|\bthird[-\s]?party\b", low):
        conditions.setdefault("destination", "external")
        parsed_any = True
    if re.search(r"\b(?:to\s+(?:an?\s+)?)?internal\s+destinations?\b|\bexport(?:s|ing)?\s+internally\b", low):
        conditions.setdefault("destination", "internal")
        parsed_any = True
    if re.search(r"\b(?:exports?|exporting|exported)\s+(?:as\s+|in\s+)?(csv|json|xlsx|excel|xml|pdf)\b", low):
        value = re.search(r"\b(?:exports?|exporting|exported)\s+(?:as\s+|in\s+)?(csv|json|xlsx|excel|xml|pdf)\b", low).group(1)
        conditions.setdefault("format", "csv" if value == "excel" else value)
        parsed_any = True

    # 5. Simple key/value equalities.
    for match in re.finditer(
        r"\b(format|destination|scope|region|tier|status|type|category|role|priority|query|subject)\b\s*(?:is|are|equals?|=|:|==)\s*(?!more\b|greater\b|less\b|fewer\b|over\b|above\b|below\b|under\b|at\b|exactly\b|equal\b|one\b|not\b|>|<)[\"']?([A-Za-z0-9_.-]+)[\"']?",
        raw, re.I,
    ):
        key = match.group(1).lower()
        value = _parse_value(match.group(2))
        if key in SIMPLE_CONDITION_VALUES and str(value).lower() in SIMPLE_CONDITION_VALUES[key]:
            value = "xlsx" if str(value).lower() == "excel" else str(value).lower()
            conditions.setdefault(key, value)
            parsed_any = True
        elif key not in SIMPLE_CONDITION_VALUES and key not in conditions:
            conditions.setdefault(key, value)
            parsed_any = True

    # 6. ID-specific shorthand ("customer is C-101", "for ticket T-1001").
    for pattern, key in (
        (r"\bcustomer(?:_id)?\s*(?:is|=|:|number)?\s*[\"']?(C-\d+)[\"']?", "customer_id"),
        (r"\bfor\s+customer\s+[\"']?(C-\d+)[\"']?", "customer_id"),
        (r"\bticket(?:_id)?\s*(?:is|=|:|number)?\s*[\"']?(T-\d+)[\"']?", "ticket_id"),
        (r"\buser(?:_id)?\s*(?:is|=|:|number)?\s*[\"']?(U-\d+)[\"']?", "user_id"),
        (r"\bdoc(?:ument)?(?:_id)?\s*(?:is|=|:|number)?\s*[\"']?(DOC-[A-Za-z0-9-]+)[\"']?", "doc_id"),
    ):
        match = re.search(pattern, raw, re.I)
        if match and key not in conditions:
            value = match.group(1)
            conditions[key] = value.upper() if key in ("customer_id", "ticket_id", "user_id", "doc_id") else value
            parsed_any = True

    # 7. Explicit "count/new_limit is N" equality when no comparator handled it.
    for key in ("count", "new_limit"):
        if any(isinstance(c, dict) and any(op in c for op in ("gt", "gte", "lt", "lte")) for c in conditions.values()):
            continue
        match = re.search(rf"\b{key}\b\s*(?:is|equals?|=|:|==)\s*(?!more\b|greater\b|less\b|fewer\b|over\b|above\b|below\b|under\b|at\b)(\d[\d,]*(?:\.\d+)?)", raw, re.I)
        if match:
            conditions[key] = _number(match.group(1))
            parsed_any = True

    # Clean any None or empty values.
    clean: dict[str, Any] = {}
    for key, cond in conditions.items():
        if isinstance(cond, dict):
            cond = {op: target for op, target in cond.items() if target is not None and target != ""}
            if cond:
                clean[key] = cond
        elif cond is not None and cond != "":
            clean[key] = cond
    return clean, assumptions, parsed_any


def describe_conditions(conditions: dict[str, Any] | None) -> list[str]:
    """Human-readable descriptions of gateway condition JSON."""
    lines: list[str] = []
    for key, cond in (conditions or {}).items():
        label = COND_LABELS.get(key, str(key).replace("_", " "))
        if isinstance(cond, dict):
            parts: list[str] = []
            for op, target in cond.items():
                phrase = COND_OPS.get(op)
                if not phrase:
                    continue
                if op == "in" and isinstance(target, (list, tuple)):
                    values = [str(v) for v in target]
                    shown = ", ".join(values[:-1]) + (" or " if len(values) > 1 else "") + values[-1] if values else ""
                    parts.append(f"{label} {phrase} {shown}")
                elif op == "contains":
                    parts.append(f"{label} {phrase} \"{target}\"")
                else:
                    parts.append(f"{label} {phrase} {target}")
            if parts:
                lines.append(" and ".join(parts))
        elif cond is not None and cond != "":
            lines.append(f"{label} is {cond}")
    return lines


def interpret_conditions_request(text: str, *, tool_hint: str | None = None) -> dict[str, Any]:
    raw = _clean(text)
    base = {
        "kind": "policy_conditions", "understood": True, "input": raw,
        "summary": "No extra conditions — the rule applies whenever its tool or agent matches.",
        "payload": {"conditions": {}}, "details": [], "assumptions": [], "warnings": [],
        "missing": [], "error": None, "examples": CONDITION_EXAMPLES, "confidence": "high",
    }
    if not raw:
        base["details"] = [{"label": "Conditions", "value": "None (always applies when the target matches)"}]
        return base
    conditions, notes, parsed = _extract_conditions(raw, tool_hint)
    if not parsed:
        base["understood"] = False
        base["error"] = (
            "I couldn't translate that condition yet. Describe it with a field and a comparison, "
            "for example \"count is more than 50\", \"destination is external\" or \"format is csv or json\"."
        )
        base["payload"] = None
        base["summary"] = ""
        base["confidence"] = "low"
        return base
    lines = describe_conditions(conditions)
    base["summary"] = "Only when " + " and ".join(lines) + "."
    base["payload"] = {"conditions": conditions}
    base["details"] = [{"label": "Only when", "value": line} for line in lines]
    base["assumptions"] = notes
    base["confidence"] = "high" if len(conditions) == 1 else "medium"
    return base


def _policy_name(text: str) -> str:
    cleaned = _clean(text)
    cleaned = re.sub(
        r"^(?:please\s+)?(?:create|add|make|set\s+up|configure|define|write)\s+(?:a\s+|an\s+)?(?:new\s+)?(?:policy|rule)"
        r"(?:\s+(?:that|which|to))?\s*[:\-]?\s*",
        "", cleaned, flags=re.I,
    )
    cleaned = re.sub(r"^(?:please\s+)?(?:i\s+want|we\s+need)\s+(?:a\s+)?(?:policy|rule)\s+(?:that|which|to)\s+", "", cleaned, flags=re.I)
    cleaned = cleaned.strip(" .;:-")
    if cleaned:
        cleaned = cleaned[0].upper() + cleaned[1:]
    return _short(cleaned, 90)


def _policy_reason_code(effect: str, match_tool: str | None, match_agent: str | None) -> str:
    prefix = {"DENY": "DENY", "REQUIRE_APPROVAL": "APPROVAL_REQUIRED", "ALLOW": "ALLOW"}.get(effect, "CUSTOM")
    target = match_tool or match_agent or "RULE"
    token = re.sub(r"[^A-Za-z0-9]+", "_", str(target).upper()).strip("_") or "RULE"
    token = token.replace("STAR", "ALL")[:28].strip("_")
    code = f"{prefix}_{token}"
    return re.sub(r"[^A-Z0-9_]", "_", code.upper())[:60]


def _policy_agent(text: str, agents: list[dict[str, Any]]) -> tuple[str | None, list[str]]:
    assumptions: list[str] = []
    if re.search(r"\b(?:all|any|every)\s+agents?\b|\bregardless\s+of\s+(?:the\s+)?agent\b|\bany\s+bot\b", text or "", re.I):
        return "*", ["Rule applies to all agents."]
    name, mentioned, unknown = _extract_agent(text, agents)
    if mentioned and name:
        return name, []
    return None, assumptions


def _policy_scope_summary(match_tool: str | None, match_agent: str | None) -> str:
    if match_tool == "*":
        tool_label = "any tool"
    elif match_tool:
        tool_label = f"tools matching {match_tool}" if any(ch in match_tool for ch in "*?[") else f"the {match_tool} tool"
    else:
        tool_label = "any tool"
    if match_agent == "*":
        agent_label = "any agent"
    elif match_agent:
        agent_label = f"agent {match_agent}"
    else:
        agent_label = "any agent"
    return f"{tool_label} used by {agent_label}"


def interpret_policy_rule(
    text: str,
    *,
    agents: list[dict[str, Any]] | None = None,
    tools: list[dict[str, Any]] | None = None,
    answers: dict[str, Any] | None = None,
) -> dict[str, Any]:
    raw = _clean(text)
    answer_map = answers if isinstance(answers, dict) else {}
    agents = agents or []
    tools = tools or []
    base = {
        "kind": "policy", "understood": False, "input": raw, "summary": "",
        "payload": None, "details": [], "assumptions": [], "warnings": [],
        "missing": [], "error": None, "examples": POLICY_EXAMPLES, "confidence": "low",
    }
    if not raw:
        base["error"] = "Describe the rule in plain English, for example \"Block exports of more than 100 customer records\"."
        return base
    effect = _detect_effect(raw)
    if not effect:
        answered_effect = answer_map.get("effect") or answer_map.get("action")
        effect = _normalize_effect(answered_effect)
    match_agent, agent_assumptions = _policy_agent(raw, agents)
    if not match_agent:
        answered_agent = answer_map.get("match_agent") or answer_map.get("agent")
        if answered_agent:
            value = str(answered_agent).strip()
            detected, _, _ = _extract_agent(value, agents)
            match_agent = detected or value
    tool_names = [str(t.get("name")) for t in tools if t.get("name")]
    detected_tool, explicit_tool = _detect_tool(raw, tool_names)
    match_tool: str | None = None
    assumptions = list(agent_assumptions)
    if detected_tool and detected_tool == "unknown_tool":
        if re.search(r"\bunknown[_ ]tool\b", raw, re.I):
            match_tool = "unknown_tool"
        else:
            detected_tool = None
    if detected_tool in ("export_customers", "export_customer_records") and not explicit_tool:
        match_tool = "export_*"
        assumptions.append("Applies to both export tools (pattern export_*).")
    elif detected_tool:
        match_tool = detected_tool
    if not match_tool and not detected_tool and re.search(r"\bexport\w*\b", raw, re.I):
        match_tool = "export_*"
        assumptions.append("Applies to both export tools (pattern export_*).")
    if not match_tool:
        if re.search(r"\b(?:all|any|every)\s+(?:tools?|actions?|requests?)\b|\beverything\b|\bany\s+tool\b", raw, re.I):
            match_tool = "*"
            assumptions.append("Applies to every tool.")
        else:
            answered_tool = answer_map.get("match_tool") or answer_map.get("target")
            if answered_tool:
                value = str(answered_tool).strip()
                if re.fullmatch(r"[A-Za-z0-9_*?\[\]-]{2,60}", value) and (value in tool_names or any(ch in value for ch in "*?[")):
                    match_tool = value
                else:
                    found_tool, found_explicit = _detect_tool(value, tool_names)
                    if found_tool == "unknown_tool" and not re.search(r"\bunknown[_ ]tool\b", value, re.I):
                        found_tool = None
                    if found_tool:
                        match_tool = "export_*" if found_tool in ("export_customers", "export_customer_records") and not found_explicit else found_tool
    conditions, cond_notes, parsed_any = _extract_conditions(raw, match_tool or detected_tool)
    answered_conditions = answer_map.get("conditions")
    if answered_conditions and not parsed_any:
        extra, notes, parsed_extra = _extract_conditions(str(answered_conditions), match_tool or detected_tool)
        if parsed_extra:
            conditions = extra
            parsed_any = True
            cond_notes.extend(notes)
        else:
            # Keep the condition follow-up open with a clearer explanation.
            pass
    # A condition can only be "untranslated" if a cue survives after removing
    # the words that merely name the tool (e.g. "external" in a document tool).
    has_condition_cue = bool(re.search(CONDITION_CUES, _cue_text_without_tool(raw, detected_tool), re.I))
    missing: list[dict[str, Any]] = []
    if not effect:
        missing.append({
            "field": "effect", "label": "What should happen?",
            "question": "What should happen when this rule matches?",
            "hint": "Say block it, require human approval, or allow it.",
            "example": "Block it",
            "options": [
                {"value": "DENY", "label": "Block it"},
                {"value": "REQUIRE_APPROVAL", "label": "Require human approval"},
                {"value": "ALLOW", "label": "Allow it"},
            ],
        })
    if not match_tool and not match_agent and not parsed_any:
        missing.append({
            "field": "target", "label": "What does the rule apply to?",
            "question": "Which tool or agent should this rule apply to?",
            "hint": "For example exports, update_credit_limit, or FinanceBot.",
            "example": "exports",
            "options": [
                {"value": "export_*", "label": "Exports"},
                {"value": "update_credit_limit", "label": "Credit limit changes"},
                {"value": "delete_user", "label": "User deletion"},
            ],
        })
    if effect and has_condition_cue and not parsed_any:
        # Never widen a rule whose condition could not be translated.
        missing.append({
            "field": "conditions", "label": "Rule condition",
            "question": "I found a condition I couldn't translate. How should it work?",
            "hint": "Try: count is more than 50, destination is external, format is csv or json, or subject contains invoice.",
            "example": "count is more than 50",
        })
    if not effect and not match_tool and not match_agent and not parsed_any:
        base["error"] = (
            "I couldn't find a rule in that sentence. Describe what should happen and what it applies to, "
            "for example \"Block exports of more than 100 customer records\"."
        )
        return base
    if not effect:
        base.update({
            "understood": True, "summary": "I have the target — one detail is still needed.",
            "payload": None, "missing": missing, "assumptions": assumptions, "confidence": "low",
        })
        base["details"] = [{"label": "Detected target", "value": _policy_scope_summary(match_tool, match_agent)}]
        return base
    done = not missing
    enabled_explicit = bool(any(re.search(pattern, raw, re.I) for pattern in ENABLE_CUES)) and not re.search(DISABLE_CUES, raw, re.I)
    if enabled_explicit:
        assumptions.append("Saving will also enable this rule in the live evaluator.")
    reason_code = _policy_reason_code(effect, match_tool, match_agent)
    name = _policy_name(raw)
    if not name:
        name = _short(f"{ {'DENY': 'Block', 'REQUIRE_APPROVAL': 'Require approval for', 'ALLOW': 'Allow'}.get(effect, 'Rule for') } {match_tool or match_agent or 'custom actions'}", 90)
    effect_label = {"DENY": "Block (DENY)", "REQUIRE_APPROVAL": "Require human approval (REQUIRE_APPROVAL)", "ALLOW": "Allow (ALLOW)"}.get(effect, effect)
    condition_lines = describe_conditions(conditions)
    cond_text = " and ".join(condition_lines) if condition_lines else "no extra conditions"
    verb = {"DENY": "Block", "REQUIRE_APPROVAL": "Require human approval for", "ALLOW": "Allow"}.get(effect, effect)
    if missing:
        summary = f"Almost there — I still need: " + ", ".join(m["label"] for m in missing) + "."
    else:
        summary = f"{verb} {_policy_scope_summary(match_tool, match_agent)} when {cond_text}." if condition_lines else f"{verb} {_policy_scope_summary(match_tool, match_agent)} (no extra conditions)."
    payload: dict[str, Any] = {
        "name": name, "effect": effect, "reason_code": reason_code,
        "rationale": _short(raw, 500), "match_tool": match_tool or "",
        "match_agent": match_agent or "", "conditions": conditions or {},
    }
    if enabled_explicit:
        payload["is_enabled"] = True
    details = [
        {"label": "Policy name", "value": name},
        {"label": "Action", "value": effect_label},
        {"label": "Applies to", "value": _policy_scope_summary(match_tool, match_agent)},
        {"label": "Only when", "value": " and ".join(condition_lines) if condition_lines else "Always (no extra conditions)"},
        {"label": "After saving", "value": "Enabled in the live evaluator" if enabled_explicit else "Saved as a draft — enable it separately to make it live"},
    ]
    return {
        **base, "understood": True, "summary": summary, "payload": payload if done else None,
        "details": details, "assumptions": assumptions + cond_notes, "missing": missing,
        "confidence": "high" if done and (explicit_tool or match_agent == "*") else ("medium" if done else "low"),
    }


# ---------------------------------------------------------------------------
# Tool registration interpretation
# ---------------------------------------------------------------------------

TOOL_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{2,49}$")
SENSITIVITY_LABELS = {"low": "Low", "medium": "Medium", "high": "High", "critical": "Critical"}
ARG_CUE_RE = re.compile(
    r"\b(?:takes?|taking|requires?|requiring|needs?|needing|accepts?|accepting|expects?|expecting|"
    r"(?:with|has)\s+(?:the\s+)?(?:following\s+)?(?:required\s+)?(?:args?|arguments?|fields?|parameters?)|"
    r"required\s+(?:args?|arguments?|fields?|parameters?)|"
    r"input\s*(?:args?|arguments?|fields?|parameters?)|"
    r"arguments?\s*\(|args?\s*\()\b\s*[:\-]?\s*",
    re.I,
)
SENSITIVITY_CUT_RE = re.compile(
    r"\s*(?:,\s*|\s+)(?:with\s+)?(?:a\s+)?(?:low|medium|high|critical|non)[-\s]?(?:sensitivity|risk)\b|"
    r"\s*(?:,\s*|\s+)(?:and\s+)?(?:is|should\s+be|with)\s+(?:low|medium|high|critical)\b",
    re.I,
)
TYPE_WORDS = {
    "string": "string", "text": "string", "word": "string", "str": "string",
    "number": "number", "float": "number", "decimal": "number", "numeric": "number",
    "integer": "integer", "int": "integer", "whole number": "integer",
    "boolean": "boolean", "bool": "boolean", "true/false": "boolean",
}
TYPE_DETECT_RE = re.compile(
    r"(?:\(\s*(?P<paren>string|text|str|number|float|decimal|numeric|integer|int|boolean|bool)\s*\)|"
    r"\b(?:as\s+|is\s+)?(?:a\s+|an\s+)?(?P<plain>string|text|str|number|float|decimal|numeric|integer|int|boolean|bool)\b)"
    r"(?:\s*(?:called|named|for)\s+[A-Za-z][\w-]*)?",
    re.I,
)


def _slug(value: str, *, max_parts: int = 6) -> str:
    cleaned = re.sub(r"['’]s\b", "", str(value or "").lower())
    words = [w for w in re.findall(r"[a-z0-9]+", cleaned) if w not in STOPWORDS]
    return "_".join(words[:max_parts]).strip("_")


def _clean_candidate_name(value: str, *, allow_spaces: bool = True) -> str:
    value = str(value or "").strip().strip("\"'`")
    value = re.sub(r"\s+", " ", value)
    if not allow_spaces:
        value = value.replace(" ", "_")
    value = value.strip(" .,:;!?")
    return value


def _extract_tool_args_clause(raw: str) -> tuple[str, tuple[int, int] | None]:
    cue = ARG_CUE_RE.search(raw)
    if not cue:
        return "", None
    start = cue.end()
    rest = raw[start:]
    cut = len(rest)
    for pattern in (
        r"[.;!?\n]",
        SENSITIVITY_CUT_RE.pattern,
        r"\b(?:and\s+)?(?:no|without|zero)\s+(?:other|more|additional)?\s*(?:args?|arguments?|fields?|parameters?)\b",
        r"\bno\s+other\b",
    ):
        match = re.search(pattern, rest, re.I)
        if match:
            cut = min(cut, match.start())
    clause = rest[:cut].strip(" ,;:-")
    return clause, (start, start + cut)


def _parse_tool_required_args(clause: str) -> tuple[list[str], dict[str, str], bool]:
    """Return (argument_names, explicit_types, any_type_given)."""
    if not clause or re.search(r"\b(?:no|zero|without)\s+(?:required\s+)?(?:args?|arguments?|fields?|parameters?)|\bnothing\b", clause, re.I):
        return [], {}, False
    parts = re.split(r"\s*(?:,|;|/|\band\b|\bplus\b|&)\s*", clause, flags=re.I)
    names: list[str] = []
    types: dict[str, str] = {}
    any_type = False
    for part in parts:
        piece = _clean_candidate_name(part)
        if not piece:
            continue
        # A sentence-like tail is not an argument name.
        if len(piece.split()) > 6:
            continue
        explicit_type = None
        type_match = TYPE_DETECT_RE.search(piece)
        if type_match:
            token = (type_match.group("paren") or type_match.group("plain") or "").lower()
            if token:
                explicit_type = TYPE_WORDS.get(token)
                if explicit_type:
                    any_type = True
                    piece = (piece[:type_match.start()] + " " + piece[type_match.end():]).strip()
        piece = re.sub(r"\b(?:the|a|an|some|required|argument|arguments|field|fields|parameter|parameters|called|named|with|value|values|and)\b", " ", piece, flags=re.I)
        slug = _slug(piece, max_parts=4)
        if not slug or len(slug) > 40 or slug in {"tool", "args", "arguments", "sensitivity", "description", "it"}:
            continue
        if slug in names:
            continue
        names.append(slug)
        if explicit_type:
            types[slug] = explicit_type
        if len(names) >= 12:
            break
    return names, types, any_type


def _extract_tool_name(raw: str, args_span: tuple[int, int] | None, answers: dict[str, Any]) -> tuple[str | None, bool, list[str]]:
    """Return (name, was_explicit, assumptions)."""
    assumptions: list[str] = []
    answer_name = answers.get("name")
    if answer_name and str(answer_name).strip():
        candidate = _clean_candidate_name(str(answer_name))
        return _slug(candidate) if not TOOL_NAME_RE.match(candidate) else candidate, True, assumptions
    match = re.search(
        r"\b(?:called|named)\s+[\"'`]?([A-Za-z][A-Za-z0-9_ -]{1,48}?)[\"'`]?"
        r"(?=\s+(?:that|which|who|to|with|for|and|is|will|can|should|takes|requires|needs|accepts|tool|function)\b|[,.;!?]|$)",
        raw, re.I,
    )
    if match:
        value = _clean_candidate_name(match.group(1))
        value = re.sub(r"\s+(?:tool|function)$", "", value, flags=re.I)
        slug = value if TOOL_NAME_RE.match(value) else _slug(value)
        if slug and TOOL_NAME_RE.match(slug):
            if slug != value:
                assumptions.append(f"Used the tool name '{slug}' (lowercase with underscores).")
            return slug, True, assumptions
    # A snake_case identifier outside the arguments clause.
    for token_match in re.finditer(r"\b([a-z][a-z0-9]*(?:_[a-z0-9]+)+)\b", raw):
        if args_span and args_span[0] <= token_match.start() < args_span[1]:
            continue
        token = token_match.group(1)
        if TOOL_NAME_RE.match(token) and token not in {"args_schema", "required_args"}:
            return token, True, assumptions
    # "register send_invoice ..." / "tool send_invoice".
    match = re.search(
        r"\b(?:register|create|add|define|make|new)\s+(?:a\s+|an\s+|the\s+|new\s+|protected\s+)?(?:tool|function)?\s*[\"'`]?([a-z][a-z0-9_]{2,49})[\"'`]?",
        raw, re.I,
    )
    if match:
        candidate = match.group(1).lower()
        if candidate not in {"tool", "function", "to", "that", "which", "for", "with", "and", "or", "the", "a", "an", "new", "please", "called", "named"} and TOOL_NAME_RE.match(candidate):
            return candidate, True, assumptions
    match = re.search(r"\btool\s+[\"'`]?([a-z][a-z0-9_]{2,49})[\"'`]?(?=\s|$|[,.;])", raw, re.I)
    if match:
        candidate = match.group(1).lower()
        if candidate not in {"to", "that", "which", "for", "with", "and", "or", "the", "a", "an", "called", "named", "takes", "requires", "needs"} and TOOL_NAME_RE.match(candidate):
            return candidate, True, assumptions
    # Derive from "tool to send invoices" / "tool for looking up orders".
    match = re.search(r"\btool\s+(?:to|for)\s+(.+?)(?=\s+(?:that|which|who|with|taking|requiring|and\s+(?:takes?|requires?))\b|[.,;]|$)", raw, re.I)
    if match:
        action = _slug(match.group(1), max_parts=3)
        if action:
            slug = action[:50].rstrip("_")
            while slug and slug[0].isdigit():
                slug = slug[1:]
            if TOOL_NAME_RE.match(slug):
                assumptions.append(f"Suggested the tool name '{slug}' from your description — you can change it.")
                return slug, False, assumptions
    return None, False, assumptions


def _detect_sensitivity(raw: str) -> tuple[str | None, bool]:
    low = (raw or "").lower()
    if re.search(r"\b(?:critical|maximum|max)\b", low):
        return "critical", True
    if re.search(r"\b(?:low(?:est)?|minimal|basic|non[-\s]?sensitive|not\s+sensitive)\b", low):
        return "low", True
    if re.search(r"\b(?:medium|moderate|standard|normal)\b", low):
        return "medium", True
    if re.search(r"\b(?:high|highly\s+sensitive|very\s+sensitive|sensitive|elevated|important|dangerous|risky)\b", low):
        return "high", True
    return None, False


def _tool_description(raw: str, args_clause: str, name: str | None) -> tuple[str, bool]:
    match = re.search(r"\bdescription\s*(?:is|:|=)\s*([^.;\n]+)", raw, re.I)
    if match:
        return _short(match.group(1).strip(), 300), False
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", raw) if s.strip()]
    for sentence in sentences:
        low = sentence.lower()
        if re.match(r"^(?:please\s+)?(?:register|create|add|define|make|new)\b", low):
            continue
        if re.search(r"\b(?:sensitivity|required\s+(?:args?|arguments?)|description)\b", low):
            continue
        if args_clause and args_clause.lower() in low:
            continue
        if name and name.lower() in low and len(sentence.split()) <= 6:
            continue
        return _short(sentence.rstrip(".!?") + ".", 300), False
    return "Synthetic protected tool registered in plain English.", True


def interpret_tool_request(
    text: str, *, answers: dict[str, Any] | None = None,
    available_tools: list[str] | None = None,
) -> dict[str, Any]:
    raw = _clean(text)
    answer_map = answers if isinstance(answers, dict) else {}
    base = {
        "kind": "tool", "understood": False, "input": raw, "summary": "",
        "payload": None, "details": [], "assumptions": [], "warnings": [],
        "missing": [], "error": None, "examples": TOOL_EXAMPLES, "confidence": "low",
    }
    if not raw:
        base["error"] = "Describe the tool in plain English, for example \"Register a tool called send_invoice that takes invoice_id and amount.\""
        return base
    assumptions: list[str] = []
    warnings: list[str] = []
    args_clause, args_span = _extract_tool_args_clause(raw)
    name, explicit_name, name_assumptions = _extract_tool_name(raw, args_span, answer_map)
    assumptions.extend(name_assumptions)
    required_args, explicit_types, any_type = _parse_tool_required_args(args_clause)
    sensitivity, sens_given = _detect_sensitivity(raw)
    if not sensitivity:
        sensitivity = "medium"
        assumptions.append("Set sensitivity to Medium because none was specified.")
    description, description_defaulted = _tool_description(raw, args_clause, name)
    if description_defaulted:
        assumptions.append("No description was found, so a generic description was used — you can edit it.")
    args_schema: dict[str, Any] | None = None
    if any_type and required_args:
        args_schema = {
            "type": "object",
            "properties": {arg: {"type": explicit_types.get(arg, "string")} for arg in required_args},
            "required": list(required_args),
        }
        assumptions.append("Built a typed argument schema from the types you mentioned.")
    elif required_args:
        # Built-in gateway validation covers required presence for tools without a schema.
        args_schema = None
    is_enabled = not bool(re.search(r"\b(?:disabled|inactive|not\s+enabled|do\s+not\s+enable|don'?t\s+enable)\b", raw, re.I))
    missing: list[dict[str, Any]] = []
    if not name:
        match_name = re.search(r"\b(?:register|create|add|new)\b|\btool\b", raw, re.I)
        if not match_name:
            base["error"] = "I couldn't find a tool name or request in that sentence. Start with something like \"Register a tool called send_invoice that takes invoice_id.\""
            return base
        missing.append({
            "field": "name", "label": "Tool name",
            "question": "What should the tool be called?",
            "hint": "Use lowercase letters, numbers and underscores (3–50 characters), for example send_invoice.",
            "example": "send_invoice",
        })
    if name and not TOOL_NAME_RE.match(name):
        missing.append({
            "field": "name", "label": "Tool name",
            "question": "That tool name needs a small change. What should the tool be called?",
            "hint": "Tool names start with a letter and use lowercase letters, numbers and underscores (3–50 characters), for example send_invoice.",
            "example": "send_invoice",
        })
        name = None
    done = bool(name) and not missing
    args_text = ", ".join(required_args) if required_args else "no required arguments"
    if not done:
        summary = f"Almost there — I still need the {'tool name' if not name else 'missing details'}."
    else:
        summary = f"Register tool \"{name}\" with {SENSITIVITY_LABELS.get(sensitivity, sensitivity).lower()} sensitivity and {args_text}."
        if not is_enabled:
            summary += " It will start disabled."
    payload = {
        "name": name, "description": description, "sensitivity": sensitivity,
        "required_args": required_args, "args_schema": args_schema, "is_enabled": is_enabled,
    } if done else None
    schema_text = "Built-in checks only (no JSON Schema)"
    if args_schema:
        schema_text = ", ".join(f"{arg} ({explicit_types.get(arg, 'string')})" for arg in required_args)
    details = [
        {"label": "Tool name", "value": name or "—"},
        {"label": "Sensitivity", "value": SENSITIVITY_LABELS.get(sensitivity, sensitivity)},
        {"label": "Needs from the caller", "value": ", ".join(required_args) if required_args else "Nothing (no required arguments)"},
        {"label": "Argument validation", "value": schema_text},
        {"label": "Status", "value": "Enabled" if is_enabled else "Disabled"},
        {"label": "Description", "value": description},
    ]
    return {
        **base, "understood": bool(name) or bool(re.search(r"\btool\b", raw, re.I)),
        "summary": summary, "payload": payload, "details": details,
        "assumptions": assumptions, "warnings": warnings, "missing": missing,
        "confidence": "high" if done and explicit_name else ("medium" if done else "low"),
    }


# ---------------------------------------------------------------------------
# Agent registration interpretation
# ---------------------------------------------------------------------------

AGENT_STOP_NAMES = {
    "agent", "an", "a", "the", "new", "ai", "it", "that", "which", "who", "to", "with",
    "for", "can", "will", "should", "disabled", "enabled", "active", "inactive", "one",
    "assistant", "bot",
}


def _extract_agent_name(raw: str, answers: dict[str, Any]) -> tuple[str | None, bool]:
    if answers.get("name") and str(answers["name"]).strip():
        return _clean_candidate_name(str(answers["name"]))[:80], True
    match = re.search(
        r"\b(?:called|named)\s+[\"'`]?([A-Za-z][\w-]*(?:\s+[A-Za-z][\w-]*){0,2}?)[\"'`]?"
        r"(?=\s+(?:that|which|who|to|with|for|and|is|will|can|should|who's|handles?|helps?)\b|[,.;!?]|$)",
        raw, re.I,
    )
    if match:
        candidate = _clean_candidate_name(match.group(1))
        if candidate and candidate.lower() not in AGENT_STOP_NAMES:
            return candidate[:80], True
    match = re.search(r"\b([A-Z][A-Za-z0-9_-]*Bot)\b", raw)
    if match and match.group(1).lower() not in AGENT_STOP_NAMES:
        return match.group(1)[:80], True
    match = re.search(
        r"\b(?:register|create|add|define|make)\s+(?:a\s+|an\s+|new\s+)?(?:governed\s+|ai\s+)?agent\s+[\"'`]?([A-Za-z][\w-]{1,40})[\"'`]?(?=\s|$|[,.;])",
        raw, re.I,
    )
    if match:
        candidate = _clean_candidate_name(match.group(1))
        if candidate.lower() not in AGENT_STOP_NAMES:
            return candidate[:80], True
    return None, False


def _agent_description(raw: str, name: str | None, tools: list[str]) -> tuple[str, bool]:
    match = re.search(r"\bdescription\s*(?:is|:|=)\s*([^.!\n]+)", raw, re.I)
    if match:
        return _short(match.group(1).strip(), 300), False
    match = re.search(r"\b(?:It|This agent|The agent)\s+([^.!?\n]+[.!?]?)", raw, re.I)
    if match:
        return _short(("It " + match.group(1)).strip(), 300), False
    match = re.search(r"\b(?:that|which|who)\s+(?:handles?|helps?\s+(?:with|users?)|manages?|is\s+responsible\s+for|is\s+used\s+for|does|works?\s+on)\s+([^.!?\n]+)", raw, re.I)
    if match:
        return _short(re.sub(r"^(?:handles?|manages?|does)\s+", "", match.group(1).strip(), flags=re.I).capitalize(), 300), False
    if tools:
        return _short("AI agent with access to " + ", ".join(tools) + ".", 300), True
    return "AI agent registered in plain English. No tools are granted yet.", True


def interpret_agent_request(
    text: str, *, agents: list[dict[str, Any]] | None = None,
    tools: list[dict[str, Any]] | None = None, answers: dict[str, Any] | None = None,
) -> dict[str, Any]:
    raw = _clean(text)
    answer_map = answers if isinstance(answers, dict) else {}
    agents = agents or []
    available_tools = [str(t.get("name")) for t in (tools or []) if t.get("name")]
    base = {
        "kind": "agent", "understood": False, "input": raw, "summary": "",
        "payload": None, "details": [], "assumptions": [], "warnings": [],
        "missing": [], "error": None, "examples": AGENT_EXAMPLES, "confidence": "low",
    }
    if not raw:
        base["error"] = "Describe the agent in plain English, for example \"Create an agent called BillingBot that can read tickets and send emails.\""
        return base
    assumptions: list[str] = []
    warnings: list[str] = []
    name, explicit_name = _extract_agent_name(raw, answer_map)
    chosen_tools: list[str] = []
    explicit_none = bool(re.search(r"\b(?:no|zero|without)\s+(?:any\s+)?tools?\b|\bno\s+(?:tool\s+)?(?:grants?|permissions?)\b|\bcannot\s+use\s+any\s+tools?\b", raw, re.I))
    all_tools = bool(re.search(r"\b(?:all|every)\s+(?:the\s+)?(?:registered\s+|available\s+)?tools?\b|\ball\s+permissions?\b", raw, re.I))
    if explicit_none:
        chosen_tools = []
        assumptions.append("No tools were granted — the gateway will deny every call until you add some.")
    elif all_tools:
        chosen_tools = list(available_tools)
        assumptions.append("Granted every tool currently registered in this workspace.")
    else:
        detected, unknown = _detect_tools_all(raw, available_tools)
        chosen_tools = [t for t in detected if t in available_tools]
        for missing_tool in unknown:
            warnings.append(f"Skipped \"{missing_tool}\" because it is not a registered tool in this workspace.")
        # A follow-up answer may list tool names or tool phrases.
        if answer_map.get("tools") and not chosen_tools:
            answered = str(answer_map["tools"])
            if re.search(r"\b(?:none|no\s+tools?)\b", answered, re.I):
                chosen_tools = []
                explicit_none = True
            elif re.search(r"\ball\b", answered, re.I):
                chosen_tools = list(available_tools)
            else:
                more, unknown_more = _detect_tools_all(answered, available_tools)
                chosen_tools = [t for t in more if t in available_tools]
                for item in unknown_more:
                    warnings.append(f"Skipped \"{item}\" because it is not a registered tool in this workspace.")
        if not chosen_tools and not explicit_none:
            assumptions.append("No allowed tools were detected, so the agent starts with no tool grants. Every call will be denied until you add some.")
    description, description_generated = _agent_description(raw, name, chosen_tools)
    if description_generated:
        assumptions.append("No description was found, so a short summary was generated — you can edit it.")
    status_explicit = None
    if re.search(r"\b(?:keep\s+(?:it\s+)?disabled|do\s+not\s+activate|don'?t\s+activate|create\s+(?:a\s+|an\s+)?disabled\s+agent|start\s+disabled|register\s+(?:a\s+|an\s+)?disabled\s+agent)\b", raw, re.I):
        status_explicit = "disabled"
        assumptions.append("The agent will be registered as disabled.")
    missing: list[dict[str, Any]] = []
    if not name:
        has_agent_cue = bool(re.search(r"\b(?:agent|bot|assistant)\b|\b(?:register|create|add)\b", raw, re.I))
        if not has_agent_cue:
            base["error"] = "I couldn't find an agent request in that sentence. Start with something like \"Create an agent called BillingBot that can read tickets.\""
            return base
        missing.append({
            "field": "name", "label": "Agent name",
            "question": "What should the agent be called?",
            "hint": "A short unique name, for example BillingBot.",
            "example": "BillingBot",
        })
    done = bool(name) and not missing
    if done:
        tools_text = ", ".join(chosen_tools) if chosen_tools else "no tools yet"
        summary = f"Register agent \"{name}\" with access to {tools_text}." + (" It will start disabled." if status_explicit == "disabled" else "")
    else:
        summary = "Almost there — I still need the agent's name."
    payload: dict[str, Any] | None = None
    if done:
        payload = {"name": name, "description": description, "tools": chosen_tools}
        if status_explicit:
            payload["status"] = status_explicit
    details = [
        {"label": "Agent name", "value": name or "—"},
        {"label": "Allowed tools", "value": ", ".join(chosen_tools) if chosen_tools else "None yet — every call will be denied"},
        {"label": "Description", "value": description},
        {"label": "Starting status", "value": "Disabled" if status_explicit == "disabled" else "Active (default)"},
    ]
    return {
        **base, "understood": bool(name) or bool(re.search(r"\b(?:agent|bot)\b", raw, re.I)),
        "summary": summary, "payload": payload, "details": details,
        "assumptions": assumptions, "warnings": warnings, "missing": missing,
        "confidence": "high" if done and explicit_name and (chosen_tools or explicit_none) else ("medium" if done else "low"),
    }
