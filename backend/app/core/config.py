import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Typed application settings loaded from environment / backend/.env."""

    model_config = SettingsConfigDict(
        env_file=_BACKEND_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "MIDKNIGHT CIPHER API"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    default_currency: str = "INR"

    cors_origins: str = "https://mk-cipher-anti.vercel.app/,http://127.0.0.1:3000"
    cors_origin_regex: str = ""

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/midknight_cipher"
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_echo: bool = False

    # Placeholder slots for upcoming modules (never hardcode real secrets)
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 14
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    frontend_url: str = "http://localhost:3000"
    email_verification_expire_hours: int = 24
    password_reset_expire_minutes: int = 30
    login_rate_limit_attempts: int = 10
    login_rate_limit_window_seconds: int = 300
    expose_dev_auth_tokens: bool = False

    cloudinary_cloud_name: str = ""
    cloudinary_api_key: str = ""
    cloudinary_api_secret: str = ""
    cloudinary_upload_folder: str = "midknight-cipher"

    stripe_secret_key: str = ""
    stripe_publishable_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_webhook_tolerance_seconds: int = 300
    stripe_inr_enabled: bool = True
    stripe_api_version: str = "2024-06-20"

    shiprocket_email: str = ""
    shiprocket_password: str = ""
    shiprocket_webhook_token: str = ""
    shiprocket_pickup_location: str = "Primary"
    shiprocket_pickup_postcode: str = "400001"
    shiprocket_base_url: str = "https://apiv2.shiprocket.in/v1/external"
    shiprocket_default_weight_grams: int = 500
    shiprocket_default_length_cm: int = 30
    shiprocket_default_breadth_cm: int = 25
    shiprocket_default_height_cm: int = 5
    shiprocket_token_ttl_seconds: int = 864000

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        allowed = {"development", "staging", "production", "test"}
        normalized = value.strip().lower()
        if normalized not in allowed:
            raise ValueError(f"environment must be one of {sorted(allowed)}")
        return normalized

    @field_validator("default_currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        normalized = value.strip().upper()
        if len(normalized) != 3 or not normalized.isalpha():
            raise ValueError("default_currency must be a 3-letter ISO-4217 code")
        return normalized

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        url = value.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @field_validator("frontend_url")
    @classmethod
    def normalize_frontend_url(cls, value: str) -> str:
        return value.strip().rstrip("/")

    @field_validator("cookie_samesite")
    @classmethod
    def validate_cookie_samesite(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"lax", "strict", "none"}:
            raise ValueError("cookie_samesite must be one of ['lax', 'none', 'strict']")
        return normalized

    @model_validator(mode="after")
    def validate_deployment_security(self) -> "Settings":
        if self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError(
                "COOKIE_SECURE must be true when COOKIE_SAMESITE=none "
                "(browsers reject SameSite=None cookies without Secure)."
            )
        if self.environment == "production":
            secret = self.jwt_secret_key.strip()
            if not secret or secret.startswith("replace-with") or len(secret) < 32:
                raise ValueError(
                    "JWT_SECRET_KEY must be set to a strong random value of at least "
                    "32 characters in production (.env or host environment)."
                )
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        raw_value = self.cors_origins.strip()
        raw_items: list[str]
        if raw_value.startswith("["):
            try:
                parsed_json = json.loads(raw_value)
                raw_items = (
                    [str(item) for item in parsed_json]
                    if isinstance(parsed_json, list)
                    else [raw_value]
                )
            except json.JSONDecodeError:
                raw_items = raw_value.strip("[]").split(",")
        else:
            raw_items = raw_value.split(",")

        origins: list[str] = []
        seen: set[str] = set()
        for raw in raw_items:
            cleaned = raw.strip().strip('"').strip("'").rstrip("/")
            if cleaned and cleaned not in seen:
                origins.append(cleaned)
                seen.add(cleaned)

        if self.frontend_url:
            parsed = urlparse(self.frontend_url)
            if parsed.scheme in {"http", "https"} and parsed.netloc:
                fe_origin = f"{parsed.scheme}://{parsed.netloc}"
                if fe_origin not in seen:
                    origins.append(fe_origin)
                    seen.add(fe_origin)
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
