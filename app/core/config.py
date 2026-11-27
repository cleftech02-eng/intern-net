"""Centralised, environment-driven application configuration."""

from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime settings come from environment variables or .env."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Intern-Net API"
    environment: str = "development"
    api_prefix: str = "/api/v1"

    # PostgreSQL is the primary database. DATABASE_URL accepts the plain
    # postgresql:// form from the PostgreSQL and Supabase dashboards.
    database_url: str = "postgresql://postgres:12345@localhost:5432/internnet"
    database_provider: str = "local"  # local | supabase
    supabase_database_url: str = ""
    # None = decide from the host: Supabase connections always use SSL.
    database_ssl: bool | None = None

    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 14

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    frontend_url: str = "http://localhost:5173"
    # Public origin baked into emailed links; the browser must be able to reach it.
    api_public_url: str = "http://127.0.0.1:8000"

    simulation_interval_seconds: int = 45
    seed_demo_data: bool = True

    # Internship verification and integrations (BloomSpace guide, section 5.4).
    # SMTP is used when SMTP_USER/SMTP_PASSWORD are set (Gmail works out of the
    # box with an app password); otherwise Brevo is used, then a dev fallback.
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = True
    smtp_from: str = ""
    brevo_api_key: str = ""
    mail_from: str = "no-reply@internnet.local"
    brevo_url: str = "https://api.brevo.com/v3/smtp/email"
    google_client_id: str = ""
    google_client_secret: str = ""
    google_tokeninfo_url: str = "https://oauth2.googleapis.com/tokeninfo"
    session_cookie_name: str = "internnet_session"
    session_days: int = 7
    cookie_secure: bool = False
    verification_code_minutes: int = 10
    max_verification_attempts: int = 5

    # Login protection.
    login_max_attempts: int = 5
    login_lockout_minutes: int = 10
    invitation_hours: int = 72

    @field_validator("smtp_user", "smtp_from", mode="after")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()

    @field_validator("smtp_password", mode="after")
    @classmethod
    def _compact_app_password(cls, value: str) -> str:
        """Google shows app passwords as four groups; the spaces are cosmetic."""
        return "".join(value.split())

    @property
    def google_enabled(self) -> bool:
        """Google sign-in is offered only when a client ID is configured."""
        return bool(self.google_client_id.strip())

    @property
    def cors_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_user and self.smtp_password)

    @property
    def active_database_url(self) -> str:
        if self.database_provider.lower() == "supabase" and self.supabase_database_url:
            return self.supabase_database_url
        return self.database_url

    @property
    def sqlalchemy_database_url(self) -> str:
        """Normalise to a SQLAlchemy URL with the pure-Python pg8000 driver.

        pg8000 needs no native libpq DLL, so it works on machines where a
        C-extension build is unavailable. Plain ``postgresql://`` URLs from the
        PostgreSQL/Supabase dashboards are accepted unchanged.
        """
        url = self.active_database_url.strip()
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://") :]
        for prefix in (
            "postgresql://",
            "postgresql+psycopg2://",
            "postgresql+psycopg://",
            "postgresql+pg8000://",
        ):
            if url.startswith(prefix):
                return "postgresql+pg8000://" + url[len(prefix) :]
        return url

    @property
    def database_requires_ssl(self) -> bool:
        if self.database_ssl is not None:
            return self.database_ssl
        url = self.active_database_url.lower()
        return self.database_provider.lower() == "supabase" or "supabase." in url

    @property
    def is_sqlite(self) -> bool:
        return self.sqlalchemy_database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
