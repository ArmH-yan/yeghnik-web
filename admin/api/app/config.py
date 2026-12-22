"""Runtime configuration. Every value can be set with an environment variable prefixed YGH_ (see .env.example)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

API_DIR = Path(__file__).resolve().parent.parent  # admin/api, whatever the working directory


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="YGH_", env_file=API_DIR / ".env", extra="ignore")

    env: str = "dev"  # dev | test | prod
    database_url: str = f"sqlite:///{(API_DIR / 'yeghnik-admin.db').as_posix()}"
    secret_key: str = "dev-only-secret-change-me"  # signs nothing; derives the key that encrypts TOTP secrets

    # Sessions and login (spec 4.6)
    # Two-factor (TOTP) at sign-in. Off for now by decision on 2026-12-21; the spec (4.6) wants it on before launch.
    require_2fa: bool = False
    session_cookie: str = "ygh_session"
    session_idle_hours: int = 12
    cookie_secure: bool = False
    lockout_attempts: int = 10
    lockout_minutes: int = 15

    # Public endpoints used by the website (spec 9)
    public_origins: list[str] = ["http://localhost:4321"]
    content_token: str = "dev-content-token"
    lead_rate_limit_per_hour: int = 5
    trust_proxy: bool = False  # read the client IP from X-Forwarded-For

    # Lead rules (spec 4.1)
    first_reply_target_hours: float = 2.0
    run_jobs: bool = True
    job_interval_seconds: int = 300

    # Notifications (spec 4.6) — leave empty to only log alerts
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
