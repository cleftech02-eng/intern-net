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
    # Local development must never write to the hosted database by accident.
    # Set this to true only for a deliberate look at the hosted data.
    allow_production_db_in_development: bool = False

    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 14

    cors_origins: str = "http://localhost:5174,http://127.0.0.1:5173"
    # Optional regex for extra allowed browser origins, e.g. hosted previews:
    #   CORS_ORIGIN_REGEX=^https://([a-z0-9-]+\\.)*vercel\\.app$
    cors_origin_regex: str = ""
    frontend_url: str = "http://localhost:5174"
    # Public origin baked into emailed links; the browser must be able to reach it.
    api_public_url: str = "http://127.0.0.1:8000"

    simulation_interval_seconds: int = 45
    # Off by default. A demo account has a published password, so it must be an
    # explicit local choice and it never runs in production (see below).
    seed_demo_data: bool = False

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
    # "lax" (default), "strict" or "none". A hosted frontend on a different
    # origin than the API needs "none", which browsers only accept with Secure.
    session_cookie_samesite: str = "lax"
    verification_code_minutes: int = 10
    max_verification_attempts: int = 5
    # Development-only endpoints for trying Google sign-in and email delivery
    # without a browser client. They always answer 404 in production.
    test_endpoints: bool = True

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
    def active_mail_transport(self) -> str:
        """Brevo first: it is the only transport Render can always reach."""
        if self.brevo_api_key:
            return "brevo"
        if self.smtp_configured:
            return "smtp"
        return "none"

    @property
    def mail_configured(self) -> bool:
        return self.active_mail_transport != "none"

    @property
    def test_endpoints_enabled(self) -> bool:
        """Never expose the test sign-in endpoints on a production deployment."""
        return self.test_endpoints and self.environment.strip().lower() != "production"

    @property
    def demo_seeding_enabled(self) -> bool:
        """Demo records are a development tool and never a production one."""
        return self.seed_demo_data and self.environment.strip().lower() != "production"

    @property
    def cookie_samesite(self) -> str:
        value = self.session_cookie_samesite.strip().lower()
        return value if value in {"lax", "strict", "none"} else "lax"

    @property
    def cookie_secure_effective(self) -> bool:
        """SameSite=None is silently dropped by browsers unless the cookie is Secure."""
        return self.cookie_secure or self.cookie_samesite == "none"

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

    @property
    def active_database_is_hosted(self) -> bool:
        """True when the active URL is the hosted Supabase database."""
        if self.database_provider.strip().lower() == "supabase":
            return True
        url = self.active_database_url.strip().lower()
        return "supabase.com" in url or "supabase." in url

    def assert_safe_database(self) -> None:
        """Stop a development process from creating or changing hosted data.

        Production deployments are never blocked. A developer who really needs
        to look at the hosted database must opt in explicitly.
        """
        if self.environment.strip().lower() == "production":
            return
        if self.active_database_is_hosted and not self.allow_production_db_in_development:
            raise RuntimeError(
                "Refusing to start: this is a development process but the database is the "
                "hosted Supabase one. Set DATABASE_PROVIDER=local with a local DATABASE_URL, "
                "or set ALLOW_PRODUCTION_DB_IN_DEVELOPMENT=true for a deliberate check."
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
