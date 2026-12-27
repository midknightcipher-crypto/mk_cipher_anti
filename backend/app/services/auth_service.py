import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import status
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from app.integrations.email import EmailService
from app.models.auth import EmailVerificationToken, PasswordResetToken, User, UserSession
from app.repositories.auth_repository import AuthRepository
from app.repositories.cart_merge_repository import CartMergeRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.schemas.user import UserProfileResponse

logger = logging.getLogger(__name__)


@dataclass
class IssuedSession:
    user_profile: UserProfileResponse
    access_token: str
    refresh_token: str
    merged_cart_items: int = 0
    dev_verification_token: str | None = None


class AuthService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._users = UserRepository()
        self._auth = AuthRepository()
        self._cart_merge = CartMergeRepository()
        self._email = EmailService(settings)

    def build_profile(self, db: Session, user: User) -> UserProfileResponse:
        roles = self._users.get_role_slugs(db, user.id)
        permissions = self._users.get_permission_codes(db, user.id)
        return UserProfileResponse(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            is_active=user.is_active,
            is_email_verified=user.is_email_verified,
            email_verified_at=user.email_verified_at,
            last_login_at=user.last_login_at,
            roles=roles,
            permissions=permissions,
            created_at=user.created_at,
        )

    def _create_session_tokens(
        self,
        db: Session,
        *,
        user: User,
        user_agent: str | None,
        ip_address: str | None,
    ) -> tuple[UserSession, str, str, list[str]]:
        raw_refresh = generate_opaque_token(48)
        now = datetime.now(UTC)
        session = UserSession(
            user_id=user.id,
            refresh_token_hash=hash_opaque_token(raw_refresh),
            user_agent=(user_agent or "")[:500] or None,
            ip_address=(ip_address or "")[:64] or None,
            expires_at=now + timedelta(days=self._settings.refresh_token_expire_days),
        )
        self._auth.create_session(db, session)
        roles = self._users.get_role_slugs(db, user.id)
        access_token = create_access_token(
            settings=self._settings,
            user_id=user.id,
            session_id=session.id,
            roles=roles,
        )
        return session, access_token, raw_refresh, roles

    def _issue_verification_token(self, db: Session, user: User) -> str:
        self._auth.invalidate_unused_verification_tokens(db, user.id)
        raw_token = generate_opaque_token(32)
        token_row = EmailVerificationToken(
            user_id=user.id,
            token_hash=hash_opaque_token(raw_token),
            expires_at=datetime.now(UTC)
            + timedelta(hours=self._settings.email_verification_expire_hours),
        )
        self._auth.create_verification_token(db, token_row)
        return raw_token

    def register(
        self,
        db: Session,
        payload: RegisterRequest,
        *,
        user_agent: str | None = None,
        ip_address: str | None = None,
        guest_cart_token: str | None = None,
    ) -> IssuedSession:
        existing = self._users.get_by_email(db, payload.email)
        if existing is not None:
            raise AppError(
                code="email_already_exists",
                message="An account with this email already exists.",
                status_code=status.HTTP_409_CONFLICT,
            )

        customer_role = self._users.get_role_by_slug(db, "customer")
        if customer_role is None:
            logger.error("Registration blocked: default 'customer' role missing in roles table.")
            raise AppError(
                code="configuration_error",
                message="Default customer role is missing. Run database seed first.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        user = User(
            email=payload.email,
            password_hash=hash_password(payload.password),
            first_name=payload.first_name,
            last_name=payload.last_name,
            phone=payload.phone,
            is_active=True,
            is_email_verified=False,
            last_login_at=datetime.now(UTC),
        )
        self._users.create(db, user)
        self._users.assign_role(db, user.id, customer_role.id)

        raw_verify_token = self._issue_verification_token(db, user)
        merged_items = self._cart_merge.merge_guest_cart_into_user_cart(
            db,
            guest_token=guest_cart_token,
            user_id=user.id,
            default_currency=self._settings.default_currency,
        )
        _, access_token, refresh_token, roles = self._create_session_tokens(
            db, user=user, user_agent=user_agent, ip_address=ip_address
        )
        permissions = self._users.get_permission_codes(db, user.id)
        db.commit()
        db.refresh(user)
        logger.info("Registered new customer account user_id=%s", user.id)

        self._email.send_verification_email(to_email=user.email, raw_token=raw_verify_token)

        profile = UserProfileResponse(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            is_active=user.is_active,
            is_email_verified=user.is_email_verified,
            email_verified_at=user.email_verified_at,
            last_login_at=user.last_login_at,
            roles=roles,
            permissions=permissions,
            created_at=user.created_at,
        )
        dev_token = (
            raw_verify_token
            if self._settings.expose_dev_auth_tokens and self._settings.environment != "production"
            else None
        )
        return IssuedSession(
            user_profile=profile,
            access_token=access_token,
            refresh_token=refresh_token,
            merged_cart_items=merged_items,
            dev_verification_token=dev_token,
        )

    def login(
        self,
        db: Session,
        payload: LoginRequest,
        *,
        user_agent: str | None = None,
        ip_address: str | None = None,
        guest_cart_token: str | None = None,
    ) -> IssuedSession:
        user = self._users.get_by_email(db, payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise AppError(
                code="invalid_credentials",
                message="Invalid email or password.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            raise AppError(
                code="account_disabled",
                message="This account has been deactivated. Contact support for assistance.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        user.last_login_at = datetime.now(UTC)
        merged_items = self._cart_merge.merge_guest_cart_into_user_cart(
            db,
            guest_token=guest_cart_token,
            user_id=user.id,
            default_currency=self._settings.default_currency,
        )
        _, access_token, refresh_token, roles = self._create_session_tokens(
            db, user=user, user_agent=user_agent, ip_address=ip_address
        )
        permissions = self._users.get_permission_codes(db, user.id)
        db.commit()
        db.refresh(user)
        logger.info("Customer signed in user_id=%s", user.id)

        profile = UserProfileResponse(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            is_active=user.is_active,
            is_email_verified=user.is_email_verified,
            email_verified_at=user.email_verified_at,
            last_login_at=user.last_login_at,
            roles=roles,
            permissions=permissions,
            created_at=user.created_at,
        )
        return IssuedSession(
            user_profile=profile,
            access_token=access_token,
            refresh_token=refresh_token,
            merged_cart_items=merged_items,
        )

    def refresh(
        self,
        db: Session,
        raw_refresh_token: str | None,
        *,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> IssuedSession:
        if not raw_refresh_token:
            raise AppError(
                code="missing_refresh_token",
                message="Authentication session expired. Please sign in again.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        token_hash = hash_opaque_token(raw_refresh_token)
        session = self._auth.get_session_by_refresh_hash(db, token_hash)
        if session is None:
            raise AppError(
                code="invalid_refresh_token",
                message="Invalid refresh token. Please sign in again.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        now = datetime.now(UTC)
        if session.revoked_at is not None:
            # Refresh token reuse detected: revoke all active sessions for safety.
            self._auth.revoke_all_user_sessions(db, session.user_id)
            db.commit()
            raise AppError(
                code="refresh_token_revoked",
                message="Session was revoked. Please sign in again.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        if session.expires_at <= now:
            session.revoked_at = now
            db.commit()
            raise AppError(
                code="refresh_token_expired",
                message="Session expired. Please sign in again.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        user = self._users.get_by_id(db, session.user_id)
        if user is None or not user.is_active:
            session.revoked_at = now
            db.commit()
            raise AppError(
                code="account_unavailable",
                message="Account is unavailable. Please sign in again.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        new_session, new_access, new_refresh, roles = self._create_session_tokens(
            db, user=user, user_agent=user_agent, ip_address=ip_address
        )
        session.revoked_at = now
        session.replaced_by_session_id = new_session.id
        permissions = self._users.get_permission_codes(db, user.id)
        db.commit()

        profile = UserProfileResponse(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            is_active=user.is_active,
            is_email_verified=user.is_email_verified,
            email_verified_at=user.email_verified_at,
            last_login_at=user.last_login_at,
            roles=roles,
            permissions=permissions,
            created_at=user.created_at,
        )
        return IssuedSession(
            user_profile=profile,
            access_token=new_access,
            refresh_token=new_refresh,
        )

    def logout(self, db: Session, raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        token_hash = hash_opaque_token(raw_refresh_token)
        session = self._auth.get_session_by_refresh_hash(db, token_hash)
        if session is not None and session.revoked_at is None:
            session.revoked_at = datetime.now(UTC)
            db.commit()

    def verify_email(self, db: Session, payload: VerifyEmailRequest) -> None:
        token_row = self._auth.get_verification_token_by_hash(db, hash_opaque_token(payload.token))
        now = datetime.now(UTC)
        if token_row is None or token_row.used_at is not None or token_row.expires_at <= now:
            raise AppError(
                code="invalid_verification_token",
                message="This verification link is invalid or has expired.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        user = self._users.get_by_id(db, token_row.user_id)
        if user is None:
            raise AppError(
                code="account_not_found",
                message="Account not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        token_row.used_at = now
        user.is_email_verified = True
        user.email_verified_at = now
        db.commit()

    def resend_verification(self, db: Session, user: User) -> str | None:
        if user.is_email_verified:
            raise AppError(
                code="already_verified",
                message="Your email address is already verified.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        raw_token = self._issue_verification_token(db, user)
        db.commit()
        self._email.send_verification_email(to_email=user.email, raw_token=raw_token)
        if self._settings.expose_dev_auth_tokens and self._settings.environment != "production":
            return raw_token
        return None

    def forgot_password(self, db: Session, payload: ForgotPasswordRequest) -> str | None:
        user = self._users.get_by_email(db, payload.email)
        if user is None or not user.is_active:
            return None

        self._auth.invalidate_unused_reset_tokens(db, user.id)
        raw_token = generate_opaque_token(32)
        reset_row = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_opaque_token(raw_token),
            expires_at=datetime.now(UTC)
            + timedelta(minutes=self._settings.password_reset_expire_minutes),
        )
        self._auth.create_password_reset_token(db, reset_row)
        db.commit()

        self._email.send_password_reset_email(to_email=user.email, raw_token=raw_token)
        if self._settings.expose_dev_auth_tokens and self._settings.environment != "production":
            return raw_token
        return None

    def reset_password(self, db: Session, payload: ResetPasswordRequest) -> None:
        token_row = self._auth.get_password_reset_token_by_hash(
            db, hash_opaque_token(payload.token)
        )
        now = datetime.now(UTC)
        if token_row is None or token_row.used_at is not None or token_row.expires_at <= now:
            raise AppError(
                code="invalid_reset_token",
                message="This password reset link is invalid or has expired.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        user = self._users.get_by_id(db, token_row.user_id)
        if user is None or not user.is_active:
            raise AppError(
                code="account_unavailable",
                message="Account is unavailable.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        user.password_hash = hash_password(payload.new_password)
        token_row.used_at = now
        self._auth.revoke_all_user_sessions(db, user.id)
        db.commit()

    def change_password(
        self,
        db: Session,
        *,
        user: User,
        current_session_id: UUID | None,
        payload: ChangePasswordRequest,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> IssuedSession:
        if not verify_password(payload.current_password, user.password_hash):
            raise AppError(
                code="incorrect_password",
                message="Your current password is incorrect.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if payload.current_password == payload.new_password:
            raise AppError(
                code="password_unchanged",
                message="New password must be different from your current password.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        user.password_hash = hash_password(payload.new_password)
        self._auth.revoke_all_user_sessions(db, user.id, exclude_session_id=None)
        _, access_token, refresh_token, roles = self._create_session_tokens(
            db, user=user, user_agent=user_agent, ip_address=ip_address
        )
        permissions = self._users.get_permission_codes(db, user.id)
        db.commit()
        db.refresh(user)
        logger.info("Customer changed password user_id=%s", user.id)

        profile = UserProfileResponse(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            is_active=user.is_active,
            is_email_verified=user.is_email_verified,
            email_verified_at=user.email_verified_at,
            last_login_at=user.last_login_at,
            roles=roles,
            permissions=permissions,
            created_at=user.created_at,
        )
        return IssuedSession(
            user_profile=profile,
            access_token=access_token,
            refresh_token=refresh_token,
        )
