"""Step 3: prove unapproved and revoked MCP tools cannot execute; record audit evidence."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import httpx

BASE = "http://localhost:9000/api/v1"
out: dict = {"timestamp_utc": datetime.now(timezone.utc).isoformat()}


def audit_for_request(client: httpx.Client, request_id: str) -> list[dict]:
    rows = client.get(f"{BASE}/audit/events", params={"limit": 200}).json().get("items", [])
    return [{"type": r["event_type"], "decision": r.get("decision"),
             "reason": r.get("reason_code"), "sequence": r.get("sequence_number")}
            for r in rows if r.get("action_request_id") == request_id]


with httpx.Client(base_url=BASE, timeout=120) as c:
    c.post("/auth/demo-login", json={"role": "admin"}).raise_for_status()

    # 1. Unapproved MCP tool: not available to planner, denied at the gateway.
    tools = c.get("/connectors/registry/tools").json()["tools"]
    out["customer_lookup_in_tenant_registry"] = any(t["name"] == "customer_lookup" for t in tools)
    r = c.post("/gateway/execute", json={"agent": "AIGuardAgent", "tool": "customer_lookup",
                                          "args": {"query": "Acme"}})
    body = r.json()
    req_id = body.get("request", {}).get("id")
    out["unapproved"] = {
        "decision": body["decision"]["decision"],
        "reason_code": body["decision"]["reason_code"],
        "invoked": body["execution"]["invoked"],
        "request_id": req_id,
        "audit": audit_for_request(c, req_id) if req_id else [],
    }

    # 2. Revoke the previously approved echo_ticket tool.
    rev = c.post("/connectors/mcp/tools/echo_ticket/approve",
                 json={"risk": "low", "permission": "read_records", "approved": False, "enabled": False})
    out["revoke_response"] = {"approved": rev.json().get("approved"), "enabled": rev.json().get("enabled")}
    tools = c.get("/connectors/registry/tools").json()["tools"]
    out["echo_ticket_after_revoke_available"] = any(t["name"] == "echo_ticket" for t in tools)

    r = c.post("/gateway/execute", json={"agent": "AIGuardAgent", "tool": "echo_ticket",
                                          "args": {"ticket_id": "T-1002"}})
    body = r.json()
    req_id = body.get("request", {}).get("id")
    out["revoked"] = {
        "decision": body["decision"]["decision"],
        "reason_code": body["decision"]["reason_code"],
        "invoked": body["execution"]["invoked"],
        "request_id": req_id,
        "audit": audit_for_request(c, req_id) if req_id else [],
    }

    # 3. A live-model task naming the revoked tool must not execute it.
    run = c.post("/runs", json={"instruction": "Use MCP tool echo_ticket with ticket_id T-1003."}).json()
    out["revoked_tool_run"] = {
        "run_id": run.get("id"), "state": run.get("state"),
        "tools": [s.get("tool") for s in run.get("steps", [])],
        "any_executed": any(s.get("status") == "succeeded" and s.get("tool") == "echo_ticket"
                            for s in run.get("steps", [])),
        "error": (run.get("error") or "")[:200],
    }

    # 4. Restore the approved tool so the demo environment stays usable.
    restore = c.post("/connectors/mcp/tools/echo_ticket/approve",
                     json={"risk": "low", "permission": "read_records", "approved": True, "enabled": True})
    out["restored"] = {"approved": restore.json().get("approved"), "enabled": restore.json().get("enabled")}

print(json.dumps(out, indent=2))
