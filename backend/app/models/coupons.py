from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Coupon(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "coupons"
    __table_args__ = (
        CheckConstraint("code = upper(code)", name="coupons_code_uppercase"),
        CheckConstraint(
            "discount_type IN ('percentage', 'fixed_amount', 'free_shipping')",
            name="coupons_discount_type_valid",
        ),
        CheckConstraint("discount_value >= 0", name="coupons_discount_value_non_negative"),
        CheckConstraint(
            "discount_type != 'percentage' OR discount_value <= 10000",
            name="coupons_percentage_bps_max",
        ),
        CheckConstraint(
            "min_order_amount_minor >= 0",
            name="coupons_min_order_non_negative",
        ),
        CheckConstraint(
            "max_discount_amount_minor IS NULL OR max_discount_amount_minor >= 0",
            name="coupons_max_discount_non_negative",
        ),
        CheckConstraint(
            "usage_limit_total IS NULL OR usage_limit_total > 0",
            name="coupons_usage_limit_total_positive",
        ),
        CheckConstraint(
            "usage_limit_per_user IS NULL OR usage_limit_per_user > 0",
            name="coupons_usage_limit_user_positive",
        ),
        CheckConstraint("used_count >= 0", name="coupons_used_count_non_negative"),
        CheckConstraint(
            "ends_at IS NULL OR starts_at IS NULL OR ends_at > starts_at",
            name="coupons_valid_date_window",
        ),
        Index("ix_coupons_code_upper", text("upper(code)"), unique=True),
        Index("ix_coupons_active_dates", "is_active", "starts_at", "ends_at"),
    )

    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    discount_type: Mapped[str] = mapped_column(String(20), nullable=False)
    discount_value: Mapped[int] = mapped_column(BigInteger, nullable=False)
    min_order_amount_minor: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    max_discount_amount_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    usage_limit_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    usage_limit_per_user: Mapped[int | None] = mapped_column(Integer, nullable=True)
    used_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )


class CouponUsage(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "coupon_usages"
    __table_args__ = (
        UniqueConstraint("coupon_id", "order_id", name="coupon_usages_coupon_order"),
        CheckConstraint(
            "discount_applied_minor >= 0",
            name="coupon_usages_discount_non_negative",
        ),
        Index("ix_coupon_usages_user_id", "user_id"),
        Index("ix_coupon_usages_order_id", "order_id"),
    )

    coupon_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("coupons.id", ondelete="RESTRICT"),
        nullable=False,
    )
    user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    order_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
    )
    discount_applied_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
