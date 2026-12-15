# AIGuard — Render Environment Variables

All environment variables read by `client/` and `backend/app/core/config.py`. **Never commit real secrets to Git.**

| Variable | Service | Secret | Required | Dev Example | Production Config | Fails If Missing |
|---|---|---|---|---|---|---|
| `VITE_API_URL` | `aiguard-web` | No (public build-time) | Yes | `http://localhost:9000` | `render.yaml` (`https://aiguard-api-6f3i.onrender.com`) | Frontend calls relative `/api/v1` on static site -> 404/405 |
| `DATABASE_URL` | `aiguard-api` | Yes | Yes | `sqlite:///./data/aiguard.db` | `render.yaml` `fromDatabase: aiguard-db` | Falls back to ephemeral SQLite (blocked in prod mode) |
| `AIGUARD_ENV` | `aiguard-api` | No | Yes | `development` | `render.yaml` (`development` for demo; `production` for strict) | Defaults to `development` |
| `CLIENT_ORIGIN` | `aiguard-api` | No | Yes | `http://localhost:8000` | `render.yaml` (`https://aiguard-web-gw5v.onrender.com`) | Browser CORS blocks API requests |
| `COOKIE_SECURE` | `aiguard-api` | No | Yes (HTTPS) | `false` | `render.yaml` (`"true"`) | Cross-site `SameSite=None` cookie rejected by browser |
| `COOKIE_SAMESITE` | `aiguard-api` | No | Yes (cross-site) | `lax` | `render.yaml` (`none`) | Cross-site session cookie blocked after login |
| `ENCRYPTION_KEY` | `aiguard-api` | Yes | Yes (prod) | empty | `render.yaml` `generateValue: true` | Connector token encryption disabled / prod guard fails |
| `ANCHOR_KEY` | `aiguard-api` | Yes | Yes (prod) | `dev-anchor-key-...` | `render.yaml` `generateValue: true` | Audit anchor signing fails in prod |
| `ALLOW_DEMO_LOGIN` | `aiguard-api` | No | Demo only | `true` | `render.yaml` (`"true"` for hackathon demo; `"false"` in prod) | Demo login buttons disabled |
| `FREE_ONLY_MODE` | `aiguard-api` | No | Yes | `true` | `render.yaml` (`"true"`) | Paid model guard disabled |
| `ACTIVE_AI_PROVIDER` | `aiguard-api` | No | Yes | `gemini` / `ollama` | `render.yaml` (`openrouter`) | Defaults to `gemini` |
| `OPENROUTER_MODEL` | `aiguard-api` | No | Yes (OpenRouter) | `openrouter/free` | `render.yaml` (`openrouter/free`) | Defaults to `openrouter/free` |
| `OPENROUTER_API_KEY` | `aiguard-api` | Yes | Yes (live AI) | empty | Render Dashboard (`sync: false`) | OpenRouter marked unconfigured; sandbox planner used |
| `GEMINI_API_KEY` | `aiguard-api` | Yes | Optional | empty | Render Dashboard (`aiguard-api` Env) | Gemini marked unconfigured |
| `GEMINI_MODEL` | `aiguard-api` | No | Optional | `gemini-3.8-flash` | Render Dashboard (`gemini-3.8-flash`) | Uses default model |
| `GEMINI_FREE_TIER_CONFIRMED` | `aiguard-api` | No | Optional | `false` | Render Dashboard (`true`) | Gemini blocked when `FREE_ONLY_MODE=true` |
| `GOOGLE_API_KEY` | `aiguard-api` | Yes | Optional | empty | Render Dashboard (`aiguard-api` Env) | Optional Google API key |
| `GITHUB_TOKEN` | `aiguard-api` | Yes | Optional | empty | Render Dashboard (`sync: false`) | Uses unauthenticated GitHub rate limits (60 req/hr) |
| `RESEND_API_KEY` | `aiguard-api` | Yes | Optional | empty | Render Dashboard (`aiguard-api` Env) | Outbound Resend email disabled |
| `RESEND_FROM_EMAIL` | `aiguard-api` | No | Optional | empty | Render Dashboard (needed with `RESEND_API_KEY`) | `resend_configured` remains false |
| `ENABLE_BROWSER` | `aiguard-api` | No | No | `false` | `render.yaml` (`"false"`) | Browser tools disabled in cloud image |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI` | `aiguard-api` | Yes | Optional | empty | Render Dashboard | Gmail OAuth remains disconnected |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` / `SMTP_FROM` | `aiguard-api` | Yes | Prod only | empty | Render Dashboard (required if `AIGUARD_ENV=production`) | Production startup guard refuses boot |
