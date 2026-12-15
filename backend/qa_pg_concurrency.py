"""Temporary bounded PostgreSQL concurrency probe (run inside disposable container).

Uses deterministic seeded org-1 credentials so the tenant/agent is unambiguous;
demo-login would pick an arbitrary admin from QA-created tenants.
"""
import json
import threading
import time

from fastapi.testclient import TestClient

from app.main import app

results = []


def worker(i):
    t0 = time.perf_counter()
    try:
        with TestClient(app) as c:
            login = c.post("/api/v1/auth/login", json={"email": "admin@aiguard.demo", "password": "demo1234"})
            decision = c.post("/api/v1/gateway/execute", json={
                "agent": "SupportBot", "tool": "get_ticket", "args": {"ticket_id": f"T-PG-{i}"}})
            body = decision.json()
            results.append({
                "worker": i, "login": login.status_code, "status": decision.status_code,
                "decision": body.get("decision", {}).get("decision"),
                "reason": body.get("decision", {}).get("reason_code"),
                "invoked": body.get("execution", {}).get("invoked"),
                "latency_ms": round((time.perf_counter() - t0) * 1000),
            })
    except Exception as exc:
        results.append({"worker": i, "login": 0, "status": 0,
                        "error": type(exc).__name__ + ": " + str(exc)[:200],
                        "latency_ms": round((time.perf_counter() - t0) * 1000)})


threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
t0 = time.perf_counter()
for t in threads:
    t.start()
for t in threads:
    t.join()
elapsed = round((time.perf_counter() - t0) * 1000)
ok = all(r.get("login") == 200 and r.get("status") == 200 for r in results)
print(json.dumps({
    "database": "postgresql+psycopg", "threads": 8, "elapsed_ms": elapsed,
    "results": results, "all_http_ok": ok,
}, indent=2))
