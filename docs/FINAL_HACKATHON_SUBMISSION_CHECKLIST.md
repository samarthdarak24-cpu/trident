# AIGuard — Final Hackathon Submission Checklist

**Project:** AIGuard — AI Agent Security and Governance Platform  
**Repository:** `https://github.com/samarthdarak24-cpu/trident.git` (`master`)  
**Live Frontend:** `https://aiguard-web-gw5v.onrender.com`  
**Live Backend:** `https://aiguard-api-6f3i.onrender.com`  
**Health Check:** `https://aiguard-api-6f3i.onrender.com/api/v1/system/health`

---

## Grand Finale Submission Requirements

| # | Requirement | Deliverable / Evidence | Status | Notes |
|---|---|---|---|---|
| 1 | **Working Deployed Prototype** | Live React + Vite frontend (`aiguard-web-gw5v.onrender.com`) + FastAPI + PostgreSQL backend (`aiguard-api-6f3i.onrender.com`) | `PASSED` | Verified live (`200 OK`, `mode: fastapi-sqlalchemy-postgresql`, 0 console errors). |
| 2 | **GitHub Repository with Source Code** | `samarthdarak24-cpu/trident` (`master`), `.env.example`, `.gitignore` | `PASSED` | Clean tracked tree; no `.env`, DB files, or tokens committed. |
| 3 | **Installation Instructions (`README.md`)** | [README.md](../README.md) | `PASSED` | Covers Windows/Linux/macOS setup, venv, migrations, seed data, Ollama, OpenRouter, Render. |
| 4 | **System Architecture Documentation** | [docs/ARCHITECTURE.md](ARCHITECTURE.md) | `PASSED` | Includes Mermaid architecture diagram, module map, gateway flow, and limitations. |
| 5 | **Testing & Benchmarking Evidence** | [docs/TESTING_AND_BENCHMARKS.md](TESTING_AND_BENCHMARKS.md) | `PASSED` | Includes automated `pytest`, Vite build, live Render latencies, Security Test Lab (`13/13`), and concurrency results. |
| 6 | **Five-Minute Demonstration Video & Script** | [docs/DEMO_SCRIPT_5_MIN.md](DEMO_SCRIPT_5_MIN.md) | `READY_FOR_MANUAL_RECORDING` | Timed 0:00–5:00 script & pre-recording checklist ready; **manual video recording still required**. |
| 7 | **AI Tools & Open-Source Disclosure** | [docs/AI_USAGE_DISCLOSURE.md](AI_USAGE_DISCLOSURE.md) | `PASSED` | Discloses Antigravity/Gemini coding assistance, OpenRouter, Ollama `qwen3.5:4b`, and open-source stack. |
| 8 | **Security & Privacy Evidence** | Gateway `ALLOW`/`DENY`/`REQUIRE_APPROVAL`, single-use approvals, tenant isolation, SHA-256 audit chain | `PASSED` | Verified via automated tests and live Security Test Lab (`13/13`). |

---

## Known Limitations & Pre-Demo Operational Notes
1. **Demo Video:** No `.mp4` video file is generated automatically; record a ≤ 5:00 screencast following [docs/DEMO_SCRIPT_5_MIN.md](DEMO_SCRIPT_5_MIN.md).
2. **Local Ollama (`qwen3.5:4b`):** Remote Render inference to local Ollama requires the local host, `deploy/ollama_proxy.py`, and HTTPS tunnel to be running. Keep `openrouter/free` (`FREE_ONLY_MODE=true`) as the 24/7 default for evaluators.
3. **External-Credential Connectors:** Gmail OAuth, Resend, and SMTP remain `disconnected` without external credentials; Slack is not implemented.
4. **Demo Login & Credential Hygiene:** `ALLOW_DEMO_LOGIN=true` is intentionally enabled for hackathon evaluator convenience; disable in hardened production and rotate any credentials that were ever exposed outside `.env`.
