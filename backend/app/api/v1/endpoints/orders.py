"""Checkout, serviceability, customer order management, and admin transition endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, status

from app.api.deps import AppSettings, CurrentUser, DbSession, OptionalUser, require_permissions
from app.core.security import extract_guest_cart_token
from app.models.auth import User
from app.repositories.user_repository import UserRepository
from app.schemas.order import (
    AdminOrderStatusUpdateRequest,
    CancelOrderRequest,
    CheckoutConfigResponse,
    OrderDetailResponse,
    OrderListResponse,
    PaymentFailureRequest,
    PlaceOrderRequest,
    ServiceabilityResponse,
)
from app.services.order_service import OrderService

router = APIRouter(tags=["checkout-orders"])

OrdersWriter = Annotated[User, Depends(require_permissions("orders.write"))]


def _is_order_admin(db: DbSession, user: User | None) -> bool:
    if user is None:
        return False
    roles = set(UserRepository.get_role_slugs(db, user.id))
    if "super_admin" in roles:
        return True
    perms = set(UserRepository.get_permission_codes(db, user.id))
    return "orders.read" in perms


@router.get(
    "/checkout/config",
    response_model=CheckoutConfigResponse,
    summary="Fetch checkout feature flags and shipping rules",
)
def get_checkout_config(db: DbSession, settings: AppSettings) -> CheckoutConfigResponse:
    return OrderService(settings).get_checkout_config(db)


@router.get(
    "/checkout/serviceability",
    response_model=ServiceabilityResponse,
    summary="Check pincode delivery serviceability, ETA, COD eligibility, and shipping fee",
)
def check_serviceability(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
    postal_code: str = Query(min_length=4, max_length=20),
) -> ServiceabilityResponse:
    return OrderService(settings).check_serviceability(
        db,
        postal_code=postal_code,
        user_id=user.id if user else None,
        guest_token=extract_guest_cart_token(request),
    )


@router.post(
    "/checkout/orders",
    response_model=OrderDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create order transactionally with reserved inventory and snapshots",
)
def place_order(
    payload: PlaceOrderRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> OrderDetailResponse:
    return OrderService(settings).place_order(
        db,
        payload=payload,
        user=user,
        guest_token=extract_guest_cart_token(request),
        header_idempotency_key=idempotency_key,
    )


@router.get(
    "/orders",
    response_model=OrderListResponse,
    summary="List signed-in customer's order history",
)
def list_my_orders(
    user: CurrentUser,
    db: DbSession,
    settings: AppSettings,
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=10, ge=1, le=50),
) -> OrderListResponse:
    return OrderService(settings).list_my_orders(db, user.id, page=page, page_size=page_size)


@router.get(
    "/orders/{order_number}",
    response_model=OrderDetailResponse,
    summary="View order details, snapshots, payment state, and timeline",
)
def get_order_detail(
    order_number: str,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
    token: str | None = Query(default=None),
) -> OrderDetailResponse:
    return OrderService(settings).get_order_detail(
        db,
        order_number,
        user=user,
        guest_token=token,
        is_admin=_is_order_admin(db, user),
    )


@router.post(
    "/orders/{order_number}/cancel",
    response_model=OrderDetailResponse,
    summary="Cancel an eligible order and atomically release reserved inventory",
)
def cancel_order(
    order_number: str,
    payload: CancelOrderRequest,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
    token: str | None = Query(default=None),
) -> OrderDetailResponse:
    return OrderService(settings).cancel_order(
        db,
        order_number,
        payload,
        user=user,
        guest_token=token,
        is_admin=_is_order_admin(db, user),
    )


@router.post(
    "/orders/{order_number}/payment-failed",
    response_model=OrderDetailResponse,
    summary="Record a payment failure without marking the order paid",
)
def record_payment_failure(
    order_number: str,
    payload: PaymentFailureRequest,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
    token: str | None = Query(default=None),
) -> OrderDetailResponse:
    return OrderService(settings).mark_payment_failed(
        db,
        order_number,
        payload,
        user=user,
        guest_token=token,
    )


@router.patch(
    "/admin/orders/{order_id}/status",
    response_model=OrderDetailResponse,
    summary="Admin-enforced order state transition",
)
def admin_update_order_status(
    order_id: UUID,
    payload: AdminOrderStatusUpdateRequest,
    admin: OrdersWriter,
    db: DbSession,
    settings: AppSettings,
) -> OrderDetailResponse:
    return OrderService(settings).admin_transition_status(db, order_id, payload, actor_id=admin.id)
