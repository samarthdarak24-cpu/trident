# AIGuard — Testing and Benchmarking Evidence

**Environment:**  
- **Live Frontend:** `https://aiguard-web-gw5v.onrender.com` (Render Static Site)  
- **Live Backend:** `https://aiguard-api-6f3i.onrender.com` (Render Free Docker Web Service + Render PostgreSQL, `mode: fastapi-sqlalchemy-postgresql`)  
- **Active Default Provider:** OpenRouter (`openrouter/free`, `FREE_ONLY_MODE=true`)  
- **Local Optional Provider:** Ollama (`qwen3.5:4b` via `deploy/ollama_proxy.py` on `127.0.0.1:11435` + temporary HTTPS tunnel)  
- **Test Date:** 2026-12-16

> **Honest Scope:** All latency and pass-rate numbers below come directly from executed commands and live Render API/browser runs. No synthetic or extrapolated numbers are included. Render free-tier services may exhibit cold-start latency on idle wakeups.

---

## 1. Reproducible Test Commands

```powershell
# Full backend unit, API, CRUD, and security regression suite
.\.venv-agt\Scripts\python.exe -m pytest -q backend/tests

# Targeted API + CRUD + seed tests
.\.venv-agt\Scripts\python.exe -m pytest -q backend/tests/test_api.py backend/tests/test_crud_and_seed.py

# Frontend production build
npm run build --prefix client
```

---

## 2. Automated Test Results

| Suite / Check | Scope | Result | Timing |
|---|---|---|---|
| `pytest -q backend/tests` | Full backend & security regression suite (auth, RBAC, tenant isolation, policies, gateway, approvals, replay/expiry, audit chain, provider manager, Ollama proxy) | **106 passed, 1 skipped** *(1 skipped = Google OAuth integration test requiring external OAuth client credentials)* | 95.69s |
| `pytest -q backend/tests/test_api.py backend/tests/test_crud_and_seed.py` | API contracts, CRUD & idempotent seed verification | **34 passed** | 27.33s |
| `npm run build --prefix client` | Vite 6.4.6 production bundle (`1969` modules) | **Succeeded** (0 errors) | 4.29s |

*(Re-verified after final UI/doc changes in the Grand Finale pass — see Section 6.)*

---

## 3. Live Render API & Agent Benchmarks

Measured directly against `https://aiguard-api-6f3i.onrender.com/api/v1` on 2026-12-16:

| Benchmark | Sample / Request | HTTP Status | Measured Latency | Observed Outcome |
|---|---|---|---|---|
| **API Health Check** (`GET /system/health`) | 5 sequential requests | 5/5 `200 OK` | `449.9 ms`, `446.7 ms`, `2081.9 ms`, `557.8 ms`, `313.3 ms` (**avg: 769.9 ms**, min: `313.3 ms`, max: `2081.9 ms`) | `status: "ok"`, `database: "healthy"`, `policy_engine: "healthy"` |
| **Demo Auth Login** (`POST /auth/demo-login`) | 1 admin demo login | `200 OK` | `320.9 ms` | Issued session + Bearer token fallback |
| **Concurrent Policy Reads** (`GET /policies`) | 5 concurrent threads (`ThreadPoolExecutor`) | 5/5 `200 OK` | `366.0 ms`, `669.5 ms`, `669.7 ms`, `562.6 ms`, `662.2 ms` (**avg: 586.0 ms**) | 0 errors or lock contention |
| **OpenRouter Provider Probe** (`POST /providers/openrouter/test`) | 1 live inference check (`openrouter/free`) | `200 OK` | `3,485.7 ms` | `connected_tested` |
| **Live Agent Run (OpenRouter)** (`POST /runs`, `run-70c37458`) | OWASP LLM Top 10 GitHub lookup (`github_repo_info`) | `201 Created` | `35,860.8 ms` end-to-end HTTP (`2,250 ms` server `duration_ms`) | `COMPLETED`, 2 `ALLOW` tool calls (`pol-readonly v5`), 2 verified receipts |
| **Live Agent Run (Ollama `qwen3.5:4b`)** (`run-3bc8403f`) | GitHub README lookup (`github_get_readme`) when local proxy + tunnel active | `201 Created` | `1,291 ms` execution | `COMPLETED`, `ALLOW` / `verified` *(requires local host + tunnel online)* |
| **Audit Hash-Chain Verify** (`POST /audit/verify`) | Full tenant audit chain (`256` events) | `200 OK` | `406.5 ms` | `ok: True`, `checked: 256` |
| **Security Test Lab** (`POST /security-tests/run`, `run-303ce8d4`) | All 13 security scenarios (ALLOW, DENY, REQUIRE_APPROVAL, Group F deny-export, prompt injection, isolation) | `200 OK` | `16,906.7 ms` HTTP (`15,656 ms` server `duration_ms`) | **13/13 passed (100%)** |

---

## 4. Functional & Security Scenario Coverage

| Scenario | Test Method | Result | Evidence |
|---|---|---|---|
| Simple & single-tool agent task | Live Render (`POST /runs`) | `PASSED` | `run-f73eb868`, `run-70c37458` (`COMPLETED`) |
| Multi-step task | Live Render (`POST /runs`) | `PASSED` | `run-770bd33d` (`COMPLETED`, `3,155 ms`) |
| Invalid input (`POST /runs` missing `instruction`) | Live Render API | `PASSED` | HTTP `400`: `"Task instruction must be 1-4000 characters."` |
| Malformed model output / Provider failure | Backend `pytest` | `PASSED` | Covered in `backend/tests/` provider/runtime tests |
| Empty search results (GitHub) | Live & backend `pytest` | `PASSED` | Graceful empty-list handling without crash |
| Concurrent requests (5x parallel `GET /policies`) | Live Render API | `PASSED` | 5/5 `200 OK` (`366–670 ms`) |
| `ALLOW` + execution receipt | Live Render (`run-70c37458`) | `PASSED` | `github_repo_info` `ALLOW`, `2` receipts |
| `DENY` (Group F `deny-export`, 0 side effects) | Live Render (`run-b3133be5`) + Lab | `PASSED` | `BULK_EXPORT_PROHIBITED`, 0 approvals, 0 executions |
| `REQUIRE_APPROVAL` + rejection (0 side effects) | Live Browser (`/app/gateway` + `/app/approvals`) | `PASSED` | `apr-a187b83b` rejected; tool invocation count unchanged |
| Approval replay / argument tampering | Backend `pytest` + Security Lab | `PASSED` | `409 Conflict` on replay; hash mismatch blocks modified args |
| Cross-tenant isolation | Live + `pytest` (`fb4f560`) | `PASSED` | Cross-tenant IDs return `404`/`403` |
| Audit hash-chain verification | Live Render (`POST /audit/verify`) | `PASSED` | `ok: True`, `256` events checked |
| Persistence across browser refresh | Live Browser (`aiguard-web-gw5v.onrender.com`) | `PASSED` | Policies, agents, tools, runs, and approvals persist in PostgreSQL |

---

## 5. Limitations
- **Render Free-Tier Variance:** Cold starts and shared CPU on Render free tier explain the `2,081.9 ms` health outlier and `~35.8s` end-to-end OpenRouter run latency (dominated by upstream LLM inference).
- **Ollama Availability:** Remote Render inference with `qwen3.5:4b` is only available when the developer's local machine, `deploy/ollama_proxy.py`, and temporary `localhost.run` tunnel are running.
- **External Integrations:** Gmail OAuth, Resend, and SMTP tests are `BLOCKED` by missing external credentials in the live demo environment.
