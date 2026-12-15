"""Application configuration (environment driven, no secrets in code)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/
REPO_ROOT = BASE_DIR.parent


def _load_environment() -> None:
    """Load local .env files so the documented setup works without shell exports.

    Process/orchestrator environment variables always win (``override=False``):
    tests, containers and secret managers remain authoritative. The repo-root
    file is read first, then the backend-local override if present.
    """
    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover - declared in pyproject.toml
        return
    for path in (REPO_ROOT / ".env", BASE_DIR / ".env"):
        if path.is_file():
            load_dotenv(path, override=False)


_load_environment()


def _csv(name: str, default: str) -> tuple[str, ...]:
    return tuple(x.strip() for x in os.getenv(name, default).split(",") if x.strip())


def _database_url(default: str) -> str:
    url = os.getenv("DATABASE_URL", default).strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


@dataclass(frozen=True)
class Settings:
    app_name: str = "AIGuard API"
    environment: str = os.getenv("AIGUARD_ENV", "development")
    database_url: str = _database_url(f"sqlite:///{(BASE_DIR / 'data' / 'aiguard.db').as_posix()}")
    client_origins: tuple[str, ...] = _csv("CLIENT_ORIGIN", "http://localhost:8000")
    session_cookie: str = os.getenv("SESSION_COOKIE", "ag_session")
    session_hours: int = int(os.getenv("SESSION_HOURS", "8"))
    approval_ttl_minutes: int = int(os.getenv("APPROVAL_TTL_MINUTES", "15"))
    allow_demo_login: bool = (
        os.getenv("ALLOW_DEMO_LOGIN", "true").lower() == "true"
        and os.getenv("AIGUARD_ENV", "development") != "production"
    )
    cookie_secure: bool = os.getenv("COOKIE_SECURE", "").lower() == "true" or os.getenv("AIGUARD_ENV") == "production"
    cookie_samesite: str = os.getenv("COOKIE_SAMESITE", "lax").lower()
    port: int = int(os.getenv("PORT", "9000"))
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "240"))
    agt_enabled: bool = os.getenv("AGT_ENABLED", "true").lower() == "true"
    anchor_key: str = os.getenv(
        "ANCHOR_KEY",
        "" if os.getenv("AIGUARD_ENV", "development") == "production" else "dev-anchor-key-change-in-production",
    )

    # --- autonomous agent platform ---------------------------------------
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    gemini_timeout_seconds: int = int(os.getenv("GEMINI_TIMEOUT_SECONDS", "30"))
    gemini_max_attempts: int = int(os.getenv("GEMINI_MAX_ATTEMPTS", "3"))

    # --- Multi-provider free AI -------------------------------------------
    free_only_mode: bool = os.getenv("FREE_ONLY_MODE", "true").lower() == "true"
    gemini_free_tier_confirmed: bool = os.getenv("GEMINI_FREE_TIER_CONFIRMED", "false").lower() == "true"
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "").strip()
    openrouter_model: str = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip()
    openrouter_api_base: str = os.getenv("OPENROUTER_API_BASE", "https://openrouter.ai/api/v1").strip()
    openrouter_timeout_seconds: int = int(os.getenv("OPENROUTER_TIMEOUT_SECONDS", "60"))
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip()
    ollama_model: str = os.getenv("OLLAMA_MODEL", "").strip()
    ollama_auth_token: str = os.getenv("OLLAMA_AUTH_TOKEN", "").strip()
    ollama_timeout_seconds: int = int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "60"))
    active_ai_provider: str = os.getenv("ACTIVE_AI_PROVIDER", "gemini").strip().lower()
    tenant_daily_request_limit: int = int(os.getenv("TENANT_DAILY_REQUEST_LIMIT", "100"))
    tenant_daily_task_limit: int = int(os.getenv("TENANT_DAILY_TASK_LIMIT", "30"))

    # --- Resend transactional email ---------------------------------------
    resend_api_key: str = os.getenv("RESEND_API_KEY", "").strip()
    resend_from_email: str = os.getenv("RESEND_FROM_EMAIL", "").strip()
    resend_api_base: str = os.getenv("RESEND_API_BASE", "https://api.resend.com").strip()
    resend_timeout_seconds: int = int(os.getenv("RESEND_TIMEOUT_SECONDS", "20"))
    google_api_key: str = os.getenv("GOOGLE_API_KEY", "").strip()
    encryption_key: str = os.getenv("ENCRYPTION_KEY", "")
    github_token: str = os.getenv("GITHUB_TOKEN", "")
    github_api_base: str = os.getenv("GITHUB_API_BASE", "https://api.github.com")
    github_timeout_seconds: int = int(os.getenv("GITHUB_TIMEOUT_SECONDS", "12"))
    evaluator_org_name: str = os.getenv("EVALUATOR_ORG_NAME", "AIGuard Evaluator Workspace")
    evaluator_email: str = os.getenv("EVALUATOR_EMAIL", "evaluator@aiguard.eval")
    evaluator_password: str = os.getenv(
        "EVALUATOR_PASSWORD",
        "" if os.getenv("AIGUARD_ENV", "development") == "production" else "evaluator1234",
    )
    allow_evaluator_login: bool = (
        os.getenv("ALLOW_EVALUATOR_LOGIN", "true").lower() == "true"
        and os.getenv("AIGUARD_ENV", "development") != "production"
    ) or os.getenv("ALLOW_EVALUATOR_LOGIN_EXPLICIT", "false").lower() == "true"
    max_plan_steps: int = int(os.getenv("MAX_PLAN_STEPS", "8"))
    max_run_seconds: int = int(os.getenv("MAX_RUN_SECONDS", "120"))
    tool_timeout_seconds: int = int(os.getenv("TOOL_TIMEOUT_SECONDS", "20"))
    retention_days: int = int(os.getenv("RETENTION_DAYS", "90"))
    enable_browser: bool = os.getenv("ENABLE_BROWSER", "false").lower() == "true"
    browser_allowed_domains: tuple[str, ...] = _csv("BROWSER_ALLOWED_DOMAINS", "")
    browser_executable: str = os.getenv("BROWSER_EXECUTABLE", "").strip()

    # --- Google Workspace / Gmail (official OAuth 2.0 + REST APIs) --------
    google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    google_client_secret: str = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    google_redirect_uri: str = os.getenv("GOOGLE_REDIRECT_URI", "").strip()
    google_oauth_scopes: tuple[str, ...] = _csv(
        "GOOGLE_OAUTH_SCOPES",
        "https://www.googleapis.com/auth/gmail.readonly,https://www.googleapis.com/auth/gmail.compose",
    )
    gmail_api_base: str = os.getenv("GMAIL_API_BASE", "https://gmail.googleapis.com/gmail/v1").strip()
    google_token_url: str = os.getenv("GOOGLE_TOKEN_URL", "https://oauth2.googleapis.com/token").strip()
    google_revoke_url: str = os.getenv("GOOGLE_REVOKE_URL", "https://oauth2.googleapis.com/revoke").strip()

    # --- MCP execution: trusted administrator configuration only ----------
    mcp_server_command: str = os.getenv("MCP_SERVER_COMMAND", "").strip()
    mcp_allowed_commands: tuple[str, ...] = _csv("MCP_ALLOWED_COMMANDS", "")

    # --- Outbound mail for account lifecycle events ------------------------
    smtp_host: str = os.getenv("SMTP_HOST", "").strip()
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str = os.getenv("SMTP_USER", "").strip()
    smtp_password: str = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_from: str = os.getenv("SMTP_FROM", "").strip()
    smtp_use_tls: bool = os.getenv("SMTP_USE_TLS", "true").lower() == "true"

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def encryption_configured(self) -> bool:
        return bool(self.encryption_key.strip())

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def google_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret and self.google_redirect_uri)

    @property
    def openrouter_configured(self) -> bool:
        return bool(self.openrouter_api_key)

    @property
    def ollama_configured(self) -> bool:
        return bool(self.ollama_base_url)

    @property
    def resend_configured(self) -> bool:
        return bool(self.resend_api_key and self.resend_from_email)

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from and (not self.smtp_user or self.smtp_password))

    @property
    def production_issues(self) -> list[str]:
        """Hard configuration errors that must block a production start."""
        if not self.is_production:
            return []
        issues: list[str] = []
        if not self.encryption_key or len(self.encryption_key) < 32:
            issues.append("ENCRYPTION_KEY must be a strong secret of at least 32 characters")
        if not self.anchor_key or len(self.anchor_key) < 32:
            issues.append("ANCHOR_KEY must be a strong secret of at least 32 characters")
        if self.allow_demo_login:
            issues.append("ALLOW_DEMO_LOGIN must be false in production")
        if self.allow_evaluator_login and (not self.evaluator_password or len(self.evaluator_password) < 12):
            issues.append("evaluator login requires a password of at least 12 characters")
        if not self.cookie_secure:
            issues.append("COOKIE_SECURE must be true in production")
        if not self.client_origins or any(origin.startswith("http://") for origin in self.client_origins):
            issues.append("CLIENT_ORIGIN must use HTTPS in production")
        if not self.smtp_configured:
            issues.append("SMTP_HOST/SMTP_FROM must be configured for account recovery")
        if self.mcp_server_command and self.mcp_server_command not in self.mcp_allowed_commands:
            issues.append("MCP_ALLOWED_COMMANDS must explicitly include MCP_SERVER_COMMAND")
        if self.enable_browser and not self.browser_allowed_domains:
            issues.append("BROWSER_ALLOWED_DOMAINS must be set when browser automation is enabled")
        return issues


settings = Settings()
