# AIGuard — Five-Minute Hackathon Demonstration Script

**Target Duration:** ≤ 5:00 minutes  
**Live URL:** `https://aiguard-web-gw5v.onrender.com`  
**Active Default Provider:** OpenRouter (`openrouter/free`, `FREE_ONLY_MODE=true`)  
**Recording Status:** `READY_FOR_MANUAL_RECORDING` *(no video file recorded yet; follow the checklist below to record)*

---

## Pre-Recording Checklist
1. Open an incognito/clean browser window at `1440×900` (or `1280×800`) on `https://aiguard-web-gw5v.onrender.com`.
2. Close any tabs or terminal windows containing `.env`, API keys, `OLLAMA_AUTH_TOKEN`, or `Authorization: Bearer` headers.
3. Verify `https://aiguard-api-6f3i.onrender.com/api/v1/system/health` returns `200 OK` (`status: "ok"`) before hitting record.
4. Keep a backup terminal ready (optional) showing `pytest -q backend/tests` results for the 4:15 Engineering segment.

---

## Timed Script (0:00 – 5:00)

### 0:00–0:35 — The Real-World Problem
- **Screen:** Homepage (`https://aiguard-web-gw5v.onrender.com/`)
- **Action:** Show the hero section and problem overview.
- **Presenter Says:**
  > "Autonomous AI agents can now search repositories, query internal records, and call external APIs. The problem is that when an LLM decides which tool to call, nothing stops it from overstepping permissions, exporting sensitive data, or acting on a prompt injection—unless an independent security layer sits between the model and execution."

### 0:35–1:05 — The AIGuard Solution
- **Screen:** Scroll briefly on `/` or open `/app/gateway` architecture summary.
- **Action:** Highlight the core principle: *AI proposes; AIGuard enforces*.
- **Presenter Says:**
  > "That is AIGuard. In AIGuard, the AI model only proposes a structured plan. Every single tool call is intercepted by our server-side Security Gateway, which validates arguments against JSON schemas, evaluates tenant-isolated policies, and returns one of three deterministic decisions: ALLOW, DENY, or REQUIRE_APPROVAL."

### 1:05–1:40 — Website & Live Dashboard
- **Screen:** Click **Demo Login** → sign in as **Security Admin** (`admin@aiguard.demo`) → Dashboard (`/app`).
- **Action:** Point out the sidebar navigation, live provider badge (`openrouter/free`), active policies, and recent runs/audit counters.
- **Presenter Says:**
  > "Signing in as Security Admin brings us to the AIGuard console. Here we see real-time gateway metrics, active policies, connected providers—OpenRouter free-tier running 24/7 plus optional local Ollama—and full tenant-isolated audit tracking."

### 1:40–2:35 — Real AI Agent Execution (ALLOW)
- **Screen:** Navigate to **AI Agent Runs** (`/app/runs`).
- **Action:** Submit a safe task:
  `"Find a public GitHub repository related to AI agent security using github_repo_info and summarize its main security features."`
- **Visible Result:** Run transitions `VALIDATING → PLANNING → RUNNING → VERIFYING → COMPLETED`. Tool call (`github_repo_info` or `github_search_repos`) shows `ALLOW` and a verified execution receipt; final answer summarizes the real repository.
- **Presenter Says:**
  > "Let's submit a real natural-language task. The OpenRouter model plans the task and requests `github_repo_info`. AIGuard's gateway evaluates the policy, returns `ALLOW`, executes the GitHub tool once, verifies the result with a receipt, and streams every lifecycle event live."
- **If Live Provider Fails / Rate-Limits:** Open a previously completed run in the Run History list (e.g., `run-f73eb868` or `run-770bd33d`) to show the exact persisted plan, gateway decision, receipt, and final answer, and note the live rate-limit honestly.

### 2:35–3:35 — Security Enforcement (DENY & REQUIRE_APPROVAL)
- **Screen:** **Security Gateway** (`/app/gateway`) and **Approvals** (`/app/approvals`).
- **Action 1 (DENY):** On `/app/gateway`, submit a prohibited bulk export action (or run Group F `deny-export`). Show `DENY` (`BULK_EXPORT_PROHIBITED`) and verify the tool invocation counter stays at `0`.
- **Action 2 (REQUIRE_APPROVAL + Rejection):** Submit a sensitive action such as `send_email` with `WorkspaceBot`. Show `REQUIRE_APPROVAL`, open `/app/approvals`, inspect **Why this was paused**, and click **Reject**. Confirm the tool's invocation count does **not** increment.
- **Presenter Says:**
  > "Now watch what happens when an agent attempts a prohibited bulk export: AIGuard blocks it with `DENY` before the tool ever runs—zero side effects. For sensitive actions like `send_email`, AIGuard pauses execution with `REQUIRE_APPROVAL`. In the Approval Center, a human reviewer sees the exact reason and arguments; if we reject it, the protected tool is never invoked."

### 3:35–4:15 — Audit Chain & Security Test Lab
- **Screen:** **Audit Logs** (`/app/audit`) → **Security Test Lab** (`/app/tests`).
- **Action:** Click **Verify chain** on `/app/audit` to show `ok: true` hash-chain verification. Then switch to `/app/tests` and click **Run all scenarios** (or show the latest `13/13` pass result).
- **Presenter Says:**
  > "Every decision—allow, deny, or approval—is written to an append-only, SHA-256 hash-chained audit log that can be verified on demand. And in the Security Test Lab, we continuously verify all 13 security scenarios—including prompt injection, exact-argument approval binding, replay rejection, and cross-tenant isolation."

### 4:15–4:45 — Architecture & Engineering Evidence
- **Screen:** Brief terminal or `docs/ARCHITECTURE.md` / `docs/TESTING_AND_BENCHMARKS.md` view.
- **Action:** Highlight React + Vite, FastAPI, Render PostgreSQL, 106 passing backend tests, and provider flexibility (`openrouter/free` + local `qwen3.5:4b` via authenticated proxy).
- **Presenter Says:**
  > "Under the hood, AIGuard is built with React, Vite, FastAPI, and PostgreSQL on Render, backed by over 100 automated backend and security regression tests. It supports both cloud free-tier models via OpenRouter and local inference via Ollama behind an authenticated proxy."

### 4:45–5:00 — Conclusion
- **Screen:** Return to `/app` Dashboard or `/`.
- **Presenter Says:**
  > "AIGuard makes AI agents practical for real organizations by ensuring that AI intelligence never bypasses deterministic security, human oversight, or verifiable auditability. Thank you."
