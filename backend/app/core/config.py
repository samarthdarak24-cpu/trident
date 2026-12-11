"""Application configuration (environment driven, no secrets in code)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]  # backend/


def _csv(name: str, default: str) -> tuple[str, ...]:
    return tuple(x.strip() for x in os.getenv(name, default).split(",") if x.strip())


@dataclass(frozen=True)
class Settings:
    app_name: str = "AIGuard API"
    environment: str = os.getenv("AIGUARD_ENV", "development")
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'data' / 'aiguard.db').as_posix()}")
    client_origins: tuple[str, ...] = _csv("CLIENT_ORIGIN", "http://localhost:8000")
    session_cookie: str = os.getenv("SESSION_COOKIE", "ag_session")
    session_hours: int = int(os.getenv("SESSION_HOURS", "8"))
    approval_ttl_minutes: int = int(os.getenv("APPROVAL_TTL_MINUTES", "15"))
    allow_demo_login: bool = (
        os.getenv("ALLOW_DEMO_LOGIN", "true").lower() == "true"
        and os.getenv("AIGUARD_ENV", "development") != "production"
    ) or os.getenv("ALLOW_DEMO_LOGIN", "").lower() == "true"
    cookie_secure: bool = os.getenv("COOKIE_SECURE", "").lower() == "true" or os.getenv("AIGUARD_ENV") == "production"
    port: int = int(os.getenv("PORT", "9000"))
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "240"))
    agt_enabled: bool = os.getenv("AGT_ENABLED", "true").lower() == "true"
    anchor_key: str = os.getenv("ANCHOR_KEY", "dev-anchor-key-change-in-production")

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


settings = Settings()
