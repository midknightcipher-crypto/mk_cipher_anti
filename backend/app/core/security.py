"""Password hashing (Argon2id), JWT access tokens, and opaque token utilities."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import Settings

_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=1,
)

# Ephemeral fallback ONLY for local dev/test when JWT_SECRET_KEY is unset.
_DEV_EPHEMERAL_SECRET = secrets.token_urlsafe(48)

ACCESS_COOKIE_NAME = "mc_access_token"
REFRESH_COOKIE_NAME = "mc_refresh_token"
GUEST_CART_COOKIE_NAME = "mc_guest_cart"
GUEST_CART_HEADER_NAME = "X-Guest-Cart-Token"
GUEST_CART_CLEAR_HEADER_NAME = "X-Guest-Cart-Clear"
VISITOR_COOKIE_NAME = "mc_visitor_id"


def extract_guest_cart_token(request: Any) -> str | None:
    """Resolve anonymous guest cart token from HttpOnly cookie or fallback header.

    Supports cross-site local dev (e.g. 127.0.0.1:3000 -> localhost:8000) and
    strict browser tracking protections where SameSite=Lax cookies are dropped.
    """
    cookie_token = request.cookies.get(GUEST_CART_COOKIE_NAME)
    if cookie_token and 16 <= len(cookie_token) <= 128:
        return cookie_token
    header_token = (request.headers.get(GUEST_CART_HEADER_NAME) or "").strip()
    if header_token and 16 <= len(header_token) <= 128:
        return header_token
    return None


def resolve_jwt_secret(settings: Settings) -> str:
    secret = settings.jwt_secret_key.strip()
    if secret and not secret.startswith("replace-with"):
        if len(secret) < 32 and settings.environment == "production":
            raise RuntimeError("JWT_SECRET_KEY must be at least 32 characters in production.")
        return secret
    if settings.environment == "production":
        raise RuntimeError("JWT_SECRET_KEY must be configured in production.")
    return _DEV_EPHEMERAL_SECRET


def hash_password(plain_password: str) -> str:
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError, ValueError):
        return False


def generate_opaque_token(nbytes: int = 32) -> str:
    """Return a URL-safe cryptographically strong random token."""
    return secrets.token_urlsafe(nbytes)


def hash_opaque_token(token: str) -> str:
    """Hash opaque tokens using SHA-256 before storing or querying in PostgreSQL."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(
    *,
    settings: Settings,
    user_id: UUID,
    session_id: UUID,
    roles: list[str],
    expires_minutes: int | None = None,
) -> str:
    now = datetime.now(UTC)
    ttl = timedelta(
        minutes=expires_minutes
        if expires_minutes is not None
        else settings.access_token_expire_minutes
    )
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "sid": str(session_id),
        "roles": roles,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + ttl).timestamp()),
    }
    return jwt.encode(payload, resolve_jwt_secret(settings), algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    payload = jwt.decode(
        token,
        resolve_jwt_secret(settings),
        algorithms=[settings.jwt_algorithm],
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Unexpected token type.")
    return payload
