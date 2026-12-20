"""Integration tests for Module 11 Customer Account & Engagement."""

from collections.abc import Generator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.main import create_app
from app.models.auth import User
from app.models.catalog import Product, ProductVariant
from app.models.content_ops import Notification
from app.models.orders import Order, OrderItem, ReturnRequest
from app.models.returns_reviews import Review
from app.models.shopping import Cart


@pytest.fixture
def live_client() -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as client:
        yield client


def test_account_engagement_isolation_reviews_returns_and_notifications(
    live_client: TestClient,
) -> None:
    tag = uuid4().hex[:8]
    user1_email = f"mc-m11-u1-{tag}@example.com"
    user2_email = f"mc-m11-u2-{tag}@example.com"
    order_ids: list[UUID] = []

    with SessionLocal() as db:
        tee = db.scalar(
            select(Product).where(Product.slug == "cipher-heavyweight-boxy-tee-obsidian")
        )
        assert tee is not None
        tee_var = db.scalar(select(ProductVariant).where(ProductVariant.product_id == tee.id))
        assert tee_var is not None
        tee_id = tee.id
        tee_slug = tee.slug
        tee_var_id = tee_var.id
        tee_sku = tee_var.sku
        tee_name = tee.name
        tee_price = tee.base_price_minor

    try:
        # 1. Unauthenticated requests MUST fail 401
        assert live_client.get("/api/v1/account/summary").status_code == 401
        assert live_client.get("/api/v1/account/reviews").status_code == 401
        assert live_client.get("/api/v1/account/returns").status_code == 401
        assert live_client.get("/api/v1/account/notifications").status_code == 401

        # 2. Register User 1
        r1 = live_client.post(
            "/api/v1/auth/register",
            json={
                "email": user1_email,
                "password": "CipherUser123",
                "first_name": "Riya",
                "last_name": "Kapoor",
            },
        )
        assert r1.status_code == 201
        with SessionLocal() as db:
            u1 = db.scalar(select(User).where(User.email == user1_email))
            assert u1 is not None
            u1_id = u1.id

            # Seed one delivered order and one confirmed order for User 1
            delivered = Order(
                order_number=f"MC-M11D-{tag.upper()}",
                user_id=u1_id,
                currency="INR",
                status="delivered",
                payment_status="paid",
                fulfillment_status="delivered",
                subtotal_minor=tee_price,
                total_minor=tee_price,
                shipping_address_snapshot={"recipient_name": "Riya", "city": "Mumbai"},
                billing_address_snapshot={"recipient_name": "Riya", "city": "Mumbai"},
                placed_at=datetime.now(UTC),
                paid_at=datetime.now(UTC),
            )
            confirmed = Order(
                order_number=f"MC-M11C-{tag.upper()}",
                user_id=u1_id,
                currency="INR",
                status="confirmed",
                payment_status="pending",
                fulfillment_status="unfulfilled",
                subtotal_minor=tee_price,
                total_minor=tee_price,
                shipping_address_snapshot={"recipient_name": "Riya", "city": "Mumbai"},
                billing_address_snapshot={"recipient_name": "Riya", "city": "Mumbai"},
                placed_at=datetime.now(UTC),
            )
            db.add_all([delivered, confirmed])
            db.flush()
            oi = OrderItem(
                order_id=delivered.id,
                product_id=tee_id,
                variant_id=tee_var_id,
                sku_snapshot=tee_sku,
                product_name_snapshot=tee_name,
                quantity=1,
                unit_price_minor=tee_price,
                discount_minor=0,
                tax_minor=0,
                line_total_minor=tee_price,
            )
            db.add(oi)
            db.commit()
            order_ids.extend([delivered.id, confirmed.id])
            delivered_num = delivered.order_number
            confirmed_num = confirmed.order_number
            oi_id = str(oi.id)

        # 3. Submit verified-purchase review as User 1
        rev_resp = live_client.post(
            f"/api/v1/products/{tee_slug}/reviews",
            json={"rating": 5, "title": "Sharp drape", "body": "Heavy cotton holds shape."},
        )
        assert rev_resp.status_code == 201
        submitted = next(i for i in rev_resp.json()["items"] if i.get("title") == "Sharp drape")
        rev_id = submitted["id"]
        assert submitted["is_verified_purchase"] is True

        my_revs = live_client.get("/api/v1/account/reviews")
        assert my_revs.status_code == 200
        assert any(r["id"] == rev_id for r in my_revs.json()["items"])

        # 4. Return request validation: non-delivered MUST fail 409
        bad_ret = live_client.post(
            "/api/v1/account/returns",
            json={"order_number": confirmed_num, "reason": "Wrong size"},
        )
        assert bad_ret.status_code == 409

        # 5. Delivered order return succeeds and creates Notification
        ok_ret = live_client.post(
            "/api/v1/account/returns",
            json={
                "order_number": delivered_num,
                "reason": "Need smaller size",
                "customer_notes": "Unworn with tags",
                "items": [{"order_item_id": oi_id, "quantity": 1}],
            },
        )
        assert ok_ret.status_code == 201
        assert ok_ret.json()["status"] == "requested"
        assert len(ok_ret.json()["items"]) == 1

        # Duplicate active return rejected with 409
        dup_ret = live_client.post(
            "/api/v1/account/returns",
            json={"order_number": delivered_num, "reason": "Duplicate"},
        )
        assert dup_ret.status_code == 409

        # 6. Notifications unread count, filter, toggle read/unread, mark all
        notif_resp = live_client.get("/api/v1/account/notifications")
        assert notif_resp.status_code == 200
        assert notif_resp.json()["unread_count"] == 1
        notif_id = notif_resp.json()["items"][0]["id"]

        # Summary reflects live counts
        summary = live_client.get("/api/v1/account/summary").json()
        assert summary["order_count"] == 2
        assert summary["active_orders_count"] == 1
        assert summary["review_count"] == 1
        assert summary["return_count"] == 1
        assert summary["unread_notifications_count"] == 1

        # 7. Register User 2 -> strict ownership isolation (403 on User 1's records)
        live_client.post("/api/v1/auth/logout")
        r2 = live_client.post(
            "/api/v1/auth/register",
            json={
                "email": user2_email,
                "password": "CipherUser123",
                "first_name": "Arjun",
                "last_name": "Nair",
            },
        )
        assert r2.status_code == 201
        assert live_client.delete(f"/api/v1/account/reviews/{rev_id}").status_code == 403
        assert (
            live_client.post(
                "/api/v1/account/returns",
                json={"order_number": delivered_num, "reason": "Not my order"},
            ).status_code
            == 403
        )
        assert (
            live_client.patch(
                f"/api/v1/account/notifications/{notif_id}/read", json={"is_read": True}
            ).status_code
            == 403
        )

        # 8. Log back in as User 1 -> toggle read/unread, mark all read, delete own review
        live_client.post(
            "/api/v1/auth/login", json={"email": user1_email, "password": "CipherUser123"}
        )
        mark_read = live_client.patch(
            f"/api/v1/account/notifications/{notif_id}/read", json={"is_read": True}
        )
        assert mark_read.status_code == 200
        assert mark_read.json()["is_read"] is True

        mark_unread = live_client.patch(
            f"/api/v1/account/notifications/{notif_id}/read", json={"is_read": False}
        )
        assert mark_unread.status_code == 200
        assert mark_unread.json()["is_read"] is False

        assert (
            live_client.post("/api/v1/account/notifications/read-all").json()["unread_count"] == 0
        )
        assert (
            live_client.get("/api/v1/account/notifications?unread_only=true").json()["items"] == []
        )
        assert live_client.delete(f"/api/v1/account/reviews/{rev_id}").status_code == 204
    finally:
        with SessionLocal() as db:
            for email in (user1_email, user2_email):
                u = db.scalar(select(User).where(User.email == email))
                if u is not None:
                    db.execute(delete(Notification).where(Notification.user_id == u.id))
                    db.execute(delete(ReturnRequest).where(ReturnRequest.user_id == u.id))
                    db.execute(delete(Review).where(Review.user_id == u.id))
                    db.execute(delete(Cart).where(Cart.user_id == u.id))
            if order_ids:
                db.execute(delete(Order).where(Order.id.in_(order_ids)))
            for email in (user1_email, user2_email):
                u = db.scalar(select(User).where(User.email == email))
                if u is not None:
                    db.delete(u)
            db.commit()
