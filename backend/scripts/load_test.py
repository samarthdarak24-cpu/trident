"""Small concurrency load test against a running AIGuard API.

Usage (API must be running on :9000):
    python backend/scripts/load_test.py --requests 200 --concurrency 20
    python backend/scripts/load_test.py --path /gateway/execute --requests 60 --concurrency 6

The default path is the read-only dry-run evaluator. It stores nothing and calls no tool.
Results are measured on this machine only; they are not a production benchmark.
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import httpx

BASE = "http://127.0.0.1:9000/api/v1"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument("--path", default="/gateway/evaluate")
    parser.add_argument("--agent", default="SupportBot")
    parser.add_argument("--tool", default="get_ticket")
    parser.add_argument("--role", default="admin")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    client = httpx.Client(base_url=BASE, timeout=30, limits=httpx.Limits(max_connections=args.concurrency + 5))
    login = client.post(f"/auth/demo-login", json={"role": args.role})
    login.raise_for_status()
    payload = {"agent": args.agent, "tool": args.tool, "args": {"ticket_id": "T-LOAD"}}
    latencies: list[float] = []
    statuses: dict[int, int] = {}

    def one() -> tuple[int, float]:
        started = time.perf_counter()
        response = client.post(args.path, json=payload, timeout=30)
        return response.status_code, (time.perf_counter() - started) * 1000

    wall_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = [pool.submit(one) for _ in range(args.requests)]
        for future in as_completed(futures):
            status, ms = future.result()
            statuses[status] = statuses.get(status, 0) + 1
            latencies.append(ms)
    wall = time.perf_counter() - wall_start
    client.close()

    latencies.sort()

    def pct(p: float) -> float:
        return round(latencies[min(len(latencies) - 1, int((len(latencies) - 1) * p))], 1)

    result = {
        "path": args.path, "requests": args.requests, "concurrency": args.concurrency,
        "statuses": statuses, "errors": sum(n for code, n in statuses.items() if code >= 400),
        "throughput_rps": round(args.requests / wall, 1) if wall else None,
        "latency_ms": {
            "min": round(latencies[0], 1), "p50": pct(0.5), "p95": pct(0.95),
            "p99": pct(0.99), "max": round(latencies[-1], 1),
            "mean": round(statistics.fmean(latencies), 1),
        },
        "wall_seconds": round(wall, 2),
        "note": "Measured on one Windows machine over loopback. Not a production benchmark.",
    }
    print(json.dumps(result, indent=2) if args.json else "\n".join(f"{k}: {v}" for k, v in result.items()))


if __name__ == "__main__":
    main()
