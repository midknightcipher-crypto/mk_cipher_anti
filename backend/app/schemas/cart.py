"""Pydantic v2 DTOs for persistent guest/authenticated cart, coupons, and wishlist."""

from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.storefront import ProductCardResponse


class CartItemAddRequest(BaseModel):
    variant_id: UUID
    quantity: int = Field(default=1, ge=1, le=20)


class CartItemUpdateRequest(BaseModel):
    quantity: int = Field(ge=1, le=20)


class CartApplyCouponRequest(BaseModel):
    code: str = Field(min_length=2, max_length=50)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()


class AppliedCouponSummary(BaseModel):
    code: str
    title: str
    description: str | None = None
    discount_type: str
    discount_minor: int


class CartItemResponse(BaseModel):
    id: UUID
    variant_id: UUID
    product_id: UUID
    product_name: str
    product_slug: str
    sku: str
    size_code: str
    color_name: str
    color_hex: str
    image_url: str | None = None
    quantity: int
    unit_price_minor: int
    compare_at_price_minor: int | None = None
    previous_unit_price_minor: int | None = None
    price_changed: bool = False
    line_total_minor: int
    available_stock: int
    allow_backorder: bool = False
    is_available: bool
    unavailable_reason: str | None = None


class CartResponse(BaseModel):
    id: UUID | None = None
    currency: str = "INR"
    item_count: int = 0
    subtotal_minor: int = 0
    discount_minor: int = 0
    shipping_minor: int = 0
    free_shipping_threshold_minor: int = 299900
    free_shipping_remaining_minor: int = 299900
    total_minor: int = 0
    applied_coupon: AppliedCouponSummary | None = None
    coupon_warning: str | None = None
    can_checkout: bool = False
    warnings: list[str] = Field(default_factory=list)
    items: list[CartItemResponse] = Field(default_factory=list)


class CartValidationResponse(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)
    cart: CartResponse


class WishlistToggleRequest(BaseModel):
    product_id: UUID
    variant_id: UUID | None = None


class WishlistToggleResponse(BaseModel):
    product_id: UUID
    wishlisted: bool
    count: int


class WishlistMoveToCartRequest(BaseModel):
    variant_id: UUID | None = None
    quantity: int = Field(default=1, ge=1, le=20)


class WishlistItemResponse(BaseModel):
    id: UUID
    product_id: UUID
    variant_id: UUID | None = None
    selected_size_code: str | None = None
    selected_color_name: str | None = None
    is_available: bool = True
    unavailable_reason: str | None = None
    available_stock: int = 0
    product: ProductCardResponse


class WishlistResponse(BaseModel):
    count: int
    product_ids: list[UUID] = Field(default_factory=list)
    items: list[WishlistItemResponse] = Field(default_factory=list)


class WishlistMoveToCartResponse(BaseModel):
    message: str
    cart: CartResponse
    wishlist: WishlistResponse
