"""End-to-end RBAC & CRUD integration tests for Module 12 Complete Admin Dashboard."""

from collections.abc import Generator
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.main import create_app
from app.models.auth import Role, User, UserRole
from app.models.catalog import Collection, Inventory, Product, ProductVariant
from app.models.content_ops import AdminActivityLog, Banner, ContactMessage, NewsletterSubscriber
from app.models.coupons import Coupon
from app.models.inventory import InventoryMovement
from app.models.shopping import Cart


@pytest.fixture
def live_client() -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as client:
        yield client


def _register_and_assign(client: TestClient, email: str, role_slug: str) -> UUID:
    r = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "CipherStaff123",
            "first_name": "Staff",
            "last_name": role_slug,
        },
    )
    assert r.status_code == 201
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == email))
        role = db.scalar(select(Role).where(Role.slug == role_slug))
        assert u is not None and role is not None
        db.add(UserRole(user_id=u.id, role_id=role.id))
        db.commit()
        return u.id


def test_admin_rbac_analytics_crud_and_activity_logs(live_client: TestClient) -> None:
    tag = uuid4().hex[:8]
    sa_email = f"mc-m12-sa-{tag}@example.com"
    inv_email = f"mc-m12-inv-{tag}@example.com"
    sup_email = f"mc-m12-sup-{tag}@example.com"
    cust_email = f"mc-m12-cust-{tag}@example.com"
    col_slug = f"m12-edit-{tag}"
    coupon_code = f"M12{tag[:5].upper()}"
    sub_email = f"m12-news-{tag}@example.com"

    created_col_id: UUID | None = None
    created_coupon_id: UUID | None = None
    created_banner_id: UUID | None = None
    created_msg_id: UUID | None = None
    created_sub_id: UUID | None = None
    variant_id: UUID | None = None
    orig_on_hand = 0

    with SessionLocal() as db:
        tee = db.scalar(
            select(Product).where(Product.slug == "cipher-heavyweight-boxy-tee-obsidian")
        )
        assert tee is not None
        var = db.scalar(select(ProductVariant).where(ProductVariant.product_id == tee.id))
        assert var is not None
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == var.id))
        assert inv is not None
        variant_id = var.id
        orig_on_hand = inv.quantity_on_hand

    try:
        # 1. Unauthenticated MUST get 401
        assert live_client.get("/api/v1/admin/analytics/dashboard").status_code == 401
        assert live_client.get("/api/v1/admin/roles").status_code == 401

        # 2. Customer MUST get 403
        live_client.post(
            "/api/v1/auth/register",
            json={
                "email": cust_email,
                "password": "CipherUser123",
                "first_name": "Cust",
                "last_name": "One",
            },
        )
        assert live_client.get("/api/v1/admin/analytics/dashboard").status_code == 403
        assert live_client.get("/api/v1/admin/orders").status_code == 403
        live_client.post("/api/v1/auth/logout")

        # 3. Inventory Manager: allowed inventory, denied coupons/roles/support
        _register_and_assign(live_client, inv_email, "inventory_manager")
        assert live_client.get("/api/v1/admin/analytics/dashboard").status_code == 200
        assert live_client.get("/api/v1/admin/inventory").status_code == 200
        assert live_client.get("/api/v1/admin/coupons").status_code == 403
        assert live_client.get("/api/v1/admin/roles").status_code == 403
        assert live_client.get("/api/v1/admin/contact-messages").status_code == 403

        adj = live_client.post(
            f"/api/v1/admin/inventory/{variant_id}/adjust",
            json={"quantity_delta": 2, "movement_type": "purchase", "reason": "Test restock"},
        )
        assert adj.status_code == 200
        assert adj.json()["quantity_on_hand"] == orig_on_hand + 2
        live_client.post("/api/v1/auth/logout")

        # 4. Customer Support: allowed contact/reviews/returns, denied inventory adjust/roles
        _register_and_assign(live_client, sup_email, "customer_support")
        assert live_client.get("/api/v1/admin/contact-messages").status_code == 200
        assert live_client.get("/api/v1/admin/reviews").status_code == 200
        assert live_client.get("/api/v1/admin/returns").status_code == 200
        assert live_client.get("/api/v1/admin/inventory").status_code == 403
        assert live_client.get("/api/v1/admin/roles").status_code == 403
        live_client.post("/api/v1/auth/logout")

        # 5. Super Admin: full suite + real analytics + activity logs + role assignment
        sa_id = _register_and_assign(live_client, sa_email, "super_admin")

        dash = live_client.get("/api/v1/admin/analytics/dashboard")
        assert dash.status_code == 200
        d = dash.json()
        assert len(d["revenue_trend"]) == 14
        assert "total_sales_minor" in d
        assert "best_sellers" in d
        assert "low_stock_products" in d

        # Collections CRUD
        c_res = live_client.post(
            "/api/v1/admin/collections",
            json={"name": "M12 Edit", "slug": col_slug, "is_featured": True},
        )
        assert c_res.status_code == 201
        created_col_id = UUID(c_res.json()["id"])
        assert (
            live_client.patch(
                f"/api/v1/admin/collections/{created_col_id}", json={"is_active": False}
            ).status_code
            == 200
        )

        # Coupons CRUD
        cp_res = live_client.post(
            "/api/v1/admin/coupons",
            json={
                "code": coupon_code,
                "title": "Test 10%",
                "discount_type": "percentage",
                "discount_value": 1000,
            },
        )
        assert cp_res.status_code == 201
        created_coupon_id = UUID(cp_res.json()["id"])
        assert (
            live_client.patch(
                f"/api/v1/admin/coupons/{created_coupon_id}", json={"is_active": False}
            ).status_code
            == 200
        )

        # Banners CRUD
        b_res = live_client.post(
            "/api/v1/admin/banners",
            json={"title": f"M12 Banner {tag}", "cta_url": "/categories", "placement": "mid_page"},
        )
        assert b_res.status_code == 201
        created_banner_id = UUID(b_res.json()["id"])
        assert live_client.delete(f"/api/v1/admin/banners/{created_banner_id}").status_code == 204
        created_banner_id = None

        # Contact + Newsletter management
        with SessionLocal() as db:
            cm = ContactMessage(
                name="Test Buyer", email=f"buyer-{tag}@example.com", subject="Size", message="Help"
            )
            db.add(cm)
            db.flush()
            created_msg_id = cm.id
            db.commit()
        assert (
            live_client.patch(
                f"/api/v1/admin/contact-messages/{created_msg_id}",
                json={"status": "resolved", "admin_notes": "Replied"},
            ).status_code
            == 200
        )
        assert live_client.post(
            "/api/v1/newsletter/subscribe", json={"email": sub_email}
        ).status_code in {200, 201}
        nl = live_client.get(f"/api/v1/admin/newsletter?search={sub_email}").json()["items"]
        assert len(nl) == 1
        created_sub_id = UUID(nl[0]["id"])
        assert (
            live_client.patch(
                f"/api/v1/admin/newsletter/{created_sub_id}", json={"is_active": False}
            ).status_code
            == 200
        )

        # Settings, Roles, Customers, Orders, Refunds
        assert live_client.get("/api/v1/admin/settings").status_code == 200
        assert live_client.get("/api/v1/admin/customers").status_code == 200
        assert live_client.get("/api/v1/admin/orders").status_code == 200
        assert live_client.get("/api/v1/admin/refunds").status_code == 200

        roles_resp = live_client.get("/api/v1/admin/roles")
        assert roles_resp.status_code == 200
        role_slugs = {r["slug"] for r in roles_resp.json()}
        for required in (
            "super_admin",
            "admin",
            "product_manager",
            "inventory_manager",
            "order_manager",
            "customer_support",
        ):
            assert required in role_slugs

        # Activity Logs recorded real admin mutations
        logs = live_client.get("/api/v1/admin/activity-logs")
        assert logs.status_code == 200
        actions = {log["action"] for log in logs.json()["items"]}
        assert "inventory.adjusted" in actions
        assert "collection.created" in actions
        assert "coupon.created" in actions
        assert "contact.updated" in actions
        assert sa_id is not None
    finally:
        with SessionLocal() as db:
            if variant_id is not None:
                inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant_id))
                if inv is not None:
                    inv.quantity_on_hand = orig_on_hand
                db.execute(
                    delete(InventoryMovement).where(
                        InventoryMovement.variant_id == variant_id,
                        InventoryMovement.reason == "Test restock",
                    )
                )
            if created_col_id:
                db.execute(delete(Collection).where(Collection.id == created_col_id))
            if created_coupon_id:
                db.execute(delete(Coupon).where(Coupon.id == created_coupon_id))
            if created_banner_id:
                db.execute(delete(Banner).where(Banner.id == created_banner_id))
            if created_msg_id:
                db.execute(delete(ContactMessage).where(ContactMessage.id == created_msg_id))
            if created_sub_id:
                db.execute(
                    delete(NewsletterSubscriber).where(NewsletterSubscriber.id == created_sub_id)
                )
            for em in (sa_email, inv_email, sup_email, cust_email):
                u = db.scalar(select(User).where(User.email == em))
                if u is not None:
                    db.execute(
                        delete(AdminActivityLog).where(AdminActivityLog.actor_user_id == u.id)
                    )
                    db.execute(delete(Cart).where(Cart.user_id == u.id))
                    db.delete(u)
            db.commit()
