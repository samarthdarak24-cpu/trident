# AIGuard — Live Ollama Setup (Authenticated Proxy + Tunnel)

## Architecture
`Public AIGuard Frontend (aiguard-web)` -> `Render FastAPI Backend (aiguard-api)` -> `HTTPS Tunnel` -> `Local Authenticated Proxy (127.0.0.1:11435)` -> `Local Ollama (127.0.0.1:11434, qwen3.5:4b)`

## Security Controls (`deploy/ollama_proxy.py`)
- Binds strictly to `127.0.0.1` (default port `11435`).
- Requires `Authorization: Bearer <OLLAMA_AUTH_TOKEN>` using `hmac.compare_digest` (constant-time).
- Allows only `GET /health` (no secrets), `GET /api/tags`, and `POST /api/chat`. Rejects `/api/pull`, `/api/delete`, `/api/create`, `/api/copy`, `/api/push` with `403`.
- Enforces payload size limit (`256 KB` default -> `413`), concurrency limit (`4`), and upstream timeout (`120s` -> `504`). Never logs request bodies or auth headers.

## Windows Startup Commands
1. **Generate a token** (once, store outside Git):
   ```powershell
   .\.venv-agt\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(36))"
   ```
2. **Start the local proxy**:
   ```powershell
   $env:OLLAMA_AUTH_TOKEN = "<your-generated-token>"
   $env:OLLAMA_PROXY_PORT = "11435"
   .\.venv-agt\Scripts\python.exe deploy\ollama_proxy.py
   ```
3. **Start an HTTPS tunnel** (for short hackathon demos):
   ```powershell
   ssh -o StrictHostKeyChecking=no -o ServerAliveInterval=30 -R 80:127.0.0.1:11435 nokey@localhost.run
   ```
   *(Or `cloudflared tunnel --url http://127.0.0.1:11435` when `trycloudflare.com` DNS is available. For 24/7 production, migrate to a named Cloudflare Tunnel with Access or a dedicated GPU host.)*
4. **Update Render `aiguard-api` Environment**:
   - `OLLAMA_BASE_URL` = `https://<your-tunnel-host>` (no trailing `/api`)
   - `OLLAMA_MODEL` = `qwen3.5:4b`
   - `OLLAMA_AUTH_TOKEN` = `<your-generated-token>`
   - `OLLAMA_TIMEOUT_SECONDS` = `120`
5. **Verify & Switch**: Open `https://aiguard-web-gw5v.onrender.com/app/providers` -> **Test connection** on Ollama -> **Use this provider**. Switch back to `openrouter` (`openrouter/free`) when shutting down your laptop.
6. **Stop / Rotate**: Press `Ctrl+C` in the tunnel and proxy terminals; to rotate, generate a new `OLLAMA_AUTH_TOKEN`, restart the proxy, and update `OLLAMA_AUTH_TOKEN` in Render.
