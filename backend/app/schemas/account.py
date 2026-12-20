"""Pydantic v2 DTOs for Module 11 Customer Account & Engagement."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.storefront import PaginationMeta


class AccountSummaryResponse(BaseModel):
    order_count: int
    active_orders_count: int
    wishlist_count: int
    address_count: int
    review_count: int
    return_count: int
    unread_notifications_count: int
    recently_viewed_count: int


class CustomerReviewItem(BaseModel):
    id: UUID
    product_id: UUID
    product_name: str
    product_slug: str
    product_image_url: str | None = None
    rating: int
    title: str | None = None
    body: str | None = None
    is_verified_purchase: bool
    status: str
    created_at: datetime


class CustomerReviewListResponse(BaseModel):
    items: list[CustomerReviewItem]
    meta: PaginationMeta


class ReturnPolicyResponse(BaseModel):
    return_window_days: int
    exchange_enabled: bool
    require_delivered: bool
    require_images_for_damaged: bool
    max_supporting_images: int
    allowed_reasons: list[str]


class ExchangeVariantOption(BaseModel):
    variant_id: UUID
    sku: str
    color_name: str
    size_code: str
    available: int


class EligibleOrderItem(BaseModel):
    order_item_id: UUID
    product_id: UUID | None = None
    variant_id: UUID | None = None
    product_name: str
    sku: str
    color_name: str | None = None
    size_code: str | None = None
    quantity: int
    image_url: str | None = None
    exchange_options: list[ExchangeVariantOption] = Field(default_factory=list)


class EligibleReturnOrderResponse(BaseModel):
    order_id: UUID
    order_number: str
    status: str
    delivered_at: datetime | None = None
    eligible_until: datetime | None = None
    items: list[EligibleOrderItem] = Field(default_factory=list)


class ReturnItemInput(BaseModel):
    order_item_id: UUID
    quantity: int = Field(gt=0, le=50)
    condition_notes: str | None = Field(default=None, max_length=500)


class CreateReturnRequestInput(BaseModel):
    order_number: str = Field(min_length=4, max_length=32)
    request_type: str = Field(default="return", pattern="^(return|exchange)$")
    exchange_variant_id: UUID | None = None
    reason: str = Field(min_length=3, max_length=180)
    customer_notes: str | None = Field(default=None, max_length=1000)
    supporting_image_urls: list[str] = Field(default_factory=list)
    items: list[ReturnItemInput] = Field(default_factory=list)


class ReturnItemSummary(BaseModel):
    id: UUID
    order_item_id: UUID
    product_name_snapshot: str | None = None
    sku_snapshot: str | None = None
    quantity: int
    condition_notes: str | None = None
    restock_approved: bool


class ReturnRequestResponse(BaseModel):
    id: UUID
    return_number: str
    order_id: UUID
    order_number: str
    request_type: str = "return"
    exchange_variant_id: UUID | None = None
    status: str
    inspection_status: str = "pending"
    reason: str
    customer_notes: str | None = None
    admin_notes: str | None = None
    supporting_image_urls: list[str] = Field(default_factory=list)
    requested_at: datetime | None = None
    received_at: datetime | None = None
    resolved_at: datetime | None = None
    created_at: datetime
    items: list[ReturnItemSummary] = Field(default_factory=list)


class ReturnRequestListResponse(BaseModel):
    items: list[ReturnRequestResponse]
    meta: PaginationMeta


class NotificationItem(BaseModel):
    id: UUID
    channel: str
    notification_type: str
    title: str
    message: str
    action_url: str | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationItem]
    unread_count: int
    meta: PaginationMeta


class NotificationReadUpdateRequest(BaseModel):
    is_read: bool = True


class NotificationReadAllResponse(BaseModel):
    updated_count: int
    unread_count: int = 0
