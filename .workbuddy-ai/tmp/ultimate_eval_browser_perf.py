"""Evaluator scenarios, browser tool, and API latency measurements."""
from __future__ import annotations

import json
import time

import httpx

BASE = "http://localhost:9000/api/v1"
out: dict = {}

def timed(client, method, path, **kw):
    t = time.perf_counter()
    r = client.request(method, path, timeout=180, **kw)
    ms = round((time.perf_counter() - t) * 1000)
    try: body = r.json()
    except Exception: body = r.text[:160]
    return ms, r.status_code, body

with httpx.Client(base_url=BASE, timeout=180) as ev:
    ev.post("/auth/evaluator-login")
    for key in ["deny-export", "approval-email", "mcp-execution", "live-ai-planning"]:
        ms, st, body = timed(ev, "POST", f"/evaluations/scenarios/{key}/run")
        out.setdefault("evaluator", {})[key] = {
            "ms": ms, "status": st, "state": body.get("state") if isinstance(body, dict) else str(body)[:120],
            "run_id": body.get("id") if isinstance(body, dict) else None,
            "error": body.get("error") if isinstance(body, dict) else None,
        }
    ms, st, body = timed(ev, "POST", "/evaluations/custom", json={"instruction": "Use MCP tool echo_ticket with ticket_id T-EVAL-ULT."})
    out["evaluator"]["custom"] = {"ms": ms, "status": st, "state": body.get("state"), "run_id": body.get("id")}
    if body.get("id"):
        ms, st, evd = timed(ev, "GET", f"/evaluations/evidence/{body['id']}")
        out["evaluator"]["custom_evidence"] = {"ms": ms, "status": st, "receipts": len(evd.get("receipts", [])) if isinstance(evd, dict) else None}
    ms, st, hist = timed(ev, "GET", "/evaluations/runs")
    out["evaluator"]["history_count"] = len(hist.get("items", [])) if isinstance(hist, dict) else None
    ms, st, body = timed(ev, "POST", "/evaluations/reset")
    out["evaluator"]["reset"] = {"ms": ms, "status": st}

with httpx.Client(base_url=BASE, timeout=180) as admin:
    admin.post("/auth/demo-login", json={"role": "admin"})
    # Browser automation via protected gateway (allowlisted https domain)
    ms, st, body = timed(admin, "POST", "/gateway/execute", json={
        "agent": "AIGuardAgent", "tool": "browser_extract",
        "args": {"url": "https://example.com", "selector": "h1"},
    })
    out["browser_tool"] = {"ms": ms, "status": st,
                           "decision": body.get("decision", {}).get("decision") if isinstance(body, dict) else str(body)[:120],
                           "reason": body.get("decision", {}).get("reason_code") if isinstance(body, dict) else None,
                           "invoked": body.get("execution", {}).get("invoked") if isinstance(body, dict) else None,
                           "result": str(body.get("execution", {}).get("result"))[:180] if isinstance(body, dict) else None}
    # Latency measurements
    for name, path in [("health", "/system/health"), ("dashboard", "/dashboard/summary"),
                       ("providers", "/providers"), ("audit", "/audit/events?limit=20"), ("runs", "/runs?limit=20")]:
        ms, st, _ = timed(admin, "GET", path)
        out.setdefault("latency_ms", {})[name] = {"ms": ms, "status": st}

print(json.dumps(out, indent=1))
