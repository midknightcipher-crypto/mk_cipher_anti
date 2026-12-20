from collections.abc import Callable
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, Request, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.core.security import ACCESS_COOKIE_NAME, decode_access_token
from app.db.session import get_db
from app.models.auth import User
from app.repositories.auth_repository import AuthRepository
from app.repositories.user_repository import UserRepository

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def _extract_access_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip() or None
    return request.cookies.get(ACCESS_COOKIE_NAME)


def get_auth_context(
    request: Request,
    db: DbSession,
    settings: AppSettings,
) -> tuple[User, UUID | None]:
    token = _extract_access_token(request)
    if not token:
        raise AppError(
            code="unauthorized",
            message="Authentication required. Please sign in.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        payload = decode_access_token(token, settings)
        user_id = UUID(str(payload["sub"]))
        session_id = UUID(str(payload["sid"])) if payload.get("sid") else None
    except jwt.ExpiredSignatureError:
        raise AppError(
            code="access_token_expired",
            message="Your session token has expired. Please refresh or sign in again.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from None
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise AppError(
            code="invalid_token",
            message="Invalid authentication token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from None

    if session_id is not None:
        session = AuthRepository.get_session_by_id(db, session_id)
        if session is None or session.revoked_at is not None:
            raise AppError(
                code="session_revoked",
                message="Your session has been revoked. Please sign in again.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

    user = UserRepository.get_by_id(db, user_id)
    if user is None or not user.is_active:
        raise AppError(
            code="unauthorized",
            message="Account not found or inactive.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return user, session_id


def get_current_user(
    auth_context: Annotated[tuple[User, UUID | None], Depends(get_auth_context)],
) -> User:
    return auth_context[0]


def get_optional_user(
    request: Request,
    db: DbSession,
    settings: AppSettings,
) -> User | None:
    """Return authenticated user if a valid access token exists, else None."""
    token = _extract_access_token(request)
    if not token:
        return None
    try:
        payload = decode_access_token(token, settings)
        user_id = UUID(str(payload["sub"]))
        session_id = UUID(str(payload["sid"])) if payload.get("sid") else None
    except (jwt.InvalidTokenError, KeyError, ValueError):
        return None
    if session_id is not None:
        session = AuthRepository.get_session_by_id(db, session_id)
        if session is None or session.revoked_at is not None:
            return None
    user = UserRepository.get_by_id(db, user_id)
    if user is None or not user.is_active:
        return None
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]
AuthContext = Annotated[tuple[User, UUID | None], Depends(get_auth_context)]


def require_roles(*allowed_roles: str) -> Callable[[CurrentUser, DbSession], User]:
    allowed = set(allowed_roles)

    def dependency(user: CurrentUser, db: DbSession) -> User:
        roles = set(UserRepository.get_role_slugs(db, user.id))
        if not roles.intersection(allowed):
            raise AppError(
                code="forbidden",
                message="You do not have permission to perform this action.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return user

    return dependency


def require_permissions(*required_permissions: str) -> Callable[[CurrentUser, DbSession], User]:
    required = set(required_permissions)

    def dependency(user: CurrentUser, db: DbSession) -> User:
        roles = set(UserRepository.get_role_slugs(db, user.id))
        if "super_admin" in roles:
            return user
        permissions = set(UserRepository.get_permission_codes(db, user.id))
        if not required.issubset(permissions):
            raise AppError(
                code="forbidden",
                message="Insufficient permissions for this resource.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return user

    return dependency
