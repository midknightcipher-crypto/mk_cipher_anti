"""Business logic for MIDKNIGHT CIPHER homepage, storefront chrome, catalog, and content."""

import logging
from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.models.catalog import Product
from app.repositories.catalog_repository import CatalogRepository
from app.repositories.storefront_repository import StorefrontRepository
from app.schemas.admin_homepage import (
    AdminBannerUpdateRequest,
    AdminHomepageSectionResponse,
    AdminHomepageSectionUpdateRequest,
    AdminSiteSettingUpdateRequest,
)
from app.schemas.storefront import (
    AnnouncementConfig,
    ContactMessageRequest,
    ContactMessageResponse,
    FooterColumn,
    FooterConfig,
    FooterLinkItem,
    HomepageResponse,
    HomepageSectionPayload,
    NewsletterSubscribeRequest,
    NewsletterSubscribeResponse,
    ProductDetailResponse,
    ProductListResponse,
    SocialLink,
    StorefrontChromeResponse,
)

logger = logging.getLogger(__name__)

DEFAULT_FOOTER_COLUMNS = [
    FooterColumn(
        heading="Shop",
        links=[
            FooterLinkItem(label="New Arrivals", href="/collections/new-arrivals"),
            FooterLinkItem(label="T-Shirts", href="/categories/t-shirts"),
            FooterLinkItem(label="Shirts", href="/categories/shirts"),
            FooterLinkItem(label="Jeans", href="/categories/jeans"),
            FooterLinkItem(label="Featured Edit", href="/collections/featured"),
        ],
    ),
    FooterColumn(
        heading="Company",
        links=[
            FooterLinkItem(label="About Us", href="/about"),
            FooterLinkItem(label="Contact", href="/contact"),
            FooterLinkItem(label="Search Catalog", href="/search"),
        ],
    ),
    FooterColumn(
        heading="Customer Support",
        links=[
            FooterLinkItem(label="Shipping Policy", href="/policies/shipping"),
            FooterLinkItem(label="Returns & Exchanges", href="/policies/returns"),
            FooterLinkItem(label="Privacy Policy", href="/policies/privacy"),
            FooterLinkItem(label="Terms of Service", href="/policies/terms"),
        ],
    ),
]


class StorefrontService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def get_chrome(self, db: Session) -> StorefrontChromeResponse:
        settings_map = StorefrontRepository.get_public_settings_map(db)
        brand = settings_map.get("brand.identity", {})
        support = settings_map.get("support.contact", {})
        shipping = settings_map.get("shipping.defaults", {})
        announcement_raw = settings_map.get("storefront.announcement", {})
        footer_raw = settings_map.get("storefront.footer", {})

        # Compute announcement message from admin setting or shipping threshold default
        threshold_minor = int(shipping.get("free_shipping_threshold_minor", 299900))
        default_message = (
            "Complimentary express shipping across India on orders above "
            f"₹{threshold_minor // 100:,}."
        )
        announcement = AnnouncementConfig(
            enabled=bool(announcement_raw.get("enabled", True)),
            message=str(announcement_raw.get("message") or default_message),
            cta_label=announcement_raw.get("cta_label") or "Shop New Arrivals",
            cta_url=announcement_raw.get("cta_url") or "/collections/new-arrivals",
        )

        # Check if announcement homepage_section exists and is disabled by admin
        all_sections = StorefrontRepository.list_homepage_sections(db, active_only=False)
        for sec in all_sections:
            if sec.section_type == "announcement_bar":
                if not sec.is_active:
                    announcement.enabled = False
                else:
                    if sec.title:
                        announcement.message = sec.title
                    if sec.config_json.get("cta_label"):
                        announcement.cta_label = str(sec.config_json["cta_label"])
                    if sec.config_json.get("cta_url"):
                        announcement.cta_url = str(sec.config_json["cta_url"])
                break

        nav_categories = CatalogRepository.list_categories_by_slugs(
            db, slugs=["t-shirts", "shirts", "jeans"], parent_only=True
        )

        socials_raw = footer_raw.get("socials") or [
            {"platform": "Instagram", "url": "https://instagram.com/midknightcipher"},
            {"platform": "X", "url": "https://x.com/midknightcipher"},
            {"platform": "Pinterest", "url": "https://pinterest.com/midknightcipher"},
        ]
        socials = [
            SocialLink(platform=str(s["platform"]), url=str(s["url"]))
            for s in socials_raw
            if isinstance(s, dict) and s.get("platform") and s.get("url")
        ]

        footer = FooterConfig(
            brand_name=str(brand.get("name") or "MIDKNIGHT CIPHER"),
            tagline=str(brand.get("tagline") or "Modern menswear engineered in monochrome."),
            description=str(
                footer_raw.get("description")
                or (
                    "Contemporary menswear crafted in disciplined silhouettes, "
                    "heavyweight natural fabrics, and timeless monochrome tones."
                )
            ),
            columns=DEFAULT_FOOTER_COLUMNS,
            socials=socials,
            support_email=str(support.get("email") or "support@midknightcipher.com"),
            support_hours=str(support.get("hours") or "Mon–Sat, 10:00–18:00 IST"),
            default_currency=self._settings.default_currency,
        )

        return StorefrontChromeResponse(
            announcement=announcement,
            nav_categories=nav_categories,
            footer=footer,
        )

    def get_homepage(
        self,
        db: Session,
        *,
        user_id: UUID | None,
        visitor_token: str | None,
    ) -> HomepageResponse:
        chrome = self.get_chrome(db)
        sections = StorefrontRepository.list_homepage_sections(db, active_only=True)

        payloads: list[HomepageSectionPayload] = []
        for sec in sections:
            cfg = dict(sec.config_json or {})
            limit = int(cfg.get("limit", 4))
            limit = max(1, min(limit, 16))
            cta_label = cfg.get("cta_label")
            cta_url = cfg.get("cta_url")

            item = HomepageSectionPayload(
                id=sec.id,
                section_key=sec.section_key,
                section_type=sec.section_type,
                title=sec.title,
                subtitle=sec.subtitle,
                sort_order=sec.sort_order,
                is_active=sec.is_active,
                config=cfg,
                cta_label=str(cta_label) if cta_label else None,
                cta_url=str(cta_url) if cta_url else None,
            )

            if sec.section_type == "announcement_bar":
                # Handled in chrome so it renders strictly above the sticky header.
                continue

            if sec.section_type == "hero_banner":
                banner = StorefrontRepository.get_banner_summary(
                    db, banner_id=sec.banner_id, placement="hero"
                )
                item.banner = banner
                if banner is not None:
                    item.cta_label = item.cta_label or banner.cta_label
                    item.cta_url = item.cta_url or banner.cta_url

            elif sec.section_type == "new_arrivals":
                item.products = CatalogRepository.list_new_arrivals(db, limit=limit)
                item.cta_label = item.cta_label or "View All"
                item.cta_url = item.cta_url or "/collections/new-arrivals"

            elif sec.section_type == "trending_products":
                item.products = CatalogRepository.list_trending_products(db, limit=limit)
                item.cta_label = item.cta_label or "Explore Trending"
                item.cta_url = item.cta_url or "/collections/trending"

            elif sec.section_type == "category_grid":
                slugs = cfg.get("slugs")
                slug_list = (
                    [str(s) for s in slugs]
                    if isinstance(slugs, list) and slugs
                    else ["t-shirts", "shirts", "jeans"]
                )
                item.categories = CatalogRepository.list_categories_by_slugs(db, slugs=slug_list)

            elif sec.section_type in ("featured_collections", "featured_collection"):
                item.collections = CatalogRepository.list_featured_collections(db, limit=limit)
                item.cta_label = item.cta_label or "View All Collections"
                item.cta_url = item.cta_url or "/collections/all"

            elif sec.section_type == "best_sellers":
                item.products = CatalogRepository.list_best_sellers(db, limit=limit)
                item.cta_label = item.cta_label or "View Best Sellers"
                item.cta_url = item.cta_url or "/collections/best-sellers"

            elif sec.section_type == "recently_viewed":
                item.products = CatalogRepository.list_recently_viewed(
                    db, user_id=user_id, visitor_token=visitor_token, limit=limit
                )

            elif sec.section_type == "featured_products":
                item.products = CatalogRepository.list_featured_products(db, limit=limit)
                item.cta_label = item.cta_label or "View Featured"
                item.cta_url = item.cta_url or "/collections/featured"

            elif sec.section_type in ("brand_story", "editorial_split"):
                banner = StorefrontRepository.get_banner_summary(
                    db, banner_id=sec.banner_id, placement="mid_page"
                )
                item.banner = banner
                item.cta_label = item.cta_label or "Our Story"
                item.cta_url = item.cta_url or "/about"

            elif sec.section_type == "services_benefits":
                # Content driven purely by config_json
                pass

            elif sec.section_type == "newsletter":
                pass

            payloads.append(item)

        return HomepageResponse(
            chrome=chrome,
            sections=payloads,
            generated_at=datetime.now(UTC),
        )

    def get_category_detail(self, db: Session, slug: str):
        detail = CatalogRepository.get_category_detail_by_slug(db, slug)
        if detail is None:
            raise AppError(
                code="category_not_found",
                message="The requested category could not be found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return detail

    def list_products(
        self,
        db: Session,
        *,
        category_slug: str | None = None,
        subcategory_slug: str | None = None,
        collection_slug: str | None = None,
        search_query: str | None = None,
        sizes: list[str] | None = None,
        colors: list[str] | None = None,
        product_types: list[str] | None = None,
        fits: list[str] | None = None,
        patterns: list[str] | None = None,
        availability: str = "in_stock",
        min_price_major: int | None = None,
        max_price_major: int | None = None,
        sort: str = "newest",
        page: int = 1,
        page_size: int = 12,
    ) -> ProductListResponse:
        allowed_sorts = {
            "newest",
            "featured",
            "price_asc",
            "price_desc",
            "popularity",
            "best_selling",
            "rating",
        }
        safe_sort = sort if sort in allowed_sorts else "newest"
        (
            items,
            meta,
            category,
            active_subcategory,
            collection,
            subcats,
            facets,
            applied,
        ) = CatalogRepository.list_products_paginated(
            db,
            category_slug=category_slug,
            subcategory_slug=subcategory_slug,
            collection_slug=collection_slug,
            search_query=search_query,
            sizes=sizes,
            colors=colors,
            product_types=product_types,
            fits=fits,
            patterns=patterns,
            availability=availability,
            min_price_minor=min_price_major * 100 if min_price_major is not None else None,
            max_price_minor=max_price_major * 100 if max_price_major is not None else None,
            sort=safe_sort,
            page=page,
            page_size=page_size,
        )
        return ProductListResponse(
            items=items,
            meta=meta,
            category=category,
            active_subcategory=active_subcategory,
            collection=collection,
            query=search_query.strip() if search_query else None,
            subcategories=subcats,
            facets=facets,
            applied_filters=applied,
        )

    def get_product_detail(
        self, db: Session, slug: str, *, viewer_user_id: UUID | None = None
    ) -> ProductDetailResponse:
        product = CatalogRepository.get_product_detail_by_slug(
            db, slug, viewer_user_id=viewer_user_id
        )
        if product is None:
            raise AppError(
                code="product_not_found",
                message="The requested product could not be found or is no longer available.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return product

    def record_recently_viewed(
        self,
        db: Session,
        *,
        product_id: UUID,
        user_id: UUID | None,
        visitor_token: str | None,
    ) -> None:
        product = db.scalar(
            select(Product).where(
                Product.id == product_id,
                Product.status == "active",
                Product.deleted_at.is_(None),
            )
        )
        if product is None:
            raise AppError(
                code="product_not_found",
                message="Cannot record view for an inactive or missing product.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        StorefrontRepository.record_recently_viewed(
            db,
            product_id=product_id,
            user_id=user_id,
            visitor_token=visitor_token,
        )
        db.commit()

    def subscribe_newsletter(
        self, db: Session, payload: NewsletterSubscribeRequest
    ) -> NewsletterSubscribeResponse:
        subscriber, already = StorefrontRepository.upsert_newsletter_subscriber(
            db, email=payload.email, source=payload.source
        )
        db.commit()
        if already:
            return NewsletterSubscribeResponse(
                message="You are already subscribed to MIDKNIGHT CIPHER private releases.",
                already_subscribed=True,
                email=subscriber.email,
            )
        return NewsletterSubscribeResponse(
            message="Thank you for subscribing. Watch your inbox for early access to new drops.",
            already_subscribed=False,
            email=subscriber.email,
        )

    def submit_contact_message(
        self, db: Session, payload: ContactMessageRequest
    ) -> ContactMessageResponse:
        msg = StorefrontRepository.create_contact_message(
            db,
            name=payload.name,
            email=payload.email,
            phone=payload.phone,
            subject=payload.subject,
            message=payload.message,
        )
        db.commit()
        logger.info("Contact message saved contact_message_id=%s", msg.id)
        return ContactMessageResponse(
            id=msg.id,
            message=(
                "Thank you for reaching out. Our support team will reply within 1 business day."
            ),
        )

    # Admin homepage controls
    def admin_list_sections(self, db: Session) -> list[AdminHomepageSectionResponse]:
        sections = StorefrontRepository.list_homepage_sections(db, active_only=False)
        return [AdminHomepageSectionResponse.model_validate(s) for s in sections]

    def admin_update_section(
        self,
        db: Session,
        section_id: UUID,
        payload: AdminHomepageSectionUpdateRequest,
    ) -> AdminHomepageSectionResponse:
        sec = StorefrontRepository.get_homepage_section_by_id(db, section_id)
        if sec is None:
            raise AppError(
                code="section_not_found",
                message="Homepage section not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        for field in (
            "title",
            "subtitle",
            "collection_id",
            "banner_id",
            "config_json",
            "sort_order",
            "is_active",
        ):
            value = getattr(payload, field)
            if value is not None:
                setattr(sec, field, value)
        db.commit()
        db.refresh(sec)
        return AdminHomepageSectionResponse.model_validate(sec)

    def admin_update_setting(
        self,
        db: Session,
        setting_key: str,
        payload: AdminSiteSettingUpdateRequest,
        *,
        actor_id: UUID,
    ) -> dict:
        setting = StorefrontRepository.get_setting_by_key(db, setting_key)
        if setting is None:
            raise AppError(
                code="setting_not_found",
                message=f"Site setting '{setting_key}' not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        setting.value_json = payload.value_json
        if payload.is_public is not None:
            setting.is_public = payload.is_public
        setting.updated_by = actor_id
        db.commit()
        db.refresh(setting)
        return {
            "setting_key": setting.setting_key,
            "value_json": setting.value_json,
            "is_public": setting.is_public,
        }

    def admin_update_banner(
        self,
        db: Session,
        banner_id: UUID,
        payload: AdminBannerUpdateRequest,
    ) -> dict:
        banner = StorefrontRepository.get_banner_by_id(db, banner_id)
        if banner is None:
            raise AppError(
                code="banner_not_found",
                message="Banner not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        for field in ("title", "subtitle", "cta_label", "cta_url", "is_active", "sort_order"):
            value = getattr(payload, field)
            if value is not None:
                setattr(banner, field, value)
        db.commit()
        db.refresh(banner)
        return {
            "id": str(banner.id),
            "title": banner.title,
            "subtitle": banner.subtitle,
            "cta_label": banner.cta_label,
            "cta_url": banner.cta_url,
            "is_active": banner.is_active,
            "sort_order": banner.sort_order,
        }
