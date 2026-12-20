"""Pydantic v2 DTOs for admin product, variant, media, and taxonomy management."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.storefront import PaginationMeta


class AdminProductListItem(BaseModel):
    id: UUID
    name: str
    slug: str
    sku_prefix: str | None = None
    category_id: UUID
    category_name: str
    category_slug: str
    currency: str
    base_price_minor: int
    compare_at_price_minor: int | None = None
    status: str
    is_featured: bool
    is_new_arrival: bool
    variant_count: int
    total_stock: int
    primary_image_url: str | None = None
    updated_at: datetime


class AdminProductListResponse(BaseModel):
    items: list[AdminProductListItem]
    meta: PaginationMeta


class AdminProductImageResponse(BaseModel):
    id: UUID
    media_asset_id: UUID
    public_id: str
    url: str
    secure_url: str
    alt_text: str | None = None
    color_id: UUID | None = None
    color_name: str | None = None
    is_primary: bool
    sort_order: int


class AdminVariantResponse(BaseModel):
    id: UUID
    product_id: UUID
    sku: str
    size_id: UUID
    size_code: str
    size_name: str
    color_id: UUID
    color_name: str
    color_hex: str
    price_override_minor: int | None = None
    compare_at_price_minor: int | None = None
    effective_price_minor: int
    weight_grams: int | None = None
    is_active: bool
    quantity_on_hand: int
    quantity_reserved: int
    available_stock: int
    low_stock_threshold: int
    allow_backorder: bool


class AdminProductDetailResponse(BaseModel):
    id: UUID
    department_id: UUID | None = None
    category_id: UUID
    category_name: str
    category_slug: str
    name: str
    slug: str
    sku_prefix: str | None = None
    short_description: str | None = None
    description: str | None = None
    fabric_composition: str | None = None
    care_instructions: str | None = None
    fit_type: str | None = None
    model_info: str | None = None
    currency: str
    base_price_minor: int
    compare_at_price_minor: int | None = None
    tax_rate_bps: int
    status: str
    is_featured: bool
    is_new_arrival: bool
    attributes_json: dict[str, Any] = Field(default_factory=dict)
    seo_title: str | None = None
    seo_description: str | None = None
    tag_ids: list[UUID] = Field(default_factory=list)
    collection_ids: list[UUID] = Field(default_factory=list)
    images: list[AdminProductImageResponse] = Field(default_factory=list)
    variants: list[AdminVariantResponse] = Field(default_factory=list)
    has_order_history: bool = False
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class AdminProductCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    slug: str = Field(min_length=2, max_length=200)
    category_id: UUID
    department_id: UUID | None = None
    sku_prefix: str | None = Field(default=None, max_length=40)
    short_description: str | None = Field(default=None, max_length=400)
    description: str | None = None
    fabric_composition: str | None = Field(default=None, max_length=255)
    care_instructions: str | None = None
    fit_type: str | None = Field(default=None, max_length=80)
    model_info: str | None = Field(default=None, max_length=255)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    base_price_minor: int = Field(ge=0)
    compare_at_price_minor: int | None = Field(default=None, ge=0)
    tax_rate_bps: int = Field(default=1200, ge=0, le=10000)
    status: Literal["draft", "active", "archived"] = "draft"
    is_featured: bool = False
    is_new_arrival: bool = False
    attributes_json: dict[str, Any] = Field(default_factory=dict)
    seo_title: str | None = Field(default=None, max_length=160)
    seo_description: str | None = Field(default=None, max_length=320)
    tag_ids: list[UUID] = Field(default_factory=list)
    collection_ids: list[UUID] = Field(default_factory=list)

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, value: str) -> str:
        return value.strip().lower().replace(" ", "-")

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.strip().upper()


class AdminProductUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=180)
    slug: str | None = Field(default=None, min_length=2, max_length=200)
    category_id: UUID | None = None
    sku_prefix: str | None = Field(default=None, max_length=40)
    short_description: str | None = Field(default=None, max_length=400)
    description: str | None = None
    fabric_composition: str | None = Field(default=None, max_length=255)
    care_instructions: str | None = None
    fit_type: str | None = Field(default=None, max_length=80)
    model_info: str | None = Field(default=None, max_length=255)
    base_price_minor: int | None = Field(default=None, ge=0)
    compare_at_price_minor: int | None = Field(default=None, ge=0)
    clear_compare_at_price: bool = False
    tax_rate_bps: int | None = Field(default=None, ge=0, le=10000)
    status: Literal["draft", "active", "archived"] | None = None
    is_featured: bool | None = None
    is_new_arrival: bool | None = None
    attributes_json: dict[str, Any] | None = None
    seo_title: str | None = Field(default=None, max_length=160)
    seo_description: str | None = Field(default=None, max_length=320)
    tag_ids: list[UUID] | None = None
    collection_ids: list[UUID] | None = None

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, value: str | None) -> str | None:
        return value.strip().lower().replace(" ", "-") if value is not None else None


class AdminVariantCreateRequest(BaseModel):
    size_id: UUID
    color_id: UUID
    sku: str = Field(min_length=2, max_length=80)
    price_override_minor: int | None = Field(default=None, ge=0)
    compare_at_price_minor: int | None = Field(default=None, ge=0)
    weight_grams: int | None = Field(default=None, ge=0)
    quantity_on_hand: int = Field(default=0, ge=0)
    low_stock_threshold: int = Field(default=5, ge=0)
    allow_backorder: bool = False
    is_active: bool = True

    @field_validator("sku")
    @classmethod
    def normalize_sku(cls, value: str) -> str:
        return value.strip().upper()


class AdminVariantUpdateRequest(BaseModel):
    sku: str | None = Field(default=None, min_length=2, max_length=80)
    price_override_minor: int | None = Field(default=None, ge=0)
    clear_price_override: bool = False
    compare_at_price_minor: int | None = Field(default=None, ge=0)
    weight_grams: int | None = Field(default=None, ge=0)
    quantity_on_hand: int | None = Field(default=None, ge=0)
    low_stock_threshold: int | None = Field(default=None, ge=0)
    allow_backorder: bool | None = None
    is_active: bool | None = None
    stock_reason: str | None = Field(default=None, max_length=255)

    @field_validator("sku")
    @classmethod
    def normalize_sku(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None


class AdminProductImageUpdateRequest(BaseModel):
    alt_text: str | None = Field(default=None, max_length=255)
    color_id: UUID | None = None
    clear_color: bool = False
    is_primary: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=1000)


class AdminCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    department_id: UUID | None = None
    parent_id: UUID | None = None
    name: str
    slug: str
    description: str | None = None
    seo_title: str | None = None
    seo_description: str | None = None
    sort_order: int
    is_active: bool


class AdminCategoryCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=140)
    parent_id: UUID | None = None
    description: str | None = None
    seo_title: str | None = Field(default=None, max_length=160)
    seo_description: str | None = Field(default=None, max_length=320)
    sort_order: int = Field(default=0, ge=0)
    is_active: bool = True

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, value: str) -> str:
        return value.strip().lower().replace(" ", "-")


class AdminCategoryUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    parent_id: UUID | None = None
    description: str | None = None
    seo_title: str | None = Field(default=None, max_length=160)
    seo_description: str | None = Field(default=None, max_length=320)
    sort_order: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class AdminSizeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    size_group: str
    sort_order: int
    is_active: bool


class AdminSizeCreateRequest(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=60)
    size_group: Literal["alpha", "numeric", "one_size"] = "alpha"
    sort_order: int = Field(default=0, ge=0)
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()


class AdminColorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    hex_code: str
    sort_order: int
    is_active: bool


class AdminColorCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    slug: str = Field(min_length=2, max_length=80)
    hex_code: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    sort_order: int = Field(default=0, ge=0)
    is_active: bool = True

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, value: str) -> str:
        return value.strip().lower().replace(" ", "-")

    @field_validator("hex_code")
    @classmethod
    def normalize_hex(cls, value: str) -> str:
        return value.strip().upper()


class AdminTagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str


class AdminTagCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    slug: str = Field(min_length=2, max_length=80)

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, value: str) -> str:
        return value.strip().lower().replace(" ", "-")


class AdminReviewModerateRequest(BaseModel):
    status: Literal["pending", "approved", "rejected"]
