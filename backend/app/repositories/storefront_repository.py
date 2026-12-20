"""Data access layer for homepage sections, banners, site settings, newsletter, and contact."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, aliased

from app.models.content_ops import (
    Banner,
    ContactMessage,
    HomepageSection,
    NewsletterSubscriber,
    SiteSetting,
)
from app.models.media import MediaAsset
from app.models.shopping import RecentlyViewedProduct
from app.schemas.storefront import BannerSummary


class StorefrontRepository:
    @staticmethod
    def list_homepage_sections(db: Session, *, active_only: bool = True) -> list[HomepageSection]:
        stmt = select(HomepageSection)
        if active_only:
            stmt = stmt.where(HomepageSection.is_active.is_(True))
        stmt = stmt.order_by(HomepageSection.sort_order.asc(), HomepageSection.created_at.asc())
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_homepage_section_by_id(db: Session, section_id: UUID) -> HomepageSection | None:
        return db.scalar(select(HomepageSection).where(HomepageSection.id == section_id))

    @staticmethod
    def get_banner_summary(
        db: Session, *, banner_id: UUID | None = None, placement: str | None = None
    ) -> BannerSummary | None:
        desktop = aliased(MediaAsset)
        mobile = aliased(MediaAsset)
        now = datetime.now(UTC)

        stmt = (
            select(Banner, desktop.secure_url, mobile.secure_url)
            .outerjoin(desktop, desktop.id == Banner.desktop_media_id)
            .outerjoin(mobile, mobile.id == Banner.mobile_media_id)
            .where(
                Banner.is_active.is_(True),
                or_(Banner.starts_at.is_(None), Banner.starts_at <= now),
                or_(Banner.ends_at.is_(None), Banner.ends_at >= now),
            )
        )
        if banner_id is not None:
            stmt = stmt.where(Banner.id == banner_id)
        elif placement is not None:
            stmt = stmt.where(Banner.placement == placement)
        stmt = stmt.order_by(Banner.sort_order.asc(), Banner.created_at.desc()).limit(1)

        row = db.execute(stmt).first()
        if row is None:
            return None
        banner, desktop_url, mobile_url = row
        return BannerSummary(
            id=banner.id,
            title=banner.title,
            subtitle=banner.subtitle,
            cta_label=banner.cta_label,
            cta_url=banner.cta_url,
            placement=banner.placement,
            desktop_image_url=desktop_url,
            mobile_image_url=mobile_url,
        )

    @staticmethod
    def get_banner_by_id(db: Session, banner_id: UUID) -> Banner | None:
        return db.scalar(select(Banner).where(Banner.id == banner_id))

    @staticmethod
    def get_public_settings_map(db: Session) -> dict[str, dict]:
        rows = db.scalars(select(SiteSetting).where(SiteSetting.is_public.is_(True))).all()
        return {r.setting_key: r.value_json for r in rows}

    @staticmethod
    def get_setting_by_key(db: Session, key: str) -> SiteSetting | None:
        return db.scalar(select(SiteSetting).where(SiteSetting.setting_key == key))

    @staticmethod
    def upsert_newsletter_subscriber(
        db: Session, *, email: str, source: str = "homepage"
    ) -> tuple[NewsletterSubscriber, bool]:
        """Return (subscriber, already_subscribed)."""
        normalized = email.strip().lower()
        existing = db.scalar(
            select(NewsletterSubscriber).where(NewsletterSubscriber.email == normalized)
        )
        now = datetime.now(UTC)
        if existing is not None:
            if existing.is_active:
                return existing, True
            existing.is_active = True
            existing.unsubscribed_at = None
            existing.subscribed_at = now
            existing.source = source
            db.flush()
            return existing, False

        subscriber = NewsletterSubscriber(
            email=normalized,
            source=source,
            is_active=True,
            subscribed_at=now,
        )
        db.add(subscriber)
        db.flush()
        return subscriber, False

    @staticmethod
    def record_recently_viewed(
        db: Session,
        *,
        product_id: UUID,
        user_id: UUID | None,
        visitor_token: str | None,
    ) -> None:
        if user_id is None and not visitor_token:
            return
        now = datetime.now(UTC)
        owner_filter = (
            RecentlyViewedProduct.user_id == user_id
            if user_id is not None
            else RecentlyViewedProduct.visitor_token == visitor_token
        )
        existing = db.scalar(
            select(RecentlyViewedProduct).where(
                owner_filter, RecentlyViewedProduct.product_id == product_id
            )
        )
        if existing is not None:
            existing.viewed_at = now
            db.flush()
            return

        record = RecentlyViewedProduct(
            user_id=user_id,
            visitor_token=None if user_id is not None else visitor_token,
            product_id=product_id,
            viewed_at=now,
        )
        db.add(record)
        db.flush()

    @staticmethod
    def create_contact_message(
        db: Session,
        *,
        name: str,
        email: str,
        phone: str | None,
        subject: str,
        message: str,
    ) -> ContactMessage:
        record = ContactMessage(
            name=name,
            email=email,
            phone=phone,
            subject=subject,
            message=message,
            status="new",
        )
        db.add(record)
        db.flush()
        return record
