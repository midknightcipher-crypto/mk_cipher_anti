from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Cart(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "carts"
    __table_args__ = (
        CheckConstraint(
            "user_id IS NOT NULL OR guest_token IS NOT NULL",
            name="carts_owner_present",
        ),
        CheckConstraint(
            "status IN ('active', 'converted', 'abandoned')",
            name="carts_status_valid",
        ),
        Index("ix_carts_user_status", "user_id", "status"),
        Index("ix_carts_expires_at", "expires_at"),
    )

    user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
    )
    guest_token: Mapped[str | None] = mapped_column(String(128), nullable=True, unique=True)
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="INR", server_default="INR"
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", server_default="active"
    )
    applied_coupon_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("coupons.id", ondelete="SET NULL"),
        nullable=True,
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    items: Mapped[list["CartItem"]] = relationship(
        back_populates="cart", cascade="all, delete-orphan"
    )


class CartItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "cart_items"
    __table_args__ = (
        UniqueConstraint("cart_id", "variant_id", name="cart_items_cart_variant"),
        CheckConstraint("quantity > 0", name="cart_items_quantity_positive"),
        CheckConstraint(
            "unit_price_snapshot_minor >= 0",
            name="cart_items_unit_price_non_negative",
        ),
        Index("ix_cart_items_variant_id", "variant_id"),
    )

    cart_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("carts.id", ondelete="CASCADE"),
        nullable=False,
    )
    variant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("product_variants.id", ondelete="CASCADE"),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_snapshot_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)

    cart: Mapped["Cart"] = relationship(back_populates="items")


class Wishlist(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "wishlists"

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    name: Mapped[str] = mapped_column(
        String(100), nullable=False, default="Saved Items", server_default="Saved Items"
    )

    items: Mapped[list["WishlistItem"]] = relationship(
        back_populates="wishlist", cascade="all, delete-orphan"
    )


class WishlistItem(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "wishlist_items"
    __table_args__ = (
        UniqueConstraint(
            "wishlist_id", "product_id", "variant_id", name="wishlist_items_unique_variant"
        ),
        # PostgreSQL treats NULL != NULL in standard UNIQUE constraints.
        Index(
            "uq_wishlist_items_null_variant",
            "wishlist_id",
            "product_id",
            unique=True,
            postgresql_where=text("variant_id IS NULL"),
        ),
        Index("ix_wishlist_items_product_id", "product_id"),
    )

    wishlist_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("wishlists.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
    )
    variant_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("product_variants.id", ondelete="CASCADE"),
        nullable=True,
    )

    wishlist: Mapped["Wishlist"] = relationship(back_populates="items")


class RecentlyViewedProduct(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "recently_viewed_products"
    __table_args__ = (
        CheckConstraint(
            "user_id IS NOT NULL OR visitor_token IS NOT NULL",
            name="owner_present",
        ),
        Index(
            "uq_recently_viewed_user_product",
            "user_id",
            "product_id",
            unique=True,
            postgresql_where=text("user_id IS NOT NULL"),
        ),
        Index(
            "uq_recently_viewed_visitor_product",
            "visitor_token",
            "product_id",
            unique=True,
            postgresql_where=text("visitor_token IS NOT NULL"),
        ),
        Index("ix_recently_viewed_user_viewed_at", "user_id", "viewed_at"),
        Index("ix_recently_viewed_visitor_viewed_at", "visitor_token", "viewed_at"),
    )

    user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
    )
    visitor_token: Mapped[str | None] = mapped_column(String(128), nullable=True)
    product_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
    )
    viewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RecentSearch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "recent_searches"
    __table_args__ = (
        CheckConstraint(
            "user_id IS NOT NULL OR visitor_token IS NOT NULL",
            name="owner_present",
        ),
        Index(
            "uq_recent_searches_user_query",
            "user_id",
            "normalized_query",
            unique=True,
            postgresql_where=text("user_id IS NOT NULL"),
        ),
        Index(
            "uq_recent_searches_visitor_query",
            "visitor_token",
            "normalized_query",
            unique=True,
            postgresql_where=text("visitor_token IS NOT NULL"),
        ),
        Index("ix_recent_searches_user_searched_at", "user_id", "searched_at"),
        Index("ix_recent_searches_visitor_searched_at", "visitor_token", "searched_at"),
    )

    user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
    )
    visitor_token: Mapped[str | None] = mapped_column(String(128), nullable=True)
    query: Mapped[str] = mapped_column(String(120), nullable=False)
    normalized_query: Mapped[str] = mapped_column(String(120), nullable=False)
    searched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
