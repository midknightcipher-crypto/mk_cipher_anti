"""Shopping bag endpoints supporting guest cookies, coupons, validation, and logged-in carts."""

import secrets
from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.api.deps import AppSettings, DbSession, OptionalUser
from app.core.security import (
    GUEST_CART_COOKIE_NAME,
    GUEST_CART_HEADER_NAME,
    extract_guest_cart_token,
)
from app.schemas.cart import (
    CartApplyCouponRequest,
    CartItemAddRequest,
    CartItemUpdateRequest,
    CartResponse,
    CartValidationResponse,
)
from app.services.cart_service import CartService

router = APIRouter(prefix="/cart", tags=["cart"])


@router.get("", response_model=CartResponse, summary="Get active guest or customer shopping bag")
def get_cart(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
) -> CartResponse:
    return CartService(settings).get_cart(
        db,
        user_id=user.id if user else None,
        guest_token=extract_guest_cart_token(request),
    )


@router.post("/items", response_model=CartResponse, summary="Add product variant to shopping bag")
def add_cart_item(
    payload: CartItemAddRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
) -> CartResponse:
    guest_token = extract_guest_cart_token(request)
    if user is None and not guest_token:
        guest_token = secrets.token_urlsafe(32)
    if user is None and guest_token:
        response.set_cookie(
            key=GUEST_CART_COOKIE_NAME,
            value=guest_token,
            max_age=30 * 86400,
            httponly=True,
            secure=settings.cookie_secure,
            samesite=settings.cookie_samesite,
            path="/",
        )
        response.headers[GUEST_CART_HEADER_NAME] = guest_token
    return CartService(settings).add_item(
        db,
        user_id=user.id if user else None,
        guest_token=guest_token,
        payload=payload,
    )


@router.patch(
    "/items/{item_id}",
    response_model=CartResponse,
    summary="Update quantity of an item in the shopping bag",
)
def update_cart_item(
    item_id: UUID,
    payload: CartItemUpdateRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
) -> CartResponse:
    return CartService(settings).update_item(
        db,
        user_id=user.id if user else None,
        guest_token=extract_guest_cart_token(request),
        item_id=item_id,
        payload=payload,
    )


@router.delete(
    "/items/{item_id}",
    response_model=CartResponse,
    summary="Remove an item from the shopping bag",
)
def remove_cart_item(
    item_id: UUID,
    request: Request,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
) -> CartResponse:
    return CartService(settings).remove_item(
        db,
        user_id=user.id if user else None,
        guest_token=extract_guest_cart_token(request),
        item_id=item_id,
    )


@router.post(
    "/coupon",
    response_model=CartResponse,
    summary="Validate and apply a promotional coupon code strictly on the backend",
)
def apply_cart_coupon(
    payload: CartApplyCouponRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
) -> CartResponse:
    return CartService(settings).apply_coupon(
        db,
        user_id=user.id if user else None,
        guest_token=extract_guest_cart_token(request),
        payload=payload,
    )


@router.delete(
    "/coupon",
    response_model=CartResponse,
    summary="Remove applied coupon from shopping bag",
)
def remove_cart_coupon(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
) -> CartResponse:
    return CartService(settings).remove_coupon(
        db,
        user_id=user.id if user else None,
        guest_token=extract_guest_cart_token(request),
    )


@router.post(
    "/validate",
    response_model=CartValidationResponse,
    summary="Revalidate live prices, stock, and coupon before checkout",
)
def validate_cart(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
) -> CartValidationResponse:
    return CartService(settings).validate_for_checkout(
        db,
        user_id=user.id if user else None,
        guest_token=extract_guest_cart_token(request),
    )
