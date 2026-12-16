# AIGuard — Authentication & Session Security Report

**Date:** 2026-12-16  
**Live Frontend:** `https://aiguard-web-gw5v.onrender.com`  
**Live Backend:** `https://aiguard-api-6f3i.onrender.com`  
**Database:** Render PostgreSQL (`aiguard-db`, `mode: fastapi-sqlalchemy-postgresql`)

---

## 1. Authentication Architecture Summary
- **Password Hashing:** Argon2id (`PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1, hash_len=32, salt_len=16)`) in `backend/app/core/security.py`. Plaintext passwords are never stored.
- **Server-Side Sessions:** Opaque 256-bit `secrets.token_urlsafe(32)` tokens persisted in PostgreSQL `sessions` table as SHA-256 `token_hash` with `expires_at` (`SESSION_HOURS=8`), `revoked_at`, `ip`, and `user_agent`.
- **Cookie & Cross-Site Render Support:**
  - `HttpOnly=True`, `Secure=True` (`COOKIE_SECURE=true` in Render), `SameSite=none` (`COOKIE_SAMESITE=none` in Render), `path="/"`.
  - Exact CORS origin (`CLIENT_ORIGIN=https://aiguard-web-gw5v.onrender.com`, `allow_credentials=True`).
  - `Authorization: Bearer` fallback (`sessionStorage`) for browsers on `*.onrender.com` (Public Suffix List) that block third-party cookies.
- **CSRF & Origin Protection:** Mutating requests (`POST`, `PATCH`, `PUT`, `DELETE`) enforce `Origin` validation in `backend/app/main.py` (`403` for disallowed origins, with CORS headers only for allowed origins).
- **Session Refresh & Reuse Detection:** `POST /api/v1/auth/refresh` rotates the active session token (`rotate_session`), revokes the prior token, and if a revoked token is replayed, revokes **all** active sessions for that user and logs `auth.refresh_reuse_detected` (`DENY`).
- **Brute-Force Protection:** `request_guard` in `backend/app/main.py` enforces a strict `15` requests/minute limit on `/auth/login`, `/auth/register`, `/auth/forgot-password`, and `/auth/reset-password` (outside `test` env).
- **Expired Session Cleanup:** `cleanup_expired_sessions(db)` runs safely during backend startup (`lifespan`) without affecting active sessions.

---

## 2. Demo Accounts & Post-Hackathon Shutdown

| Account | Role | Scope | Availability |
|---|---|---|---|
| `admin@aiguard.demo` | `admin` | Full tenant (`org-1`) policy, agent, tool, approval, audit, and Security Test Lab | Enabled when `ALLOW_DEMO_LOGIN=true` |
| `analyst@aiguard.demo` | `analyst` | Read-only audit, reports, and Security Test Lab | Enabled when `ALLOW_DEMO_LOGIN=true` |
| `approver@aiguard.demo` | `approver` | Review and decide pending approvals | Enabled when `ALLOW_DEMO_LOGIN=true` |
| `evaluator@aiguard.eval` | `evaluator` | Isolated evaluator workspace (`EVALUATOR_ORG_NAME`) via `POST /auth/evaluator-login` | Enabled when `ALLOW_EVALUATOR_LOGIN=true` |

### Post-Hackathon Shutdown Procedure
1. In Render Dashboard → `aiguard-api` → **Environment**, set `ALLOW_DEMO_LOGIN=false` (and `ALLOW_EVALUATOR_LOGIN=false` if desired).
2. Save and redeploy `aiguard-api` — `/api/v1/auth/demo-login` immediately returns `403 "Demo login is disabled in production."`.

---

## 3. Feature Verification Status

| Feature / Control | Evidence | Status |
|---|---|---|
| Argon2id password hashing & generic `401` errors | `backend/app/core/security.py`, `auth.py`, `test_api.py` | `PASSED` |
| Auth brute-force rate limit (`15/min`) + CORS on errors | `backend/app/main.py`, `test_unhandled_500_includes_cors_only_for_allowed_origins` | `FIXED_AND_RETESTED` |
| `HttpOnly`, `Secure`, `SameSite` session cookies + Origin check | `security.py`, `main.py`, `test_session_refresh_rotation_reuse_detection_and_cleanup` | `PASSED` |
| Session refresh rotation & reuse detection (`POST /auth/refresh`) | `auth.py`, `client/src/lib/api.js` (single-flight), `test_session_refresh_rotation_reuse_detection_and_cleanup` | `FIXED_AND_RETESTED` |
| PostgreSQL session persistence & expired cleanup | `models.py` (`sessions`), `cleanup_expired_sessions` in `main.py` | `FIXED_AND_RETESTED` |
| Logout (`POST /auth/logout`), `logout-all`, password-change revocation | `auth.py`, `test_profile_update_and_password_change` | `PASSED` |
| Frontend bootstrap (`AuthContext` loading guard) & Argon2id label | `AuthContext.jsx`, `App.jsx`, `Login.jsx` | `FIXED_AND_RETESTED` |
| Demo accounts & RBAC / tenant isolation | `services.py`, `test_platform.py`, live Render browser tests | `PASSED` |

---

## 4. Automated Test Results
- **Full Backend Suite (`pytest -q backend/tests`):** **107 passed, 1 skipped in 80.86s** (`1 skipped` = Google OAuth integration test requiring external OAuth client credentials).
- **Frontend Production Build (`npm run build --prefix client`):** **Succeeded in 16.38s** (`1969` modules transformed).
