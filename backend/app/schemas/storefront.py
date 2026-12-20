"""Pydantic v2 DTOs for homepage, catalog, product detail, search, newsletter, and contact."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int


class MediaAssetSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_image_id: UUID | None = None
    url: str
    secure_url: str
    alt_text: str | None = None
    width: int | None = None
    height: int | None = None
    color_id: UUID | None = None
    color_slug: str | None = None
    is_primary: bool = False
    sort_order: int = 0


class ColorSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    hex_code: str


class SizeSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    size_group: str


class CategorySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    description: str | None = None
    image_url: str | None = None
    parent_slug: str | None = None
    product_count: int = 0
    seo_title: str | None = None
    seo_description: str | None = None


class CategoryTreeResponse(CategorySummary):
    subcategories: list[CategorySummary] = Field(default_factory=list)


class SizeFacetItem(BaseModel):
    code: str
    name: str
    count: int


class ColorFacetItem(BaseModel):
    slug: str
    name: str
    hex_code: str
    count: int


class ProductTypeFacetItem(BaseModel):
    slug: str
    name: str
    count: int


class PriceRangeFacet(BaseModel):
    min_minor: int = 0
    max_minor: int = 0


class StringFacetItem(BaseModel):
    value: str
    count: int


class AvailabilityCounts(BaseModel):
    in_stock: int = 0
    out_of_stock: int = 0
    all: int = 0


class CatalogFacets(BaseModel):
    sizes: list[SizeFacetItem] = Field(default_factory=list)
    colors: list[ColorFacetItem] = Field(default_factory=list)
    product_types: list[ProductTypeFacetItem] = Field(default_factory=list)
    fits: list[StringFacetItem] = Field(default_factory=list)
    patterns: list[StringFacetItem] = Field(default_factory=list)
    availability: AvailabilityCounts = Field(default_factory=AvailabilityCounts)
    price_range: PriceRangeFacet = Field(default_factory=PriceRangeFacet)


class AppliedCatalogFilters(BaseModel):
    category: str | None = None
    subcategory: str | None = None
    sizes: list[str] = Field(default_factory=list)
    colors: list[str] = Field(default_factory=list)
    product_types: list[str] = Field(default_factory=list)
    fits: list[str] = Field(default_factory=list)
    patterns: list[str] = Field(default_factory=list)
    availability: str = "in_stock"
    min_price: int | None = None
    max_price: int | None = None
    sort_by: str = "newest"


class SearchSuggestionProduct(BaseModel):
    id: UUID
    name: str
    slug: str
    category_name: str
    sku_prefix: str | None = None
    price_minor: int
    currency: str
    image_url: str | None = None


class SearchSuggestionCategory(BaseModel):
    id: UUID
    name: str
    slug: str
    parent_slug: str | None = None


class SearchSuggestionsResponse(BaseModel):
    query: str
    products: list[SearchSuggestionProduct] = Field(default_factory=list)
    categories: list[SearchSuggestionCategory] = Field(default_factory=list)
    popular_terms: list[str] = Field(default_factory=list)


class RecentSearchItem(BaseModel):
    id: UUID
    query: str
    searched_at: datetime


class RecordSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=120)


class CategoryDetailResponse(CategorySummary):
    parent: CategorySummary | None = None
    subcategories: list[CategorySummary] = Field(default_factory=list)
    facets: CatalogFacets = Field(default_factory=CatalogFacets)


class CollectionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    description: str | None = None
    banner_url: str | None = None
    is_featured: bool = False
    product_count: int = 0


class BannerSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    subtitle: str | None = None
    cta_label: str | None = None
    cta_url: str | None = None
    placement: str
    desktop_image_url: str | None = None
    mobile_image_url: str | None = None


class ProductCardResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    category_name: str
    category_slug: str
    currency: str
    base_price_minor: int
    compare_at_price_minor: int | None = None
    primary_image_url: str | None = None
    secondary_image_url: str | None = None
    primary_image_alt: str | None = None
    is_featured: bool = False
    is_new_arrival: bool = False
    available_stock: int
    colors: list[ColorSummary] = Field(default_factory=list)
    default_variant_id: UUID | None = None
    total_sold: int = 0


class ProductVariantResponse(BaseModel):
    id: UUID
    sku: str
    size: SizeSummary
    color: ColorSummary
    price_minor: int
    compare_at_price_minor: int | None = None
    available_stock: int
    in_stock: bool
    low_stock: bool
    allow_backorder: bool


class ProductReviewItem(BaseModel):
    id: UUID
    author_name: str
    rating: int
    title: str | None = None
    body: str | None = None
    is_verified_purchase: bool = False
    status: str = "approved"
    created_at: datetime


class ProductReviewSummary(BaseModel):
    average_rating: float = 0.0
    total_reviews: int = 0
    rating_counts: dict[str, int] = Field(
        default_factory=lambda: {"5": 0, "4": 0, "3": 0, "2": 0, "1": 0}
    )


class ProductReviewCreateRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    title: str | None = Field(default=None, max_length=160)
    body: str = Field(min_length=10, max_length=2000)

    @field_validator("title", "body")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class ProductReviewsResponse(BaseModel):
    summary: ProductReviewSummary
    items: list[ProductReviewItem]


class ProductDetailResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    sku_prefix: str | None = None
    short_description: str | None = None
    description: str | None = None
    fabric_composition: str | None = None
    care_instructions: str | None = None
    fit_type: str | None = None
    model_info: str | None = None
    specifications: dict[str, Any] = Field(default_factory=dict)
    category: CategorySummary
    parent_category: CategorySummary | None = None
    currency: str
    base_price_minor: int
    compare_at_price_minor: int | None = None
    discount_percent: int | None = None
    is_featured: bool = False
    is_new_arrival: bool = False
    available_stock: int
    images: list[MediaAssetSummary] = Field(default_factory=list)
    variants: list[ProductVariantResponse] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    review_summary: ProductReviewSummary = Field(default_factory=ProductReviewSummary)
    reviews: list[ProductReviewItem] = Field(default_factory=list)
    related_products: list[ProductCardResponse] = Field(default_factory=list)
    seo_title: str | None = None
    seo_description: str | None = None


class ProductListResponse(BaseModel):
    items: list[ProductCardResponse]
    meta: PaginationMeta
    category: CategorySummary | None = None
    active_subcategory: CategorySummary | None = None
    collection: CollectionSummary | None = None
    query: str | None = None
    subcategories: list[CategorySummary] = Field(default_factory=list)
    facets: CatalogFacets = Field(default_factory=CatalogFacets)
    applied_filters: AppliedCatalogFilters = Field(default_factory=AppliedCatalogFilters)


class AnnouncementConfig(BaseModel):
    enabled: bool = True
    message: str
    cta_label: str | None = None
    cta_url: str | None = None


class BrandStoryConfig(BaseModel):
    eyebrow: str = "Our Philosophy"
    title: str
    subtitle: str | None = None
    body: str
    image_url: str | None = None
    cta_label: str | None = None
    cta_url: str | None = None
    highlights: list[dict[str, str]] = Field(default_factory=list)


class ServiceBenefitItem(BaseModel):
    icon: str
    title: str
    description: str


class FooterLinkItem(BaseModel):
    label: str
    href: str


class FooterColumn(BaseModel):
    heading: str
    links: list[FooterLinkItem]


class SocialLink(BaseModel):
    platform: str
    url: str


class FooterConfig(BaseModel):
    brand_name: str
    tagline: str
    description: str
    columns: list[FooterColumn]
    socials: list[SocialLink]
    support_email: str
    support_hours: str
    default_currency: str = "INR"


class HomepageSectionPayload(BaseModel):
    id: UUID
    section_key: str
    section_type: str
    title: str | None = None
    subtitle: str | None = None
    sort_order: int
    is_active: bool
    config: dict[str, Any] = Field(default_factory=dict)
    banner: BannerSummary | None = None
    products: list[ProductCardResponse] = Field(default_factory=list)
    categories: list[CategorySummary] = Field(default_factory=list)
    collections: list[CollectionSummary] = Field(default_factory=list)
    cta_label: str | None = None
    cta_url: str | None = None


class StorefrontChromeResponse(BaseModel):
    announcement: AnnouncementConfig
    nav_categories: list[CategorySummary]
    footer: FooterConfig


class HomepageResponse(BaseModel):
    chrome: StorefrontChromeResponse
    sections: list[HomepageSectionPayload]
    generated_at: datetime


class RecordRecentlyViewedRequest(BaseModel):
    product_id: UUID


class NewsletterSubscribeRequest(BaseModel):
    email: EmailStr
    source: str = Field(default="homepage", max_length=60)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class NewsletterSubscribeResponse(BaseModel):
    message: str
    already_subscribed: bool = False
    email: str


class ContactMessageRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=32)
    subject: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=10, max_length=4000)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("name", "subject", "message")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class ContactMessageResponse(BaseModel):
    id: UUID
    message: str
