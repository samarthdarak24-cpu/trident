# AIGuard — Live Agent End-to-End Test Report

**Date:** 2026-12-15  
**Frontend:** `https://aiguard-web-gw5v.onrender.com`  
**Backend:** `https://aiguard-api-6f3i.onrender.com`

## 1. Live Ollama (`qwen3.5:4b`) End-to-End Run
- **Provider Test**: `POST /api/v1/providers/ollama/test` -> `200 OK`, `status: "connected_tested"`, `"Local Ollama model responded to a live probe request."`.
- **Provider Selection**: `PUT /api/v1/providers/select` (`ollama` / `qwen3.5:4b`) -> `200 OK`.
- **Run ID**: `run-c67f361e`
- **Task**: `"List public GitHub repositories for octocat and summarize security posture"`
- **Execution**: `POST /api/v1/runs` -> `201 Created`, `planner: ollama`, `model: qwen3.5:4b`, `plan mode: local`, `final answer: local`, `tokens: 2904`, `cost: 0`, `duration: 1852 ms`.
  - Step 1: `github_search_repos` -> `ALLOW` (`WITHIN_ASSIGNED_SCOPE`, `req-f82de845`, `exe-45b256e3`, `verified`).
  - Step 2: `create_report` -> `ALLOW` (`WITHIN_ASSIGNED_SCOPE`, `exe-2df25955`, `succeeded`).
- **Persistence**: Reloaded `/app/runs` -> `run-c67f361e` (`Completed`) persisted in PostgreSQL.

## 2. Live OpenRouter (`openrouter/free`) & Security Gateway Tests
- **Multi-Step Run (`run-252a2358`)**: `POST /api/v1/runs` -> `201 Created`, `openrouter/free`, `github_search_repos` (`ALLOW`) + `create_report` (`ALLOW`), `Completed`.
- **Approval Gate (`run-0cb83fb4` / `apr-a555c334`)**: `"Send an email to security@example.com..."` -> `send_email` triggered `REQUIRE_APPROVAL` (`EXTERNAL_EMAIL_APPROVAL`), paused at `Needs approval`. Rejected via `POST /api/v1/approvals/apr-a555c334/reject` -> `200 OK`, zero tool execution.
- **Provider Switch Back**: Restored `ACTIVE: openrouter` (`openrouter/free`, `connected_tested`) via `PUT /api/v1/providers/select` (`200 OK`).
