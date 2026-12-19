from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Externalised so the cloud move is a change of values, not of code."""

    app_env: str = "local"
    log_level: str = "info"
    version: str = "0.1.0"

    # Default is the compose topology, so the container and its tests work
    # without an env file. Overridden by DATABASE_URL everywhere else.
    database_url: str = "postgresql+psycopg://registry:registry@db:5432/registry"

    mail_transport: Literal["smtp", "resend", "brevo"] = "smtp"
    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    mail_from: str = "hello@registry.local"
    mail_from_name: str = "רשימת הלידה"
    resend_api_key: str = ""
    brevo_api_key: str = ""

    # Where a magic link points. The link lands on the web app, not here: the
    # browser talks to the web origin only.
    web_base_url: str = "http://localhost:3000"

    # Comma-separated sign-up emails; empty means open sign-up (D69) unless public sign-up is on.
    signup_allowlist: str = ""
    # Mail send caps; 0 disables one. Defaults are production's, so it gets caps without config.
    mail_per_recipient_hourly: int = 5
    mail_per_recipient_daily: int = 10
    mail_daily_cap: int = 90

    # Off is exactly D69. On, unknown addresses may sign up under the caps below
    # (docs/public-registration.md); SIGNUP_ALLOWLIST stays set as the rollback.
    public_signup_enabled: bool = False
    # Public sign-up links per client IP (IPv6 per /64) per hour, across recipients.
    mail_per_source_hourly: int = 10
    # Part of MAIL_DAILY_CAP that public sign-ups may never spend.
    mail_daily_member_reserve: int = 30

    # Guest writes per registry per hour, by guest cookie and by client IP; 0 disables one.
    guest_hourly_holds: int = 20
    guest_hourly_contributions: int = 10
    guest_hourly_blessings: int = 5
    ip_hourly_holds: int = 60
    ip_hourly_contributions: int = 20
    ip_hourly_blessings: int = 10

    @property
    def signup_allowlist_set(self) -> frozenset[str]:
        return frozenset(
            entry.strip().lower() for entry in self.signup_allowlist.split(",") if entry.strip()
        )

    # Only needed if the browser ever talks to the API directly. It does not:
    # guest writes go through the web app's route handlers.
    cors_origins: str = ""

    internal_api_key: str = ""

    # Empty keeps Sentry uninitialised: no client, no network.
    sentry_dsn: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("database_url")
    @classmethod
    def _psycopg_driver(cls, value: str) -> str:
        if value.startswith("postgresql://"):
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def production_problems(self) -> list[str]:
        if self.app_env != "production":
            return []
        problems = []
        if len(self.internal_api_key) < 32:
            problems.append("INTERNAL_API_KEY must be at least 32 characters")
        if not self.web_base_url.startswith("https://"):
            problems.append("WEB_BASE_URL must start with https://")
        api_keys = {"resend": self.resend_api_key, "brevo": self.brevo_api_key}
        if self.mail_transport not in api_keys:
            problems.append("MAIL_TRANSPORT must be resend or brevo")
        elif not api_keys[self.mail_transport]:
            problems.append(f"{self.mail_transport.upper()}_API_KEY is empty")
        sender = self.mail_from.strip()
        if not sender or sender.endswith((".local", ".local>")):
            problems.append("MAIL_FROM must be a real sending address")
        elif "<" in sender:
            problems.append("MAIL_FROM must be a bare address; the name goes in MAIL_FROM_NAME")
        if not self.signup_allowlist_set:
            problems.append("SIGNUP_ALLOWLIST must list the pilot addresses")
        for name in (
            "mail_per_recipient_hourly",
            "mail_per_recipient_daily",
            "mail_daily_cap",
            "mail_per_source_hourly",
            "mail_daily_member_reserve",
        ):
            if getattr(self, name) <= 0:
                problems.append(f"{name.upper()} must be positive")
        if self.public_signup_enabled and self.mail_daily_member_reserve >= self.mail_daily_cap:
            problems.append("MAIL_DAILY_MEMBER_RESERVE must be below MAIL_DAILY_CAP")
        return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()
