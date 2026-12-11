# EXISTING PROJECT AUDIT

Inspected before any change. Repository: `C:\Users\darak\Downloads\trident` (not a Git repository at audit time).

## Stack found

| Area | Finding |
|---|---|
| Frontend | React 18.3 + Vite 6 + Tailwind 3.4 + framer-motion 11 + lucide-react + react-router-dom 6.28. Plain **JavaScript/JSX**, not TypeScript. Custom SVG charts, not Recharts. No shadcn, no TanStack Query. |
| Backend (pre-existing) | Express 4.21 + bcryptjs + jsonwebtoken + cookie-parser + cors. Persistence is a single JSON file (`server/data/store.json`). |
| Database | None. No PostgreSQL, no ORM, no migrations. |
| Auth | bcrypt passwords, signed JWT in an HttpOnly `ag_token` cookie (8 h), demo-login endpoint, server-side RBAC. |
| Tests | `node --test` API suite for the Express server. |
| Git | No repository, no history. |

## Routes found (frontend)

Public: `/`, `/login`, `/how-it-works`, `/platform`, `/roles`, `/pricing`, `/faq`.
Console: `/app` (Overview), `/app/gateway`, `/app/agents`, `/app/tools`, `/app/policies`,
`/app/approvals`, `/app/tests`, `/app/audit`, `/app/reports`, `/app/users`, `/app/settings`, `/app/help`.

## Feature classification

| Feature | Class | Evidence |
|---|---|---|
| 19 frontend pages and routing | **Implemented and working** | All pages in `client/src/pages`, every route in `App.jsx` |
| Shared design system / dark mode / responsive shell | **Implemented and working** | `ui.jsx`, `Shell.jsx`; mobile screenshots at 390 px |
| API client covering every page | **Implemented and working** | `client/src/lib/api.js`; 41 call sites, all resolved |
| Express API surface | **Implemented and working** | 44 routes: auth, gateway, registry, policies, approvals, audit, reports, tests, users |
| Deterministic core policy engine | **Implemented and working** | 5 `pol-*` rules, documented precedence, fail-closed |
| Custom policy enforcement | **Partially implemented** | Custom drafts are stored/versioned/audited but do not drive the evaluator |
| Approvals | **Partially implemented** | Argument hash, expiry, single use, replay rejection, re-evaluation; no dual control |
| Audit hash chain | **Partially implemented** | Local SHA-256 chain + verification; no external anchoring |
| Persistence | **Mocked/limited** | JSON file, single process, no transactions or migrations |
| Password hashing | **Implemented, not to target spec** | bcrypt (target: Argon2id) |
| Sessions | **Implemented, not to target spec** | Stateless JWT (target: server-managed sessions) |
| Notifications | **Missing** | Shell derives a popover from approvals + summary |
| Real-time dashboard (SSE/WS) | **Missing** | Request/response only |
| MCP integration | **Missing** | No MCP SDK usage |
| OpenAI Agents SDK integration | **Missing** | No agent runtime |
| Microsoft Agent Governance Toolkit | **Missing** | Not installed |
| Relational database + Alembic | **Missing** | No SQL database |
| PostgreSQL/Docker | **Missing** | No Compose file |
| GitHub Actions | **Missing** | No `.github` |
| TypeScript / shadcn / TanStack / Recharts | **Missing by design** | Existing JS frontend is preserved per instruction |
| Git history | **Missing** | Workspace is not a Git repository |
| Frontend end-to-end/browser tests | **Missing** | Only visual screenshot checks |

## Broken items found

None at audit time: the client build passed and the Express API tests passed. The known weaknesses were scope
limits (JSON store, custom policies not enforced), not breakage.

## Decision taken

1. **Preserve the React frontend exactly** (layout, pages, visual language). Only its API target matters.
2. Add a **new FastAPI backend** under `backend/` implementing the same `/api/v1` contract plus the requested
   production-oriented modules (sessions, Argon2id, relational models, migrations, governance adapter, agents).
3. Keep the Express server in `server/` as **legacy reference** until the FastAPI backend is verified against the
   frontend. Do not run both on port 9000.
