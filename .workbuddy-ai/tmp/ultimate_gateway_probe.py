"""Live gateway + approval + replay + audit probes against the running API."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import httpx

BASE = "http://localhost:9000/api/v1"
out: dict = {"timestamp_utc": datetime.now(timezone.utc).isoformat()}


def counts(c: httpx.Client) -> dict:
    return c.get("/system/health").json().get("tools", {})


with httpx.Client(base_url=BASE, timeout=120) as admin:
    admin.post("/auth/demo-login", json={"role": "admin"}).raise_for_status()
    before = counts(admin)

    # A. ALLOW
    allow = admin.post("/gateway/execute", json={"agent": "SupportBot", "tool": "get_ticket", "args": {"ticket_id": "T-LIVE-ULT"}}).json()
    after_allow = counts(admin)
    out["allow"] = {"decision": allow["decision"]["decision"], "reason": allow["decision"]["reason_code"],
                    "invoked": allow["execution"]["invoked"],
                    "delta": after_allow.get("get_ticket", 0) - before.get("get_ticket", 0)}

    # B. DENY
    deny = admin.post("/gateway/execute", json={"agent": "OpsBot", "tool": "export_customer_records", "args": {"scope": "all", "count": 500}}).json()
    after_deny = counts(admin)
    out["deny"] = {"decision": deny["decision"]["decision"], "reason": deny["decision"]["reason_code"],
                   "invoked": deny["execution"]["invoked"],
                   "delta": after_deny.get("export_customer_records", 0) - after_allow.get("export_customer_records", 0)}

    # C. REQUIRE_APPROVAL -> approve -> replay
    before_credit = after_deny.get("update_credit_limit", 0)
    req = admin.post("/gateway/execute", json={"agent": "FinanceBot", "tool": "update_credit_limit",
                                                "args": {"customer_id": "C-LIVE-ULT", "new_limit": 4321}}).json()
    out["approval_required"] = {"decision": req["decision"]["decision"], "reason": req["decision"]["reason_code"],
                                 "invoked": req["execution"]["invoked"],
                                 "delta": counts(admin).get("update_credit_limit", 0) - before_credit,
                                 "request_id": req["request"]["id"]}
    pending = admin.get("/approvals", params={"status": "pending"}).json()
    approval = next((a for a in pending if a.get("action_request_id") == req["request"]["id"]), None)
    if approval:
        with httpx.Client(base_url=BASE, timeout=120) as approver:
            approver.post("/auth/demo-login", json={"role": "approver"}).raise_for_status()
            dec = approver.post(f"/approvals/{approval['id']}/approve", json={"reason": "Live audit approval"})
            out["approve"] = {"status_code": dec.status_code, "body": dec.json() if dec.status_code == 200 else dec.text[:200]}
            after_approve = counts(approver).get("update_credit_limit", 0)
            replay = approver.post(f"/approvals/{approval['id']}/approve", json={"reason": "Replay attempt"})
            out["replay"] = {"status_code": replay.status_code, "body": replay.text[:160]}
            out["approve_delta"] = after_approve - before_credit
    else:
        out["approve"] = {"error": "no pending approval found"}

    # D. Audit chain
    verify = admin.post("/audit/verify").json()
    out["audit_verify"] = {"ok": verify.get("ok"), "count": verify.get("count")}

print(json.dumps(out, indent=1))
