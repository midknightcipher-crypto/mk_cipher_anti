from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings loaded from environment / backend/.env."""

    model_config = SettingsConfigDict(
        env_file=".env",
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

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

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

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
