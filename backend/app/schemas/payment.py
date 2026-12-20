"""Pydantic v2 DTOs for Stripe payment sessions, webhooks, verification, and refunds."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.storefront import PaginationMeta


class PaymentConfigResponse(BaseModel):
    provider: str = "stripe"
    configured: bool
    webhook_configured: bool
    mode: Literal["test", "live", "unconfigured"]
    inr_enabled: bool
    currency: str
    supported_flows: list[str] = Field(
        default_factory=lambda: ["checkout_session", "payment_intent"]
    )


class CreateStripePaymentRequest(BaseModel):
    order_number: str = Field(min_length=4, max_length=32)
    flow: Literal["checkout_session", "payment_intent"] = "checkout_session"
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=120)


class CreateStripePaymentResponse(BaseModel):
    payment_id: UUID
    order_id: UUID
    order_number: str
    flow: Literal["checkout_session", "payment_intent"]
    status: str
    currency: str
    amount_minor: int
    checkout_session_id: str | None = None
    checkout_url: str | None = None
    payment_intent_id: str | None = None
    client_secret: str | None = None
    reused: bool = False


class PaymentCancelRequest(BaseModel):
    session_id: str | None = Field(default=None, max_length=150)
    reason: str | None = Field(default=None, max_length=500)


class PaymentVerifyResponse(BaseModel):
    order_number: str
    order_status: str
    payment_status: str
    verified_by_stripe: bool
    message: str
    paid_at: datetime | None = None


class WebhookAckResponse(BaseModel):
    received: bool = True
    duplicate: bool = False
    event_id: str
    event_type: str
    processing_status: str


class RefundCreateRequest(BaseModel):
    amount_minor: int | None = Field(default=None, gt=0)
    reason: str | None = Field(default=None, max_length=500)
    stripe_reason: Literal["duplicate", "fraudulent", "requested_by_customer"] | None = (
        "requested_by_customer"
    )
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=120)


class RefundResponse(BaseModel):
    id: UUID
    order_id: UUID
    payment_id: UUID | None = None
    provider: str
    provider_refund_id: str | None = None
    currency: str
    amount_minor: int
    status: str
    reason: str | None = None
    refunded_at: datetime | None = None
    created_at: datetime


class AdminPaymentRecordResponse(BaseModel):
    id: UUID
    order_id: UUID
    order_number: str
    provider: str
    provider_payment_intent_id: str | None = None
    provider_charge_id: str | None = None
    currency: str
    amount_minor: int
    status: str
    payment_method_type: str | None = None
    failure_code: str | None = None
    failure_message: str | None = None
    paid_at: datetime | None = None
    created_at: datetime
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class AdminPaymentListResponse(BaseModel):
    items: list[AdminPaymentRecordResponse]
    meta: PaginationMeta


class AdminPaymentEventResponse(BaseModel):
    id: UUID
    payment_id: UUID | None = None
    provider: str
    external_event_id: str
    event_type: str
    signature_verified: bool
    processing_status: str
    error_message: str | None = None
    processed_at: datetime | None = None
    created_at: datetime


class AdminPaymentEventListResponse(BaseModel):
    items: list[AdminPaymentEventResponse]
    meta: PaginationMeta
