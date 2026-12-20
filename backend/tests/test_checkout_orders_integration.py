"""End-to-end integration tests for Module 8 Checkout and Order Management."""

from collections.abc import Generator
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.main import create_app
from app.models.auth import Role, User, UserRole
from app.models.catalog import Inventory, Product, ProductVariant
from app.models.content_ops import AdminActivityLog, SiteSetting
from app.models.coupons import Coupon
from app.models.inventory import InventoryMovement
from app.models.orders import Order
from app.models.shopping import Cart


@pytest.fixture
def live_client() -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as client:
        yield client


def _sample_address(postal_code: str = "400001") -> dict[str, str]:
    return {
        "recipient_name": "Aarav Mehta",
        "phone": "9876543210",
        "line1": "14 Carter Road",
        "line2": "Sea Breeze Apt",
        "city": "Mumbai",
        "state": "Maharashtra",
        "postal_code": postal_code,
        "country_code": "IN",
    }


def _cleanup_orders_and_restore(
    *,
    order_ids: list[UUID],
    variant_reserved_before: dict[UUID, int],
    coupon_used_before: dict[UUID, int],
    user_emails: list[str],
    guest_tokens: list[str],
) -> None:
    with SessionLocal() as db:
        if order_ids:
            db.execute(
                delete(InventoryMovement).where(InventoryMovement.reference_id.in_(order_ids))
            )
            db.execute(
                delete(AdminActivityLog).where(
                    AdminActivityLog.entity_type == "order",
                    AdminActivityLog.entity_id.in_(order_ids),
                )
            )
            db.execute(delete(Order).where(Order.id.in_(order_ids)))

        for vid, reserved in variant_reserved_before.items():
            inv = db.scalar(select(Inventory).where(Inventory.variant_id == vid))
            if inv is not None:
                inv.quantity_reserved = reserved

        for cid, used_count in coupon_used_before.items():
            coupon = db.scalar(select(Coupon).where(Coupon.id == cid))
            if coupon is not None:
                coupon.used_count = used_count

        if guest_tokens:
            db.execute(delete(Cart).where(Cart.guest_token.in_(guest_tokens)))

        for email in user_emails:
            user = db.scalar(select(User).where(User.email == email))
            if user is not None:
                db.execute(delete(Cart).where(Cart.user_id == user.id))
                db.delete(user)

        db.commit()


def test_checkout_config_and_serviceability(live_client: TestClient) -> None:
    cfg = live_client.get("/api/v1/checkout/config")
    assert cfg.status_code == 200
    body = cfg.json()
    assert "guest_checkout_enabled" in body
    assert "cod_enabled" in body
    assert "stripe_enabled" in body
    assert body["currency"] == "INR"

    metro = live_client.get("/api/v1/checkout/serviceability?postal_code=400001")
    assert metro.status_code == 200
    m = metro.json()
    assert m["serviceable"] is True
    assert m["estimated_days_min"] == 2
    assert m["estimated_days_max"] == 4

    non_metro = live_client.get("/api/v1/checkout/serviceability?postal_code=682001")
    assert non_metro.status_code == 200
    nm = non_metro.json()
    assert nm["serviceable"] is True
    assert nm["estimated_days_min"] == 4
    assert nm["estimated_days_max"] == 7

    bad_zero = live_client.get("/api/v1/checkout/serviceability?postal_code=000123")
    assert bad_zero.status_code == 200
    assert bad_zero.json()["serviceable"] is False

    bad_short = live_client.get("/api/v1/checkout/serviceability?postal_code=1234")
    assert bad_short.status_code == 200
    assert bad_short.json()["serviceable"] is False


def test_full_checkout_idempotency_payment_failure_cancel_and_admin_fsm(
    live_client: TestClient,
) -> None:
    tag = uuid4().hex[:8]
    customer_email = f"mc-m8-cust-{tag}@example.com"
    admin_email = f"mc-m8-admin-{tag}@example.com"
    created_order_ids: list[UUID] = []
    variant_reserved_before: dict[UUID, int] = {}
    coupon_used_before: dict[UUID, int] = {}

    with SessionLocal() as db:
        tee = db.scalar(
            select(Product).where(Product.slug == "cipher-heavyweight-boxy-tee-obsidian")
        )
        assert tee is not None
        tee_var = db.scalar(select(ProductVariant).where(ProductVariant.product_id == tee.id))
        assert tee_var is not None
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == tee_var.id))
        assert inv is not None
        coupon = db.scalar(select(Coupon).where(Coupon.code == "CIPHER10"))
        assert coupon is not None

        tee_var_id = tee_var.id
        unit_price = (
            tee_var.price_override_minor
            if tee_var.price_override_minor is not None
            else tee.base_price_minor
        )
        initial_reserved = inv.quantity_reserved
        variant_reserved_before[tee_var_id] = initial_reserved
        coupon_used_before[coupon.id] = coupon.used_count

    try:
        # 1. Register customer
        reg = live_client.post(
            "/api/v1/auth/register",
            json={
                "email": customer_email,
                "password": "CipherUser123",
                "first_name": "Aarav",
                "last_name": "Mehta",
            },
        )
        assert reg.status_code == 201

        # 2. Add 1 unit + apply CIPHER10 (10% off)
        add = live_client.post(
            "/api/v1/cart/items", json={"variant_id": str(tee_var_id), "quantity": 1}
        )
        assert add.status_code == 200
        c10 = live_client.post("/api/v1/cart/coupon", json={"code": "CIPHER10"})
        assert c10.status_code == 200
        expected_discount = (unit_price * 1000) // 10000
        expected_shipping = 14900 if (unit_price - expected_discount) < 299900 else 0
        expected_total = unit_price - expected_discount + expected_shipping

        # 3. Place Stripe order with forged totals in payload & Idempotency-Key
        idem_key = f"idem-m8-{tag}"
        order_resp = live_client.post(
            "/api/v1/checkout/orders",
            headers={"Idempotency-Key": idem_key},
            json={
                "contact_email": customer_email,
                "shipping_address": _sample_address("400001"),
                "use_shipping_as_billing": True,
                "payment_method": "stripe",
                "subtotal_minor": 1,
                "discount_minor": 999999,
                "total_minor": 1,
                "payment_status": "paid",
            },
        )
        assert order_resp.status_code == 201
        order = order_resp.json()
        order_id = UUID(order["id"])
        order_number = order["order_number"]
        created_order_ids.append(order_id)

        assert order_number.startswith("MC-")
        assert len(order_number) == 18
        assert order["status"] == "pending_payment"
        assert order["payment_status"] == "pending"
        assert order["paid_at"] is None
        assert order["subtotal_minor"] == unit_price
        assert order["discount_minor"] == expected_discount
        assert order["shipping_minor"] == expected_shipping
        assert order["total_minor"] == expected_total
        assert order["coupon_code_snapshot"] == "CIPHER10"
        assert order["shipping_address_snapshot"]["postal_code"] == "400001"
        assert order["billing_address_snapshot"]["postal_code"] == "400001"
        assert len(order["items"]) == 1
        assert order["items"][0]["quantity"] == 1
        assert len(order["status_history"]) == 1

        # Verify DB stock reservation & InventoryMovement
        with SessionLocal() as db:
            inv_after = db.scalar(select(Inventory).where(Inventory.variant_id == tee_var_id))
            assert inv_after is not None
            assert inv_after.quantity_reserved == initial_reserved + 1
            move = db.scalar(
                select(InventoryMovement).where(
                    InventoryMovement.reference_id == order_id,
                    InventoryMovement.movement_type == "reservation",
                )
            )
            assert move is not None
            assert move.quantity_delta == 1

        # 4. Duplicate submission with same Idempotency-Key returns same order without extra reserve
        replay = live_client.post(
            "/api/v1/checkout/orders",
            headers={"Idempotency-Key": idem_key},
            json={
                "contact_email": customer_email,
                "shipping_address": _sample_address("400001"),
                "use_shipping_as_billing": True,
                "payment_method": "stripe",
            },
        )
        assert replay.status_code == 201
        assert replay.json()["order_number"] == order_number
        with SessionLocal() as db:
            inv_check = db.scalar(select(Inventory).where(Inventory.variant_id == tee_var_id))
            assert inv_check is not None
            assert inv_check.quantity_reserved == initial_reserved + 1

        # 5. Record payment failure -> payment_status='failed', order stays pending_payment
        fail = live_client.post(
            f"/api/v1/orders/{order_number}/payment-failed",
            json={"failure_code": "card_declined", "failure_message": "Insufficient funds"},
        )
        assert fail.status_code == 200
        fail_body = fail.json()
        assert fail_body["payment_status"] == "failed"
        assert fail_body["status"] == "pending_payment"
        assert fail_body["payments"][0]["status"] == "failed"

        # 6. List My Orders includes the order
        history = live_client.get("/api/v1/orders")
        assert history.status_code == 200
        assert any(o["order_number"] == order_number for o in history.json()["items"])

        # 7. Cancel order releases reserved stock atomically
        cancel = live_client.post(
            f"/api/v1/orders/{order_number}/cancel", json={"reason": "Changed size"}
        )
        assert cancel.status_code == 200
        assert cancel.json()["status"] == "cancelled"
        assert cancel.json()["payments"][0]["status"] == "failed"

        with SessionLocal() as db:
            inv_rel = db.scalar(select(Inventory).where(Inventory.variant_id == tee_var_id))
            assert inv_rel is not None
            assert inv_rel.quantity_reserved == initial_reserved
            rel_move = db.scalar(
                select(InventoryMovement).where(
                    InventoryMovement.reference_id == order_id,
                    InventoryMovement.movement_type == "release",
                )
            )
            assert rel_move is not None
            assert rel_move.quantity_delta == -1

        # 8. Cancelling twice returns 409
        cancel_again = live_client.post(f"/api/v1/orders/{order_number}/cancel", json={})
        assert cancel_again.status_code == 409

        # 9. Customer cannot invoke admin transition endpoint (403)
        forbid = live_client.patch(
            f"/api/v1/admin/orders/{order_id}/status",
            json={"to_status": "shipped"},
        )
        assert forbid.status_code == 403

        # 10. Place COD order & test admin FSM transitions
        live_client.post("/api/v1/cart/items", json={"variant_id": str(tee_var_id), "quantity": 1})
        cod_resp = live_client.post(
            "/api/v1/checkout/orders",
            json={
                "contact_email": customer_email,
                "shipping_address": _sample_address("400001"),
                "use_shipping_as_billing": False,
                "billing_address": _sample_address("110001"),
                "payment_method": "cod",
            },
        )
        assert cod_resp.status_code == 201
        cod = cod_resp.json()
        cod_id = UUID(cod["id"])
        created_order_ids.append(cod_id)
        assert cod["status"] == "confirmed"
        assert cod["payment_status"] == "pending"
        assert cod["billing_address_snapshot"]["postal_code"] == "110001"

        # Register admin user and grant super_admin
        live_client.post("/api/v1/auth/logout")
        admin_reg = live_client.post(
            "/api/v1/auth/register",
            json={
                "email": admin_email,
                "password": "CipherAdmin123",
                "first_name": "Ops",
                "last_name": "Admin",
            },
        )
        assert admin_reg.status_code == 201
        with SessionLocal() as db:
            admin_user = db.scalar(select(User).where(User.email == admin_email))
            sa_role = db.scalar(select(Role).where(Role.slug == "super_admin"))
            assert admin_user is not None and sa_role is not None
            db.add(UserRole(user_id=admin_user.id, role_id=sa_role.id))
            db.commit()

        # Re-login to refresh claims if needed and test FSM
        live_client.post(
            "/api/v1/auth/login", json={"email": admin_email, "password": "CipherAdmin123"}
        )

        # Invalid jump: confirmed -> delivered must fail 409
        bad_jump = live_client.patch(
            f"/api/v1/admin/orders/{cod_id}/status", json={"to_status": "delivered"}
        )
        assert bad_jump.status_code == 409

        # Valid transitions: confirmed -> processing -> shipped -> delivered
        for step in ("processing", "shipped", "delivered"):
            ok_step = live_client.patch(
                f"/api/v1/admin/orders/{cod_id}/status", json={"to_status": step}
            )
            assert ok_step.status_code == 200
            assert ok_step.json()["status"] == step
    finally:
        _cleanup_orders_and_restore(
            order_ids=created_order_ids,
            variant_reserved_before=variant_reserved_before,
            coupon_used_before=coupon_used_before,
            user_emails=[customer_email, admin_email],
            guest_tokens=[],
        )


def test_guest_checkout_token_auth_and_disabled_setting(live_client: TestClient) -> None:
    tag = uuid4().hex[:8]
    guest_email = f"mc-m8-guest-{tag}@example.com"
    created_order_ids: list[UUID] = []
    variant_reserved_before: dict[UUID, int] = {}
    guest_tokens: list[str] = []
    original_setting: dict | None = None

    with SessionLocal() as db:
        tee = db.scalar(
            select(Product).where(Product.slug == "cipher-heavyweight-boxy-tee-obsidian")
        )
        assert tee is not None
        tee_var = db.scalar(select(ProductVariant).where(ProductVariant.product_id == tee.id))
        assert tee_var is not None
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == tee_var.id))
        assert inv is not None
        tee_var_id = tee_var.id
        variant_reserved_before[tee_var_id] = inv.quantity_reserved
        setting = db.scalar(
            select(SiteSetting).where(SiteSetting.setting_key == "checkout.settings")
        )
        if setting and isinstance(setting.value_json, dict):
            original_setting = dict(setting.value_json)

    try:
        # 1. Guest adds item & checks out
        live_client.post("/api/v1/cart/items", json={"variant_id": str(tee_var_id), "quantity": 1})
        guest_tok = live_client.cookies.get("mc_guest_cart")
        if guest_tok:
            guest_tokens.append(guest_tok)

        place = live_client.post(
            "/api/v1/checkout/orders",
            json={
                "contact_email": guest_email,
                "shipping_address": _sample_address("560001"),
                "use_shipping_as_billing": True,
                "payment_method": "stripe",
            },
        )
        assert place.status_code == 201
        body = place.json()
        order_id = UUID(body["id"])
        order_number = body["order_number"]
        access_token = body["guest_access_token"]
        created_order_ids.append(order_id)
        assert access_token

        # 2. Unauthorized lookup without token fails with 403
        no_tok = live_client.get(f"/api/v1/orders/{order_number}")
        assert no_tok.status_code == 403

        # 3. Lookup with valid token succeeds
        with_tok = live_client.get(f"/api/v1/orders/{order_number}?token={access_token}")
        assert with_tok.status_code == 200
        assert with_tok.json()["guest_email"] == guest_email

        # 4. Disable guest checkout -> unauthenticated placement returns 401
        with SessionLocal() as db:
            setting = db.scalar(
                select(SiteSetting).where(SiteSetting.setting_key == "checkout.settings")
            )
            if setting is not None:
                updated = dict(setting.value_json or {})
                updated["guest_checkout_enabled"] = False
                setting.value_json = updated
                db.commit()

        disabled = live_client.post(
            "/api/v1/checkout/orders",
            json={
                "contact_email": guest_email,
                "shipping_address": _sample_address("560001"),
                "use_shipping_as_billing": True,
                "payment_method": "stripe",
            },
        )
        assert disabled.status_code == 401
        assert disabled.json()["error"]["code"] == "guest_checkout_disabled"
    finally:
        if original_setting is not None:
            with SessionLocal() as db:
                setting = db.scalar(
                    select(SiteSetting).where(SiteSetting.setting_key == "checkout.settings")
                )
                if setting is not None:
                    setting.value_json = original_setting
                    db.commit()
        _cleanup_orders_and_restore(
            order_ids=created_order_ids,
            variant_reserved_before=variant_reserved_before,
            coupon_used_before={},
            user_emails=[],
            guest_tokens=guest_tokens,
        )
