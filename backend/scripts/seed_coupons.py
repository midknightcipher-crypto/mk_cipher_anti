"""Idempotent seed script for MIDKNIGHT CIPHER promotional coupons."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.coupons import Coupon


def main() -> None:
    now = datetime.now(UTC)
    specs = [
        {
            "code": "CIPHER10",
            "title": "10% Off Your Order",
            "description": "Save 10% (up to ₹1,000) on orders above ₹1,500.",
            "discount_type": "percentage",
            "discount_value": 1000,  # 1000 bps = 10%
            "min_order_amount_minor": 150000,
            "max_discount_amount_minor": 100000,
            "usage_limit_total": None,
            "usage_limit_per_user": None,
            "starts_at": now - timedelta(days=1),
            "ends_at": now + timedelta(days=365),
            "is_active": True,
        },
        {
            "code": "WELCOME500",
            "title": "₹500 Off First Order",
            "description": "Flat ₹500 off orders above ₹2,500.",
            "discount_type": "fixed_amount",
            "discount_value": 50000,
            "min_order_amount_minor": 250000,
            "max_discount_amount_minor": None,
            "usage_limit_total": None,
            "usage_limit_per_user": 1,
            "starts_at": now - timedelta(days=1),
            "ends_at": now + timedelta(days=365),
            "is_active": True,
        },
        {
            "code": "FREESHIP",
            "title": "Complimentary Shipping",
            "description": "Free express shipping regardless of order subtotal.",
            "discount_type": "free_shipping",
            "discount_value": 0,
            "min_order_amount_minor": 0,
            "max_discount_amount_minor": None,
            "usage_limit_total": None,
            "usage_limit_per_user": None,
            "starts_at": now - timedelta(days=1),
            "ends_at": now + timedelta(days=365),
            "is_active": True,
        },
        {
            "code": "EXPIRED20",
            "title": "Expired Archive Code",
            "description": "Intentionally expired coupon for validation verification.",
            "discount_type": "percentage",
            "discount_value": 2000,
            "min_order_amount_minor": 0,
            "max_discount_amount_minor": None,
            "usage_limit_total": None,
            "usage_limit_per_user": None,
            "starts_at": now - timedelta(days=30),
            "ends_at": now - timedelta(days=1),
            "is_active": True,
        },
    ]

    with SessionLocal() as db:
        for spec in specs:
            existing = db.scalar(select(Coupon).where(Coupon.code == spec["code"]))
            if existing is None:
                db.add(Coupon(**spec))
        db.commit()
        count = len(db.scalars(select(Coupon)).all())
    print(f"Coupons seeded idempotently: total={count}")


if __name__ == "__main__":
    main()
