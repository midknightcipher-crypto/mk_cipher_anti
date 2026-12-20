"""Pydantic v2 DTOs for checkout, serviceability, orders, and order management."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.storefront import PaginationMeta


class CheckoutConfigResponse(BaseModel):
    guest_checkout_enabled: bool = True
    cod_enabled: bool = True
    stripe_enabled: bool = True
    cod_max_amount_minor: int = 2000000
    free_shipping_threshold_minor: int = 299900
    standard_shipping_minor: int = 14900
    currency: str = "INR"


class ServiceabilityResponse(BaseModel):
    postal_code: str
    serviceable: bool
    cod_available: bool
    estimated_days_min: int | None = None
    estimated_days_max: int | None = None
    shipping_minor: int = 0
    free_shipping_applied: bool = False
    message: str
    source: str = "standard_rules"


class CheckoutAddressInput(BaseModel):
    recipient_name: str = Field(min_length=2, max_length=150)
    phone: str = Field(min_length=7, max_length=32)
    line1: str = Field(min_length=3, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    landmark: str | None = Field(default=None, max_length=150)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    postal_code: str = Field(min_length=4, max_length=20)
    country_code: str = Field(default="IN", min_length=2, max_length=2)

    @field_validator("country_code")
    @classmethod
    def upper_country(cls, value: str) -> str:
        norm = value.strip().upper()
        if len(norm) != 2 or not norm.isalpha():
            raise ValueError("country_code must be a 2-letter ISO code.")
        return norm

    @field_validator("postal_code")
    @classmethod
    def strip_postal(cls, value: str) -> str:
        return value.strip()


class PlaceOrderRequest(BaseModel):
    contact_email: EmailStr
    contact_phone: str | None = Field(default=None, max_length=32)
    shipping_address_id: UUID | None = None
    shipping_address: CheckoutAddressInput | None = None
    use_shipping_as_billing: bool = True
    billing_address_id: UUID | None = None
    billing_address: CheckoutAddressInput | None = None
    payment_method: Literal["stripe", "cod"] = "stripe"
    customer_notes: str | None = Field(default=None, max_length=1000)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=120)

    @field_validator("contact_email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class CancelOrderRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class PaymentFailureRequest(BaseModel):
    failure_code: str | None = Field(default=None, max_length=80)
    failure_message: str | None = Field(default=None, max_length=500)


class AdminOrderStatusUpdateRequest(BaseModel):
    to_status: Literal[
        "pending_payment",
        "confirmed",
        "processing",
        "shipped",
        "delivered",
        "cancelled",
        "refunded",
        "partially_refunded",
    ]
    note: str | None = Field(default=None, max_length=500)


class OrderItemResponse(BaseModel):
    id: UUID
    product_id: UUID | None = None
    variant_id: UUID | None = None
    sku_snapshot: str
    product_name_snapshot: str
    color_snapshot: str | None = None
    size_snapshot: str | None = None
    image_url_snapshot: str | None = None
    quantity: int
    unit_price_minor: int
    discount_minor: int
    tax_minor: int
    line_total_minor: int


class OrderStatusEventResponse(BaseModel):
    id: UUID
    from_status: str | None = None
    to_status: str
    note: str | None = None
    created_at: datetime


class PaymentSummaryResponse(BaseModel):
    id: UUID
    provider: str
    provider_payment_intent_id: str | None = None
    provider_charge_id: str | None = None
    status: str
    currency: str
    amount_minor: int
    payment_method_type: str | None = None
    failure_code: str | None = None
    failure_message: str | None = None
    paid_at: datetime | None = None
    created_at: datetime


class OrderSummaryResponse(BaseModel):
    id: UUID
    order_number: str
    currency: str
    status: str
    payment_status: str
    fulfillment_status: str
    item_count: int
    subtotal_minor: int
    discount_minor: int
    shipping_minor: int
    tax_minor: int
    total_minor: int
    coupon_code_snapshot: str | None = None
    payment_method: str | None = None
    primary_image_url: str | None = None
    placed_at: datetime | None = None
    created_at: datetime


class OrderDetailResponse(BaseModel):
    id: UUID
    order_number: str
    user_id: UUID | None = None
    guest_email: str | None = None
    currency: str
    status: str
    payment_status: str
    fulfillment_status: str
    subtotal_minor: int
    discount_minor: int
    shipping_minor: int
    tax_minor: int
    total_minor: int
    coupon_code_snapshot: str | None = None
    shipping_address_snapshot: dict[str, Any]
    billing_address_snapshot: dict[str, Any]
    customer_notes: str | None = None
    can_cancel: bool = False
    placed_at: datetime | None = None
    paid_at: datetime | None = None
    cancelled_at: datetime | None = None
    created_at: datetime
    items: list[OrderItemResponse] = Field(default_factory=list)
    status_history: list[OrderStatusEventResponse] = Field(default_factory=list)
    payments: list[PaymentSummaryResponse] = Field(default_factory=list)
    guest_access_token: str | None = None


class OrderListResponse(BaseModel):
    items: list[OrderSummaryResponse]
    meta: PaginationMeta
