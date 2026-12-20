"""Integration tests for Module 13 Returns, Exchanges, Policy, Refunds & Support."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.main import create_app
from app.models.auth import Role, User, UserRole
from app.models.catalog import Inventory, Product, ProductVariant
from app.models.content_ops import (
    AdminActivityLog,
    ContactMessage,
    Notification,
    SiteSetting,
)
from app.models.inventory import InventoryMovement
from app.models.orders import Order, OrderItem, Payment, ReturnRequest
from app.models.returns_reviews import Refund
from app.models.shopping import Cart


@pytest.fixture
def live_client() -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as client:
        yield client


def test_returns_policy_exchanges_inspection_refund_and_support(
    live_client: TestClient,
) -> None:
    tag = uuid4().hex[:8]
    cust_email = f"mc-m13-cust-{tag}@example.com"
    admin_email = f"mc-m13-admin-{tag}@example.com"
    order_ids: list[UUID] = []
    contact_ids: list[UUID] = []
    orig_policy: dict | None = None
    orig_on_hand = 0

    with SessionLocal() as db:
        pol = db.scalar(select(SiteSetting).where(SiteSetting.setting_key == "returns.policy"))
        if pol and isinstance(pol.value_json, dict):
            orig_policy = dict(pol.value_json)
        tee = db.scalar(
            select(Product).where(Product.slug == "cipher-heavyweight-boxy-tee-obsidian")
        )
        assert tee is not None
        variants = list(
            db.scalars(select(ProductVariant).where(ProductVariant.product_id == tee.id)).all()
        )
        assert len(variants) >= 1
        v1 = variants[0]
        v2 = variants[1] if len(variants) > 1 else variants[0]
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == v1.id))
        assert inv is not None
        orig_on_hand = inv.quantity_on_hand
        tee_id = tee.id
        tee_name = tee.name
        tee_price = tee.base_price_minor
        v1_id = v1.id
        v1_sku = v1.sku
        v2_id = v2.id

    try:
        # 1. Public FAQ reflects live policy
        faq = live_client.get("/api/v1/support/faq")
        assert faq.status_code == 200
        assert len(faq.json()["items"]) >= 4

        # 2. Register customer & seed a paid delivered order + an expired delivered order
        assert (
            live_client.post(
                "/api/v1/auth/register",
                json={
                    "email": cust_email,
                    "password": "CipherUser123",
                    "first_name": "Tara",
                    "last_name": "Sen",
                },
            ).status_code
            == 201
        )
        with SessionLocal() as db:
            cust = db.scalar(select(User).where(User.email == cust_email))
            assert cust is not None
            cust_id = cust.id

            fresh = Order(
                order_number=f"MC-M13F-{tag.upper()}",
                user_id=cust_id,
                currency="INR",
                status="delivered",
                payment_status="paid",
                fulfillment_status="delivered",
                subtotal_minor=tee_price,
                total_minor=tee_price,
                shipping_address_snapshot={"recipient_name": "Tara", "city": "Mumbai"},
                billing_address_snapshot={"recipient_name": "Tara", "city": "Mumbai"},
                placed_at=datetime.now(UTC) - timedelta(days=2),
                paid_at=datetime.now(UTC) - timedelta(days=2),
            )
            old = Order(
                order_number=f"MC-M13O-{tag.upper()}",
                user_id=cust_id,
                currency="INR",
                status="delivered",
                payment_status="paid",
                fulfillment_status="delivered",
                subtotal_minor=tee_price,
                total_minor=tee_price,
                shipping_address_snapshot={"recipient_name": "Tara", "city": "Mumbai"},
                billing_address_snapshot={"recipient_name": "Tara", "city": "Mumbai"},
                placed_at=datetime.now(UTC) - timedelta(days=40),
                paid_at=datetime.now(UTC) - timedelta(days=40),
                updated_at=datetime.now(UTC) - timedelta(days=40),
            )
            db.add_all([fresh, old])
            db.flush()
            # Force old order updated_at explicitly in case onupdate touched it
            old.updated_at = datetime.now(UTC) - timedelta(days=40)
            oi_fresh = OrderItem(
                order_id=fresh.id,
                product_id=tee_id,
                variant_id=v1_id,
                sku_snapshot=v1_sku,
                product_name_snapshot=tee_name,
                quantity=1,
                unit_price_minor=tee_price,
                discount_minor=0,
                tax_minor=0,
                line_total_minor=tee_price,
            )
            pay = Payment(
                order_id=fresh.id,
                provider="cod",
                currency="INR",
                amount_minor=tee_price,
                status="succeeded",
                paid_at=datetime.now(UTC),
            )
            db.add_all([oi_fresh, pay])
            db.commit()
            order_ids.extend([fresh.id, old.id])
            fresh_num = fresh.order_number
            old_num = old.order_number
            oi_fresh_id = str(oi_fresh.id)

        # 3. Eligible orders excludes expired order
        elig = live_client.get("/api/v1/account/returns/eligible-orders")
        assert elig.status_code == 200
        elig_nums = [o["order_number"] for o in elig.json()]
        assert fresh_num in elig_nums
        assert old_num not in elig_nums

        # Submitting return on expired order MUST fail 409
        expired_req = live_client.post(
            "/api/v1/account/returns",
            json={"order_number": old_num, "request_type": "return", "reason": "Changed mind"},
        )
        assert expired_req.status_code == 409
        assert expired_req.json()["error"]["code"] == "return_window_expired"

        # 4. Submit return request (does NOT auto-refund!)
        ret_resp = live_client.post(
            "/api/v1/account/returns",
            json={
                "order_number": fresh_num,
                "request_type": "return",
                "reason": "Size too large",
                "items": [{"order_item_id": oi_fresh_id, "quantity": 1}],
            },
        )
        assert ret_resp.status_code == 201
        ret_id = ret_resp.json()["id"]
        assert ret_resp.json()["status"] == "requested"
        assert ret_resp.json()["inspection_status"] == "pending"

        # 5. Customer submits contact inquiry & tracks status
        c_sub = live_client.post(
            "/api/v1/contact",
            json={
                "name": "Tara Sen",
                "email": cust_email,
                "subject": "Return pickup question",
                "message": "When will the studio schedule pickup for my tee?",
            },
        )
        assert c_sub.status_code == 201
        my_msgs = live_client.get("/api/v1/account/support-messages")
        assert my_msgs.status_code == 200
        assert len(my_msgs.json()) == 1
        contact_id = my_msgs.json()[0]["id"]
        contact_ids.append(UUID(contact_id))

        # 6. Register Super Admin
        live_client.post("/api/v1/auth/logout")
        assert (
            live_client.post(
                "/api/v1/auth/register",
                json={
                    "email": admin_email,
                    "password": "CipherAdmin123",
                    "first_name": "Ops",
                    "last_name": "Admin",
                },
            ).status_code
            == 201
        )
        with SessionLocal() as db:
            au = db.scalar(select(User).where(User.email == admin_email))
            sa_role = db.scalar(select(Role).where(Role.slug == "super_admin"))
            assert au is not None and sa_role is not None
            db.add(UserRole(user_id=au.id, role_id=sa_role.id))
            db.commit()

        # 7. Refund MUST fail while status='requested' (no automatic refunds!)
        early_ref = live_client.post(f"/api/v1/admin/returns/{ret_id}/refund", json={})
        assert early_ref.status_code == 409
        assert early_ref.json()["error"]["code"] == "return_not_eligible_for_refund"

        # 8. Mark received with failed inspection -> refund MUST still be blocked
        fail_insp = live_client.patch(
            f"/api/v1/admin/returns/{ret_id}",
            json={"status": "received", "inspection_status": "failed", "admin_notes": "Worn"},
        )
        assert fail_insp.status_code == 200
        blk_ref = live_client.post(f"/api/v1/admin/returns/{ret_id}/refund", json={})
        assert blk_ref.status_code == 409
        assert blk_ref.json()["error"]["code"] == "inspection_not_passed"

        # 9. Pass inspection + restock -> increments stock & logs return movement
        pass_insp = live_client.patch(
            f"/api/v1/admin/returns/{ret_id}",
            json={
                "status": "received",
                "inspection_status": "passed",
                "restock_items": True,
                "admin_notes": "Tags intact",
            },
        )
        assert pass_insp.status_code == 200
        with SessionLocal() as db:
            inv_after = db.scalar(select(Inventory).where(Inventory.variant_id == v1_id))
            assert inv_after is not None
            assert inv_after.quantity_on_hand == orig_on_hand + 1

        # 10. Initiate refund -> succeeds once; second call rejected (duplicate prevention)
        ok_ref = live_client.post(
            f"/api/v1/admin/returns/{ret_id}/refund",
            json={"reason": "Approved return refund"},
        )
        assert ok_ref.status_code == 201
        assert ok_ref.json()["return_status"] == "refunded"

        dup_ref = live_client.post(f"/api/v1/admin/returns/{ret_id}/refund", json={})
        assert dup_ref.status_code == 409

        # 11. Disable exchanges via configurable policy -> exchange creation returns 400
        upd_pol = live_client.patch(
            "/api/v1/admin/returns/policy",
            json={
                "return_window_days": 14,
                "exchange_enabled": False,
                "require_delivered": True,
                "require_images_for_damaged": False,
                "max_supporting_images": 4,
                "allowed_reasons": ["Size too small"],
            },
        )
        assert upd_pol.status_code == 200

        # Resolve support inquiry
        assert (
            live_client.patch(
                f"/api/v1/admin/contact-messages/{contact_id}",
                json={"status": "resolved", "admin_notes": "Pickup booked"},
            ).status_code
            == 200
        )

        # Log back in as customer to verify exchange blocked by live policy & support reply visible
        live_client.post(
            "/api/v1/auth/login", json={"email": cust_email, "password": "CipherUser123"}
        )
        # Re-open fresh order as delivered in test to isolate the exchange_enabled policy check
        with SessionLocal() as db:
            f_ord = db.scalar(select(Order).where(Order.order_number == fresh_num))
            assert f_ord is not None
            f_ord.status = "delivered"
            db.commit()
        exch_blk = live_client.post(
            "/api/v1/account/returns",
            json={
                "order_number": fresh_num,
                "request_type": "exchange",
                "exchange_variant_id": str(v2_id),
                "reason": "Size too small",
            },
        )
        assert exch_blk.status_code == 400
        assert exch_blk.json()["error"]["code"] == "exchange_disabled"
        assert live_client.get("/api/v1/account/support-messages").json()[0]["status"] == "resolved"
    finally:
        with SessionLocal() as db:
            if orig_policy is not None:
                pol = db.scalar(
                    select(SiteSetting).where(SiteSetting.setting_key == "returns.policy")
                )
                if pol is not None:
                    pol.value_json = orig_policy
            inv = db.scalar(select(Inventory).where(Inventory.variant_id == v1_id))
            if inv is not None:
                inv.quantity_on_hand = orig_on_hand
            if order_ids:
                ret_ids = list(
                    db.scalars(
                        select(ReturnRequest.id).where(ReturnRequest.order_id.in_(order_ids))
                    ).all()
                )
                if ret_ids:
                    db.execute(
                        delete(InventoryMovement).where(InventoryMovement.reference_id.in_(ret_ids))
                    )
                db.execute(delete(Refund).where(Refund.order_id.in_(order_ids)))
                db.execute(delete(ReturnRequest).where(ReturnRequest.order_id.in_(order_ids)))
                db.execute(delete(Order).where(Order.id.in_(order_ids)))
            if contact_ids:
                db.execute(delete(ContactMessage).where(ContactMessage.id.in_(contact_ids)))
            for em in (cust_email, admin_email):
                u = db.scalar(select(User).where(User.email == em))
                if u is not None:
                    db.execute(delete(Notification).where(Notification.user_id == u.id))
                    db.execute(
                        delete(AdminActivityLog).where(AdminActivityLog.actor_user_id == u.id)
                    )
                    db.execute(delete(Cart).where(Cart.user_id == u.id))
                    db.delete(u)
            db.commit()
