# AIGuard — Production AI Provider & Integration Status

**Date:** 2026-12-15  
**Mode:** `FREE_ONLY_MODE=true`  
**Active Cloud Provider:** `openrouter` (`openrouter/free`)

## 1. AI Providers
| Provider | Environment | Status Classification | Notes |
|---|---|---|---|
| **OpenRouter (`openrouter/free`)** | Render (`aiguard-api`) | **IMPLEMENTED AND LIVE-TESTED** | `OPENROUTER_API_KEY` set in Render; `Test connection` returned `connected_tested`; live agent runs `run-252a2358` and `run-0cb83fb4` planned via `openrouter/free`. |
| **Gemini (`gemini-3.8-flash`)** | Render (`aiguard-api`) | **IMPLEMENTED BUT NOT LIVE-TESTED** | `GEMINI_API_KEY`, `GEMINI_MODEL`, and `GEMINI_FREE_TIER_CONFIRMED=true` set in Render; active provider remains `openrouter`. |
| **Ollama (`qwen3.5:4b`)** | Local dev only | **LOCAL ONLY (NOT IN CLOUD)** | `http://localhost:11434` is not reachable from Render containers; kept for local development only. |

## 2. External & Platform Integrations
| Integration | Status Classification | Notes |
|---|---|---|
| **GitHub Public API** | **IMPLEMENTED AND LIVE-TESTED** | `github_search_repos` and `github_research_readme` executed live against `api.github.com` in Render runs (`GITHUB_TOKEN` optional/unset). |
| **Native Policy Engine & Gateway** | **IMPLEMENTED AND LIVE-TESTED** | Authoritative `ALLOW`, `DENY`, `REQUIRE_APPROVAL`, single-use argument-bound approvals, and SHA-256 audit chain verified live. |
| **PostgreSQL 18 (`aiguard-db`)** | **IMPLEMENTED AND LIVE-TESTED** | Persistent storage across page reloads and deploys verified. |
| **Resend Email** | **BLOCKED BY MISSING CREDENTIALS** | `RESEND_API_KEY` is set on Render, but `RESEND_FROM_EMAIL` is empty (`resend_configured` requires both). |
| **Google Workspace / Gmail** | **BLOCKED BY MISSING CREDENTIALS** | `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` not configured (OAuth disconnected). |
| **Browser Automation** | **DISABLED IN CLOUD** | `ENABLE_BROWSER=false` in `render.yaml`. |
| **MCP / Slack** | **BLOCKED BY MISSING CREDENTIALS** | Disconnected until server/webhook credentials are configured. |
| **Synthetic CRM/Email Tools** | **SIMULATED OR SANDBOX ONLY** | `send_email`, `export_customers`, `get_ticket`, etc. operate on synthetic/simulator records only. |
