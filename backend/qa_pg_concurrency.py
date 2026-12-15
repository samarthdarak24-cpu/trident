"""Temporary bounded PostgreSQL concurrency probe (run inside disposable container)."""
import json
import threading
import time

from fastapi.testclient import TestClient

from app.main import app

results = []


def worker(i):
    try:
        with TestClient(app) as c:
            login = c.post("/api/v1/auth/demo-login", json={"role": "admin"})
            decision = c.post("/api/v1/gateway/execute", json={
                "agent": "SupportBot", "tool": "get_ticket", "args": {"ticket_id": f"T-PG-{i}"}})
            results.append((login.status_code, decision.status_code,
                            decision.json().get("decision", {}).get("decision"), decision.json().get("decision", {}).get("reason_code")))
    except Exception as exc:
        results.append((0, 0, type(exc).__name__ + ": " + str(exc)[:180]))


threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
t0 = time.perf_counter()
for t in threads:
    t.start()
for t in threads:
    t.join()
print(json.dumps({"elapsed_ms": round((time.perf_counter() - t0) * 1000),
                  "results": results,
                  "all_ok": all(r[0] == 200 and r[1] == 200 for r in results)}))
