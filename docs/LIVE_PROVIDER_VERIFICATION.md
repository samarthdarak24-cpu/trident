# AIGuard — Live Provider Verification

**Date:** 2026-12-15 (No secret values recorded.)

| Variable / Provider | Service | Configured | Auth / Connectivity | Functionality Result | Status | Notes |
|---|---|---|---|---|---|---|
| `OPENROUTER_API_KEY` (`openrouter/free`) | `aiguard-api` | Yes | `GET /api/v1/auth/key` -> `200 OK` | `POST /api/v1/providers/openrouter/test` -> `200` (`connected_tested`); live runs `run-252a2358`, `run-0cb83fb4` | `FUNCTIONALITY_TEST_PASSED` | Active 24/7 cloud default (`FREE_ONLY_MODE=true`) |
| `OLLAMA_BASE_URL` + `OLLAMA_AUTH_TOKEN` (`qwen3.5:4b`) | `aiguard-api` -> Proxy -> Local Ollama | Yes | `GET /api/tags` -> `401` unauth, `200` auth (`['qwen3.5:4b']`); `/api/pull` -> `403` | `POST /api/v1/providers/ollama/test` -> `200` (`connected_tested`); live run `run-c67f361e` `Completed` | `FUNCTIONALITY_TEST_PASSED` | Works while local proxy & HTTPS tunnel are running |
| `GEMINI_API_KEY` (`gemini-3.8-flash`) | `aiguard-api` | Yes | `GET /v1beta/models` -> `200 OK` | `POST /api/v1/providers/gemini/test` -> `503 UNAVAILABLE` (model high-demand spike) | `CONNECTED_TESTED` | Key valid; live probe hit temporary upstream `503` |
| `GOOGLE_API_KEY` | `aiguard-api` | Yes | `GET /v1beta/models` -> `403 PERMISSION_DENIED` | N/A (`GeminiProvider` uses `GEMINI_API_KEY`) | `AUTHENTICATION_FAILED` | Google Cloud key lacks Generative Language API permission |
| `RESEND_API_KEY` / `RESEND_FROM_EMAIL` | `aiguard-api` | Key Yes / From Empty | `GET /domains` -> `401 restricted_api_key` (send-only) | Not sent (no real email without permission; `RESEND_FROM_EMAIL` unset) | `BLOCKED_BY_EXTERNAL_CONFIGURATION` | Add verified `RESEND_FROM_EMAIL` to enable sending |
| `GITHUB_TOKEN` | `aiguard-api` | Empty | Public GitHub API works without token | `github_search_repos` & `github_research_readme` succeeded live | `CONNECTED_TESTED` | Optional token raises rate limits |
| `GOOGLE_CLIENT_ID` / `SECRET` (Gmail OAuth) | `aiguard-api` | Empty | Disconnected | N/A | `MISSING` | Requires Google OAuth client credentials |
