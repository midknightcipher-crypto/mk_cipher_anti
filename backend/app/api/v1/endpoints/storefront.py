"""Public storefront, homepage, catalog, search, recently viewed, newsletter, and contact APIs."""

import secrets

from fastapi import APIRouter, Query, Request, Response, status

from app.api.deps import AppSettings, CurrentUser, DbSession, OptionalUser
from app.core.exceptions import AppError
from app.core.rate_limit import auth_rate_limiter
from app.core.security import VISITOR_COOKIE_NAME
from app.repositories.catalog_repository import CatalogRepository
from app.schemas.storefront import (
    CategoryDetailResponse,
    CategoryTreeResponse,
    CollectionSummary,
    ContactMessageRequest,
    ContactMessageResponse,
    HomepageResponse,
    NewsletterSubscribeRequest,
    NewsletterSubscribeResponse,
    ProductCardResponse,
    ProductDetailResponse,
    ProductListResponse,
    ProductReviewCreateRequest,
    ProductReviewsResponse,
    RecentSearchItem,
    RecordRecentlyViewedRequest,
    RecordSearchRequest,
    SearchSuggestionsResponse,
    StorefrontChromeResponse,
)
from app.services.admin_catalog_service import AdminCatalogService
from app.services.storefront_service import StorefrontService

router = APIRouter(tags=["storefront"])


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.get(
    "/storefront/chrome",
    response_model=StorefrontChromeResponse,
    summary="Fetch announcement bar, header categories, and footer configuration",
)
def get_storefront_chrome(db: DbSession, settings: AppSettings) -> StorefrontChromeResponse:
    return StorefrontService(settings).get_chrome(db)


@router.get(
    "/storefront/homepage",
    response_model=HomepageResponse,
    summary="Fetch complete admin-ordered homepage sections and live product data",
)
def get_homepage(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
) -> HomepageResponse:
    visitor_token = request.cookies.get(VISITOR_COOKIE_NAME)
    return StorefrontService(settings).get_homepage(
        db,
        user_id=user.id if user else None,
        visitor_token=visitor_token,
    )


def _parse_csv(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


@router.get(
    "/categories",
    response_model=list[CategoryTreeResponse],
    summary="List active storefront parent categories with nested subcategories",
)
def list_categories(db: DbSession) -> list[CategoryTreeResponse]:
    return CatalogRepository.list_categories_tree(db)


@router.get(
    "/categories/{slug}",
    response_model=CategoryDetailResponse,
    summary="Get single active category or subcategory with children and filter facets",
)
def get_category_detail(
    slug: str,
    db: DbSession,
    settings: AppSettings,
) -> CategoryDetailResponse:
    return StorefrontService(settings).get_category_detail(db, slug)


@router.get(
    "/collections",
    response_model=list[CollectionSummary],
    summary="List active featured collections",
)
def list_collections(
    db: DbSession, limit: int = Query(default=12, ge=1, le=50)
) -> list[CollectionSummary]:
    return CatalogRepository.list_featured_collections(db, limit=limit)


@router.get(
    "/products",
    response_model=ProductListResponse,
    summary="Browse, filter, search, and paginate active catalog products",
)
def list_products(
    db: DbSession,
    settings: AppSettings,
    category: str | None = Query(default=None, max_length=140),
    subcategory: str | None = Query(default=None, max_length=140),
    collection: str | None = Query(default=None, max_length=140),
    q: str | None = Query(default=None, max_length=120),
    size: str | None = Query(default=None, max_length=120),
    color: str | None = Query(default=None, max_length=200),
    product_type: str | None = Query(default=None, max_length=200),
    fit: str | None = Query(default=None, max_length=200),
    pattern: str | None = Query(default=None, max_length=200),
    availability: str = Query(default="in_stock", max_length=20),
    min_price: int | None = Query(default=None, ge=0, le=1_000_000),
    max_price: int | None = Query(default=None, ge=0, le=1_000_000),
    sort_by: str | None = Query(default=None, max_length=30),
    sort: str = Query(default="newest", max_length=30),
    page: int = Query(default=1, ge=1, le=500),
    limit: int | None = Query(default=None, ge=1, le=48),
    page_size: int = Query(default=12, ge=1, le=48),
) -> ProductListResponse:
    resolved_sort = sort_by or sort
    resolved_limit = limit or page_size
    return StorefrontService(settings).list_products(
        db,
        category_slug=category,
        subcategory_slug=subcategory,
        collection_slug=collection,
        search_query=q,
        sizes=_parse_csv(size),
        colors=_parse_csv(color),
        product_types=_parse_csv(product_type),
        fits=_parse_csv(fit),
        patterns=_parse_csv(pattern),
        availability=availability,
        min_price_major=min_price,
        max_price_major=max_price,
        sort=resolved_sort,
        page=page,
        page_size=resolved_limit,
    )


@router.get(
    "/search/suggestions",
    response_model=SearchSuggestionsResponse,
    summary="Live autocomplete suggestions for products, SKUs, and categories",
)
def get_search_suggestions(
    db: DbSession,
    q: str = Query(default="", max_length=120),
    limit: int = Query(default=6, ge=1, le=12),
) -> SearchSuggestionsResponse:
    return CatalogRepository.search_suggestions(db, query=q, limit=limit)


@router.get(
    "/search/recent",
    response_model=list[RecentSearchItem],
    summary="List recent search queries for current customer or guest visitor",
)
def list_recent_searches(
    request: Request,
    db: DbSession,
    user: OptionalUser,
    limit: int = Query(default=8, ge=1, le=20),
) -> list[RecentSearchItem]:
    return CatalogRepository.list_recent_searches(
        db,
        user_id=user.id if user else None,
        visitor_token=request.cookies.get(VISITOR_COOKIE_NAME),
        limit=limit,
    )


@router.post(
    "/search/recent",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Persist a search query to customer or guest history",
)
def record_recent_search(
    payload: RecordSearchRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
) -> None:
    visitor_token = request.cookies.get(VISITOR_COOKIE_NAME)
    if user is None and not visitor_token:
        visitor_token = secrets.token_urlsafe(32)
        response.set_cookie(
            key=VISITOR_COOKIE_NAME,
            value=visitor_token,
            max_age=90 * 86400,
            httponly=True,
            secure=settings.cookie_secure,
            samesite=settings.cookie_samesite,
            path="/",
        )
    CatalogRepository.record_recent_search(
        db,
        query=payload.query,
        user_id=user.id if user else None,
        visitor_token=visitor_token,
    )
    db.commit()


@router.delete(
    "/search/recent",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Clear one or all recent searches for the current user or guest",
)
def clear_recent_searches(
    request: Request,
    db: DbSession,
    user: OptionalUser,
    q: str | None = Query(default=None, max_length=120),
) -> None:
    CatalogRepository.clear_recent_searches(
        db,
        user_id=user.id if user else None,
        visitor_token=request.cookies.get(VISITOR_COOKIE_NAME),
        query=q,
    )
    db.commit()


@router.get(
    "/products/{slug}",
    response_model=ProductDetailResponse,
    summary="Get full active product details, gallery, variants, reviews, and related items",
)
def get_product_detail(
    slug: str,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
) -> ProductDetailResponse:
    return StorefrontService(settings).get_product_detail(
        db, slug, viewer_user_id=user.id if user else None
    )


@router.get(
    "/products/{slug}/reviews",
    response_model=ProductReviewsResponse,
    summary="Get approved customer reviews (plus viewer's own pending review)",
)
def get_product_reviews(
    slug: str,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
) -> ProductReviewsResponse:
    product = StorefrontService(settings).get_product_detail(
        db, slug, viewer_user_id=user.id if user else None
    )
    return ProductReviewsResponse(summary=product.review_summary, items=product.reviews)


@router.post(
    "/products/{slug}/reviews",
    response_model=ProductReviewsResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a customer product review (pending moderation)",
)
def submit_product_review(
    slug: str,
    payload: ProductReviewCreateRequest,
    user: CurrentUser,
    db: DbSession,
) -> ProductReviewsResponse:
    return AdminCatalogService.submit_customer_review(
        db, slug=slug, user_id=user.id, payload=payload
    )


@router.get(
    "/recently-viewed",
    response_model=list[ProductCardResponse],
    summary="List recently viewed products for current customer or guest",
)
def list_recently_viewed(
    request: Request,
    db: DbSession,
    user: OptionalUser,
    limit: int = Query(default=4, ge=1, le=12),
    exclude_slug: str | None = Query(default=None, max_length=200),
) -> list[ProductCardResponse]:
    items = CatalogRepository.list_recently_viewed(
        db,
        user_id=user.id if user else None,
        visitor_token=request.cookies.get(VISITOR_COOKIE_NAME),
        limit=limit + (1 if exclude_slug else 0),
    )
    if exclude_slug:
        items = [p for p in items if p.slug != exclude_slug]
    return items[:limit]


@router.post(
    "/recently-viewed",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Record a product view for the current customer or guest visitor",
)
def record_recently_viewed(
    payload: RecordRecentlyViewedRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
) -> None:
    visitor_token = request.cookies.get(VISITOR_COOKIE_NAME)
    if user is None and not visitor_token:
        visitor_token = secrets.token_urlsafe(32)
        response.set_cookie(
            key=VISITOR_COOKIE_NAME,
            value=visitor_token,
            max_age=90 * 86400,
            httponly=True,
            secure=settings.cookie_secure,
            samesite=settings.cookie_samesite,
            path="/",
        )
    StorefrontService(settings).record_recently_viewed(
        db,
        product_id=payload.product_id,
        user_id=user.id if user else None,
        visitor_token=visitor_token,
    )


@router.post(
    "/newsletter/subscribe",
    response_model=NewsletterSubscribeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Subscribe an email address to MIDKNIGHT CIPHER releases",
)
def subscribe_newsletter(
    payload: NewsletterSubscribeRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
) -> NewsletterSubscribeResponse:
    allowed, retry_after = auth_rate_limiter.check_and_record(
        f"newsletter:{_client_ip(request)}", 10, 300
    )
    if not allowed:
        raise AppError(
            code="rate_limited",
            message=f"Too many requests. Please try again in {retry_after} seconds.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )
    return StorefrontService(settings).subscribe_newsletter(db, payload)


@router.post(
    "/contact",
    response_model=ContactMessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a customer support inquiry",
)
def submit_contact(
    payload: ContactMessageRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
) -> ContactMessageResponse:
    allowed, retry_after = auth_rate_limiter.check_and_record(
        f"contact:{_client_ip(request)}", 5, 300
    )
    if not allowed:
        raise AppError(
            code="rate_limited",
            message=f"Too many inquiries submitted. Please try again in {retry_after} seconds.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )
    return StorefrontService(settings).submit_contact_message(db, payload)


@router.get(
    "/content/pages/{setting_key}",
    summary="Fetch public admin-editable content or policy document from site_settings",
)
def get_public_content_page(setting_key: str, db: DbSession) -> dict[str, object]:
    from sqlalchemy import select

    from app.models.content_ops import SiteSetting

    allowed_prefixes = ("page.", "policy.")
    if not setting_key.startswith(allowed_prefixes):
        raise AppError(
            code="page_not_found",
            message="Content page not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    row = db.scalar(
        select(SiteSetting).where(
            SiteSetting.setting_key == setting_key,
            SiteSetting.is_public.is_(True),
        )
    )
    if row is None:
        raise AppError(
            code="page_not_found",
            message="Content page not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return {
        "setting_key": row.setting_key,
        "updated_at": row.updated_at.isoformat(),
        "data": dict(row.value_json or {}),
    }


@router.get(
    "/seo/sitemap",
    summary="List active product, category, and collection slugs for dynamic XML sitemap",
)
def get_seo_sitemap(db: DbSession) -> dict[str, object]:
    from sqlalchemy import select

    from app.models.catalog import Category, Collection, Product

    products = db.execute(
        select(Product.slug, Product.updated_at).where(
            Product.status == "active", Product.deleted_at.is_(None)
        )
    ).all()
    categories = db.execute(
        select(Category.slug, Category.updated_at).where(Category.is_active.is_(True))
    ).all()
    collections = db.execute(
        select(Collection.slug, Collection.updated_at).where(Collection.is_active.is_(True))
    ).all()
    return {
        "products": [{"slug": s, "updated_at": dt.isoformat()} for s, dt in products],
        "categories": [{"slug": s, "updated_at": dt.isoformat()} for s, dt in categories],
        "collections": [{"slug": s, "updated_at": dt.isoformat()} for s, dt in collections],
    }


@router.get(
    "/support/faq",
    summary="Public FAQ items dynamically referencing live store policies",
)
def get_support_faq(db: DbSession) -> dict[str, object]:
    from app.services.account_service import AccountService

    policy = AccountService.get_return_policy(db)
    window = policy.return_window_days
    return {
        "policy": policy.model_dump(),
        "items": [
            {
                "category": "Returns & Exchanges",
                "question": "What is your return and exchange window?",
                "answer": (
                    f"Delivered items can be returned"
                    f"{' or exchanged' if policy.exchange_enabled else ''} within {window} days "
                    "of delivery, unworn with original tags attached."
                ),
            },
            {
                "category": "Returns & Exchanges",
                "question": "When is my refund issued?",
                "answer": (
                    "Refunds are never issued automatically on request submission. Once your "
                    "return is approved, received at our studio, and passes quality inspection, "
                    "your refund is processed via Stripe back to your original payment method."
                ),
            },
            {
                "category": "Shipping & Tracking",
                "question": "How do I track my MIDKNIGHT CIPHER order?",
                "answer": (
                    "Open Account → Track Order or your order details page to view your courier "
                    "name, AWB number, live tracking link, and scan timeline."
                ),
            },
            {
                "category": "Orders & Payments",
                "question": "What payment methods do you accept?",
                "answer": (
                    "We accept online payments via Stripe (in supported currencies including INR) "
                    "and Cash on Delivery on eligible orders."
                ),
            },
            {
                "category": "Sizing & Care",
                "question": "How should I choose my size?",
                "answer": (
                    "Every product page includes a detailed size guide, garment fit label, and "
                    "fabric weight/care instructions."
                ),
            },
        ],
    }
