"""Pydantic v2 DTOs for Module 12 Complete Admin Dashboard."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.storefront import PaginationMeta


# ---- Dashboard Analytics ----
class RevenueTrendPoint(BaseModel):
    date: str
    revenue_minor: int
    order_count: int


class BestSellerMetric(BaseModel):
    product_id: UUID | None = None
    product_name: str
    sku: str
    units_sold: int
    revenue_minor: int


class LowStockMetric(BaseModel):
    variant_id: UUID
    product_id: UUID
    product_name: str
    sku: str
    color_name: str
    size_code: str
    quantity_on_hand: int
    quantity_reserved: int
    available: int
    low_stock_threshold: int


class RecentOrderMetric(BaseModel):
    id: UUID
    order_number: str
    customer_label: str
    status: str
    payment_status: str
    total_minor: int
    currency: str
    created_at: datetime


class NewCustomerMetric(BaseModel):
    id: UUID
    email: str
    full_name: str
    created_at: datetime


class DashboardAnalyticsResponse(BaseModel):
    currency: str = "INR"
    total_sales_minor: int
    total_orders: int
    pending_orders: int
    delivered_orders: int
    new_customers_30d: int
    low_stock_count: int
    revenue_trend: list[RevenueTrendPoint] = Field(default_factory=list)
    best_sellers: list[BestSellerMetric] = Field(default_factory=list)
    low_stock_products: list[LowStockMetric] = Field(default_factory=list)
    recent_orders: list[RecentOrderMetric] = Field(default_factory=list)
    new_customers: list[NewCustomerMetric] = Field(default_factory=list)


# ---- Collections ----
class AdminCollectionResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str | None = None
    is_featured: bool
    is_active: bool
    sort_order: int
    product_count: int = 0
    created_at: datetime


class AdminCollectionListResponse(BaseModel):
    items: list[AdminCollectionResponse]
    meta: PaginationMeta


class AdminCollectionCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=140)
    description: str | None = Field(default=None, max_length=1000)
    is_featured: bool = False
    is_active: bool = True
    sort_order: int = 0


class AdminCollectionUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    is_featured: bool | None = None
    is_active: bool | None = None
    sort_order: int | None = None


# ---- Inventory ----
class AdminInventoryItem(BaseModel):
    variant_id: UUID
    product_id: UUID
    product_name: str
    product_slug: str
    sku: str
    color_name: str
    size_code: str
    quantity_on_hand: int
    quantity_reserved: int
    available: int
    low_stock_threshold: int
    is_low_stock: bool
    allow_backorder: bool
    updated_at: datetime


class AdminInventoryListResponse(BaseModel):
    items: list[AdminInventoryItem]
    meta: PaginationMeta


class AdminInventoryAdjustRequest(BaseModel):
    quantity_delta: int = Field(ge=-10000, le=10000)
    movement_type: Literal["purchase", "adjustment", "damage", "return"] = "adjustment"
    reason: str = Field(min_length=3, max_length=500)
    low_stock_threshold: int | None = Field(default=None, ge=0, le=1000)

    @field_validator("quantity_delta")
    @classmethod
    def reject_zero_delta(cls, v: int) -> int:
        if v == 0:
            raise ValueError("quantity_delta must be non-zero.")
        return v


class AdminInventoryMovementItem(BaseModel):
    id: UUID
    variant_id: UUID
    sku: str
    product_name: str
    movement_type: str
    quantity_delta: int
    quantity_before: int
    quantity_after: int
    reason: str | None = None
    created_at: datetime


class AdminInventoryMovementListResponse(BaseModel):
    items: list[AdminInventoryMovementItem]
    meta: PaginationMeta


# ---- Orders ----
class AdminOrderSummaryItem(BaseModel):
    id: UUID
    order_number: str
    customer_email: str
    status: str
    payment_status: str
    fulfillment_status: str
    subtotal_minor: int
    discount_minor: int
    shipping_minor: int
    total_minor: int
    currency: str
    item_count: int
    created_at: datetime


class AdminOrderListResponse(BaseModel):
    items: list[AdminOrderSummaryItem]
    meta: PaginationMeta


# ---- Customers ----
class AdminCustomerItem(BaseModel):
    id: UUID
    email: str
    first_name: str
    last_name: str
    phone: str | None = None
    is_active: bool
    is_email_verified: bool
    order_count: int
    total_spent_minor: int
    roles: list[str] = Field(default_factory=list)
    created_at: datetime


class AdminCustomerListResponse(BaseModel):
    items: list[AdminCustomerItem]
    meta: PaginationMeta


# ---- Coupons ----
class AdminCouponItem(BaseModel):
    id: UUID
    code: str
    title: str
    description: str | None = None
    discount_type: str
    discount_value: int
    min_order_amount_minor: int
    max_discount_amount_minor: int | None = None
    usage_limit_total: int | None = None
    usage_limit_per_user: int | None = None
    used_count: int
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    is_active: bool
    created_at: datetime


class AdminCouponListResponse(BaseModel):
    items: list[AdminCouponItem]
    meta: PaginationMeta


class AdminCouponCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=50)
    title: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    discount_type: Literal["percentage", "fixed_amount", "free_shipping"]
    discount_value: int = Field(ge=0)
    min_order_amount_minor: int = Field(default=0, ge=0)
    max_discount_amount_minor: int | None = Field(default=None, ge=0)
    usage_limit_total: int | None = Field(default=None, gt=0)
    usage_limit_per_user: int | None = Field(default=None, gt=0)
    is_active: bool = True


class AdminCouponUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    discount_value: int | None = Field(default=None, ge=0)
    min_order_amount_minor: int | None = Field(default=None, ge=0)
    max_discount_amount_minor: int | None = Field(default=None, ge=0)
    usage_limit_total: int | None = Field(default=None, gt=0)
    is_active: bool | None = None


# ---- Banners ----
class AdminBannerItem(BaseModel):
    id: UUID
    title: str
    subtitle: str | None = None
    cta_label: str | None = None
    cta_url: str | None = None
    placement: str
    sort_order: int
    is_active: bool
    created_at: datetime


class AdminBannerListResponse(BaseModel):
    items: list[AdminBannerItem]
    meta: PaginationMeta


class AdminBannerCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    subtitle: str | None = Field(default=None, max_length=320)
    cta_label: str | None = Field(default=None, max_length=80)
    cta_url: str | None = Field(default=None, max_length=500)
    placement: Literal["hero", "mid_page", "collection", "announcement"] = "hero"
    sort_order: int = 0
    is_active: bool = True


# ---- Reviews ----
class AdminReviewItem(BaseModel):
    id: UUID
    product_id: UUID
    product_name: str
    product_slug: str
    user_email: str
    rating: int
    title: str | None = None
    body: str | None = None
    is_verified_purchase: bool
    status: str
    created_at: datetime


class AdminReviewListResponse(BaseModel):
    items: list[AdminReviewItem]
    meta: PaginationMeta


# ---- Returns ----
class AdminReturnItem(BaseModel):
    id: UUID
    return_number: str
    order_id: UUID
    order_number: str
    customer_email: str | None = None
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


class AdminReturnListResponse(BaseModel):
    items: list[AdminReturnItem]
    meta: PaginationMeta


class AdminReturnUpdateRequest(BaseModel):
    status: Literal[
        "requested", "approved", "rejected", "pickup_scheduled", "received", "refunded", "closed"
    ]
    inspection_status: Literal["pending", "passed", "failed", "partial"] | None = None
    admin_notes: str | None = Field(default=None, max_length=1000)
    restock_items: bool = False


class AdminReturnRefundRequest(BaseModel):
    amount_minor: int | None = Field(default=None, gt=0)
    reason: str | None = Field(default=None, max_length=500)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=120)


class AdminReturnPolicyUpdateRequest(BaseModel):
    return_window_days: int = Field(ge=0, le=365)
    exchange_enabled: bool = True
    require_delivered: bool = True
    require_images_for_damaged: bool = False
    max_supporting_images: int = Field(ge=0, le=10, default=4)
    allowed_reasons: list[str] = Field(default_factory=list)


# ---- Refunds ----
class AdminRefundItem(BaseModel):
    id: UUID
    order_id: UUID
    order_number: str
    provider: str
    provider_refund_id: str | None = None
    currency: str
    amount_minor: int
    status: str
    reason: str | None = None
    refunded_at: datetime | None = None
    created_at: datetime


class AdminRefundListResponse(BaseModel):
    items: list[AdminRefundItem]
    meta: PaginationMeta


# ---- Contact Messages ----
class AdminContactMessageItem(BaseModel):
    id: UUID
    name: str
    email: str
    phone: str | None = None
    subject: str
    message: str
    status: str
    admin_notes: str | None = None
    resolved_at: datetime | None = None
    created_at: datetime


class AdminContactMessageListResponse(BaseModel):
    items: list[AdminContactMessageItem]
    meta: PaginationMeta


class AdminContactMessageUpdateRequest(BaseModel):
    status: Literal["new", "in_progress", "resolved", "spam"]
    admin_notes: str | None = Field(default=None, max_length=1000)


# ---- Newsletter ----
class AdminNewsletterItem(BaseModel):
    id: UUID
    email: str
    source: str
    is_active: bool
    subscribed_at: datetime
    unsubscribed_at: datetime | None = None


class AdminNewsletterListResponse(BaseModel):
    items: list[AdminNewsletterItem]
    meta: PaginationMeta


class AdminNewsletterUpdateRequest(BaseModel):
    is_active: bool


# ---- Site Settings ----
class AdminSiteSettingItem(BaseModel):
    id: UUID
    setting_key: str
    value_json: dict[str, Any]
    group_name: str
    description: str | None = None
    is_public: bool
    updated_at: datetime


# ---- Activity Logs ----
class AdminActivityLogItem(BaseModel):
    id: UUID
    actor_email: str | None = None
    action: str
    entity_type: str
    entity_id: UUID | None = None
    changes_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AdminActivityLogListResponse(BaseModel):
    items: list[AdminActivityLogItem]
    meta: PaginationMeta


# ---- Roles & Staff ----
class AdminRoleItem(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str | None = None
    is_system: bool
    permissions: list[str] = Field(default_factory=list)


class AdminStaffUserUpdateRolesRequest(BaseModel):
    role_slugs: list[str] = Field(min_length=1)
