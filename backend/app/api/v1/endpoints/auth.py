from fastapi import APIRouter, Request, Response, status

from app.api.deps import AppSettings, AuthContext, CurrentUser, DbSession
from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.rate_limit import auth_rate_limiter
from app.core.security import (
    ACCESS_COOKIE_NAME,
    GUEST_CART_CLEAR_HEADER_NAME,
    GUEST_CART_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    extract_guest_cart_token,
)
from app.schemas.auth import (
    AuthMessageResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.schemas.user import AuthSessionResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _set_auth_cookies(
    response: Response,
    settings: Settings,
    *,
    access_token: str,
    refresh_token: str,
) -> None:
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        max_age=settings.access_token_expire_minutes * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=settings.refresh_token_expire_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/api/v1/auth",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/api/v1/auth")


def _enforce_rate_limit(key: str, max_attempts: int, window_seconds: int) -> None:
    allowed, retry_after = auth_rate_limiter.check_and_record(key, max_attempts, window_seconds)
    if not allowed:
        raise AppError(
            code="rate_limited",
            message=f"Too many attempts. Please try again in {retry_after} seconds.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details=[{"field": "retry_after", "message": str(retry_after)}],
        )


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new customer account",
)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> AuthSessionResponse:
    ip = _client_ip(request)
    _enforce_rate_limit(
        f"register:{ip}",
        settings.login_rate_limit_attempts,
        settings.login_rate_limit_window_seconds,
    )
    service = AuthService(settings)
    issued = service.register(
        db,
        payload,
        user_agent=request.headers.get("User-Agent"),
        ip_address=ip,
        guest_cart_token=extract_guest_cart_token(request),
    )
    _set_auth_cookies(
        response,
        settings,
        access_token=issued.access_token,
        refresh_token=issued.refresh_token,
    )
    if issued.merged_cart_items > 0:
        response.delete_cookie(key=GUEST_CART_COOKIE_NAME, path="/")
        response.headers[GUEST_CART_CLEAR_HEADER_NAME] = "1"
    return AuthSessionResponse(
        user=issued.user_profile,
        merged_cart_items=issued.merged_cart_items,
        dev_verification_token=issued.dev_verification_token,
    )


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    summary="Sign in and merge guest cart if present",
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> AuthSessionResponse:
    ip = _client_ip(request)
    _enforce_rate_limit(
        f"login:{ip}:{payload.email}",
        settings.login_rate_limit_attempts,
        settings.login_rate_limit_window_seconds,
    )
    service = AuthService(settings)
    issued = service.login(
        db,
        payload,
        user_agent=request.headers.get("User-Agent"),
        ip_address=ip,
        guest_cart_token=extract_guest_cart_token(request),
    )
    _set_auth_cookies(
        response,
        settings,
        access_token=issued.access_token,
        refresh_token=issued.refresh_token,
    )
    if issued.merged_cart_items > 0:
        response.delete_cookie(key=GUEST_CART_COOKIE_NAME, path="/")
        response.headers[GUEST_CART_CLEAR_HEADER_NAME] = "1"
    return AuthSessionResponse(
        user=issued.user_profile,
        merged_cart_items=issued.merged_cart_items,
    )


@router.post(
    "/logout",
    response_model=AuthMessageResponse,
    summary="Sign out and revoke current refresh session",
)
def logout(
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> AuthMessageResponse:
    service = AuthService(settings)
    service.logout(db, request.cookies.get(REFRESH_COOKIE_NAME))
    _clear_auth_cookies(response)
    return AuthMessageResponse(message="Signed out successfully.")


@router.post(
    "/refresh",
    response_model=AuthSessionResponse,
    summary="Rotate refresh token and issue new access cookie",
)
def refresh_session(
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> AuthSessionResponse:
    service = AuthService(settings)
    issued = service.refresh(
        db,
        request.cookies.get(REFRESH_COOKIE_NAME),
        user_agent=request.headers.get("User-Agent"),
        ip_address=_client_ip(request),
    )
    _set_auth_cookies(
        response,
        settings,
        access_token=issued.access_token,
        refresh_token=issued.refresh_token,
    )
    return AuthSessionResponse(user=issued.user_profile)


@router.post(
    "/verify-email",
    response_model=AuthMessageResponse,
    summary="Verify email using single-use token",
)
def verify_email(
    payload: VerifyEmailRequest,
    db: DbSession,
    settings: AppSettings,
) -> AuthMessageResponse:
    service = AuthService(settings)
    service.verify_email(db, payload)
    return AuthMessageResponse(message="Email address verified successfully.")


@router.post(
    "/resend-verification",
    response_model=AuthMessageResponse,
    summary="Resend email verification link for signed-in customer",
)
def resend_verification(
    user: CurrentUser,
    request: Request,
    db: DbSession,
    settings: AppSettings,
) -> AuthMessageResponse:
    _enforce_rate_limit(f"resend_verify:{user.id}", 3, 300)
    service = AuthService(settings)
    dev_token = service.resend_verification(db, user)
    return AuthMessageResponse(
        message="A new verification link has been sent to your email address.",
        dev_token=dev_token,
    )


@router.post(
    "/forgot-password",
    response_model=AuthMessageResponse,
    summary="Request password reset token",
)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
) -> AuthMessageResponse:
    ip = _client_ip(request)
    _enforce_rate_limit(
        f"forgot:{ip}:{payload.email}",
        settings.login_rate_limit_attempts,
        settings.login_rate_limit_window_seconds,
    )
    service = AuthService(settings)
    dev_token = service.forgot_password(db, payload)
    return AuthMessageResponse(
        message="If an account matches that email, a password reset link has been sent.",
        dev_token=dev_token,
    )


@router.post(
    "/reset-password",
    response_model=AuthMessageResponse,
    summary="Reset password with single-use expiring token",
)
def reset_password(
    payload: ResetPasswordRequest,
    db: DbSession,
    settings: AppSettings,
) -> AuthMessageResponse:
    service = AuthService(settings)
    service.reset_password(db, payload)
    return AuthMessageResponse(
        message="Password updated successfully. Please sign in with your new password."
    )


@router.post(
    "/change-password",
    response_model=AuthSessionResponse,
    summary="Change password for signed-in customer",
)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    auth_context: AuthContext,
    db: DbSession,
    settings: AppSettings,
) -> AuthSessionResponse:
    user, session_id = auth_context
    service = AuthService(settings)
    issued = service.change_password(
        db,
        user=user,
        current_session_id=session_id,
        payload=payload,
        user_agent=request.headers.get("User-Agent"),
        ip_address=_client_ip(request),
    )
    _set_auth_cookies(
        response,
        settings,
        access_token=issued.access_token,
        refresh_token=issued.refresh_token,
    )
    return AuthSessionResponse(user=issued.user_profile)
