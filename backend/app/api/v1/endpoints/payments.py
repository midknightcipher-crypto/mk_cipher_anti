"""Stripe payment session, webhook verification, status check, and refund endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, status

from app.api.deps import AppSettings, DbSession, OptionalUser, require_permissions
from app.models.auth import User
from app.repositories.user_repository import UserRepository
from app.schemas.order import OrderDetailResponse
from app.schemas.payment import (
    AdminPaymentEventListResponse,
    AdminPaymentListResponse,
    CreateStripePaymentRequest,
    CreateStripePaymentResponse,
    PaymentCancelRequest,
    PaymentConfigResponse,
    PaymentVerifyResponse,
    RefundCreateRequest,
    RefundResponse,
    WebhookAckResponse,
)
from app.services.payment_service import PaymentService

router = APIRouter(tags=["payments"])

PaymentsReader = Annotated[User, Depends(require_permissions("payments.read"))]
RefundsWriter = Annotated[User, Depends(require_permissions("refunds.write"))]


def _is_payment_admin(db: DbSession, user: User | None) -> bool:
    if user is None:
        return False
    roles = set(UserRepository.get_role_slugs(db, user.id))
    if "super_admin" in roles:
        return True
    perms = set(UserRepository.get_permission_codes(db, user.id))
    return "payments.read" in perms or "orders.read" in perms


@router.get(
    "/payments/config",
    response_model=PaymentConfigResponse,
    summary="Fetch public-safe Stripe configuration status (never exposes secrets)",
)
def get_payment_config(settings: AppSettings) -> PaymentConfigResponse:
    return PaymentService(settings).get_payment_config()


@router.post(
    "/payments/stripe/session",
    response_model=CreateStripePaymentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create or reuse a Stripe Checkout Session or PaymentIntent for an order",
)
def create_stripe_payment_session(
    payload: CreateStripePaymentRequest,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
    token: Annotated[str | None, Query()] = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> CreateStripePaymentResponse:
    return PaymentService(settings).create_stripe_payment(
        db,
        payload,
        user=user,
        guest_token=token,
        header_idempotency_key=idempotency_key,
        is_admin=_is_payment_admin(db, user),
    )


@router.get(
    "/payments/orders/{order_number}/verify",
    response_model=PaymentVerifyResponse,
    summary="Check authoritative payment confirmation status (never trusts frontend flags)",
)
def verify_order_payment(
    order_number: str,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
    session_id: Annotated[str | None, Query()] = None,
    token: Annotated[str | None, Query()] = None,
) -> PaymentVerifyResponse:
    return PaymentService(settings).verify_order_payment_status(
        db,
        order_number=order_number,
        session_id=session_id,
        user=user,
        guest_token=token,
    )


@router.post(
    "/payments/orders/{order_number}/cancel-checkout",
    response_model=OrderDetailResponse,
    summary="Mark an abandoned Stripe checkout attempt cancelled so customer can retry",
)
def cancel_stripe_checkout_return(
    order_number: str,
    payload: PaymentCancelRequest,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
    token: Annotated[str | None, Query()] = None,
) -> dict:
    return PaymentService(settings).handle_checkout_cancelled_return(
        db,
        order_number=order_number,
        payload=payload,
        user=user,
        guest_token=token,
    )


@router.post(
    "/webhooks/stripe",
    response_model=WebhookAckResponse,
    summary="Verified, idempotent Stripe webhook receiver",
)
async def stripe_webhook(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    stripe_signature: Annotated[str | None, Header(alias="Stripe-Signature")] = None,
) -> WebhookAckResponse:
    raw_body = await request.body()
    return PaymentService(settings).handle_stripe_webhook(
        db, raw_body=raw_body, sig_header=stripe_signature
    )


@router.post(
    "/admin/orders/{order_id}/refunds",
    response_model=RefundResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Issue a full or partial Stripe/manual refund (refunds.write RBAC)",
)
def issue_order_refund(
    order_id: UUID,
    payload: RefundCreateRequest,
    admin: RefundsWriter,
    db: DbSession,
    settings: AppSettings,
) -> RefundResponse:
    return PaymentService(settings).issue_refund(
        db, order_id=order_id, payload=payload, actor_id=admin.id
    )


@router.get(
    "/admin/payments",
    response_model=AdminPaymentListResponse,
    summary="List payment records with Stripe references (payments.read RBAC)",
)
def list_admin_payments(
    _admin: PaymentsReader,
    db: DbSession,
    settings: AppSettings,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    order_number: Annotated[str | None, Query()] = None,
    payment_status: Annotated[str | None, Query()] = None,
) -> AdminPaymentListResponse:
    return PaymentService(settings).list_admin_payments(
        db,
        page=page,
        page_size=page_size,
        order_number=order_number,
        payment_status=payment_status,
    )


@router.get(
    "/admin/payments/events",
    response_model=AdminPaymentEventListResponse,
    summary="List verified Stripe webhook events (payments.read RBAC)",
)
def list_admin_payment_events(
    _admin: PaymentsReader,
    db: DbSession,
    settings: AppSettings,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    event_type: Annotated[str | None, Query()] = None,
) -> AdminPaymentEventListResponse:
    return PaymentService(settings).list_admin_payment_events(
        db, page=page, page_size=page_size, event_type=event_type
    )
