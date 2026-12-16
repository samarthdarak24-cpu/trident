# AIGuard — Live Feature Test Matrix

**Date:** 2026-12-16  
**Target:** `https://aiguard-web-gw5v.onrender.com` / `https://aiguard-api-6f3i.onrender.com`

| Feature | Seed Data | Create | Read | Update | Delete/Archive | API | UI | Persistence | Security | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Landing & `#demo` (`/`) | N/A | N/A | `200` | N/A | N/A | `POST /gateway/demo` `200` | `ALLOW`/`DENY` cards | N/A | Read-only preview | **PASSED** |
| Auth & Bearer Session (`/login`) | 4 demo/eval users | Session `200` | `/auth/me` `200` | Profile/Password | `POST /auth/logout` | `200` | `0` 401s | Reload persists | `HttpOnly` + Bearer | **PASSED** |
| Dashboard (`/app`) | `org-1` metrics | N/A | Summary/Trends | N/A | N/A | `200` | Charts + KPIs | Reload persists | Tenant-scoped | **PASSED** |
| AI Agent Runs (`/app/runs`) | `AIGuardAgent` | `POST /runs` `201` | Run + Events | Lifecycle | Cancel | `201`/`200` | `run-f73eb868`, `run-3bc8403f` | Reload persists | Gateway-governed | **PASSED** |
| Agent Workspace (`/app/workspace`) | `WorkspaceBot` | `thr-5a5db637` `201` | Threads `200` | N/A | `DELETE` `200` | `201`/`200` | Step cards | Reload persists | `Tools` gated | **PASSED** |
| Security Gateway (`/app/gateway`) | 6 presets | `POST /gateway/execute` | Requests `200` | N/A | N/A | `200` | `ALLOW`/`DENY`/`REQUIRE_APPROVAL` | Reload persists | Deterministic policy | **PASSED** |
| Policies (`/app/policies`) | 5 core + tenant | `pol-a9bc9766` `201` | List + History | `PATCH` `200` (`v3`) | Deactivate `200` (`v4`) | `201`/`200` | Create/Edit/Test/History | Reload persists | Tenant-isolated | **FIXED_AND_RETESTED** |
| Approvals (`/app/approvals`) | Seeded history | Via gateway | Queue + History | Reject/Approve `200` | N/A | `200` | `apr-626755d3` / `apr-cbe3f0b4` | Reload persists | Single-use, `409` replay | **FIXED_AND_RETESTED** |
| Tools (`/app/tools`) | 14 tools | `tool-a9ef9e3d` `201` | List `200` | Toggle `200` | Disable `200` | `201`/`200` | Immediate refresh | Reload persists | Tenant-scoped | **FIXED_AND_RETESTED** |
| Audit Logs (`/app/audit`) | Chained events | Appended | Search/Filter | N/A | N/A | `200` | `Verify chain` `ok: true` | Reload persists | SHA-256 hash chain | **PASSED** |
| Reports (`/app/reports`) | Aggregated | N/A | Summary `200` | N/A | Export JSON/CSV `200` | `200` | Downloads verified | Reload persists | Tenant-scoped | **PASSED** |
| Security Test Lab (`/app/tests`) | 13 scenarios | `run-68ae3bf3` `200` | Runs `200` | N/A | N/A | `200` | `13/13` passed | Reload persists | Fails closed | **PASSED** |
| Evaluator (`/app/evaluator`) | 9 scenarios | `run-b3133be5` `201` | Scenarios `200` | N/A | Reset `200` | `201`/`200` | Group F `DENY` | Reload persists | Isolated `org-8349edb2` | **PASSED** |
| Agents (`/app/agents`) | 7 agents | `agt-7463cc65` `201` | List `200` | `PATCH` `200` | Disable `200` | `201`/`200` | Create/Edit/Disable | Reload persists | Tenant-scoped | **PASSED** |
| Providers (`/app/providers`) | 3 AI + 7 svc | N/A | Status `200` | `PUT /select` | N/A | `200` | OpenRouter/Gemini/Ollama | Reload persists | `FREE_ONLY_MODE=true` | **PASSED** |
| Connectors (`/app/connectors`) | GitHub PAT | `POST /connect` | Registry `200` | `POST /test` | `POST /disconnect` | `200` | GitHub `connected_tested` | Reload persists | Fernet-encrypted | **PASSED** |
| Gmail / Resend / Slack / Browser | Disconnected | N/A | Status `200` | N/A | N/A | `200` | Honest labels | N/A | Blocked/Not impl | **BLOCKED_BY_CREDENTIALS** |
| Settings (`/app/settings`) | Admin profile | N/A | Health `200` | Theme/Profile | N/A | `200` | Accurate DB mode label | Reload persists | Role capabilities | **FIXED_AND_RETESTED** |
