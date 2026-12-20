"""End-to-end integration tests for Module 7 Shopping Cart, Coupons, and Wishlist."""

from collections.abc import Generator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.main import create_app
from app.models.auth import User
from app.models.catalog import Inventory, Product, ProductVariant
from app.models.shopping import Cart, CartItem, Wishlist


@pytest.fixture
def live_client() -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as client:
        yield client


def test_cart_pricing_coupons_stock_and_validation_edge_cases(
    live_client: TestClient,
) -> None:
    with SessionLocal() as db:
        tee = db.scalar(
            select(Product).where(Product.slug == "cipher-heavyweight-boxy-tee-obsidian")
        )
        assert tee is not None
        tee_var = db.scalar(select(ProductVariant).where(ProductVariant.product_id == tee.id))
        assert tee_var is not None
        inv = db.scalar(select(Inventory).where(Inventory.variant_id == tee_var.id))
        assert inv is not None
        var_id = str(tee_var.id)
        unit_price = tee.base_price_minor  # 199900 (₹1,999)
        avail = inv.quantity_on_hand - inv.quantity_reserved

    try:
        # 1. Add 1 unit to guest cart (₹1,999 -> below ₹2,999 free ship threshold)
        add = live_client.post(
            "/api/v1/cart/items",
            json={
                "variant_id": var_id,
                "quantity": 1,
                "unit_price_minor": 1,
                "discount_minor": 99999,
            },
        )
        assert add.status_code == 200
        cart = add.json()
        # Server ignores forged unit_price_minor and discount_minor!
        assert cart["subtotal_minor"] == unit_price
        assert cart["discount_minor"] == 0
        assert cart["shipping_minor"] == 14900
        assert cart["total_minor"] == unit_price + 14900
        item_id = cart["items"][0]["id"]

        # 2. Prevent exceeding available stock
        over = live_client.patch(
            f"/api/v1/cart/items/{item_id}", json={"quantity": min(20, avail + 1)}
        )
        assert over.status_code == 409

        # 3. Coupon edge cases
        bad_code = live_client.post("/api/v1/cart/coupon", json={"code": "NOPE123"})
        assert bad_code.status_code == 400

        expired = live_client.post("/api/v1/cart/coupon", json={"code": "EXPIRED20"})
        assert expired.status_code == 400
        assert "expired" in expired.json()["error"]["message"].lower()

        # WELCOME500 requires ₹2,500 minimum
        below_min = live_client.post("/api/v1/cart/coupon", json={"code": "WELCOME500"})
        assert below_min.status_code == 400

        # FREESHIP zeroes shipping even under ₹2,999
        fs = live_client.post("/api/v1/cart/coupon", json={"code": "freeship"})
        assert fs.status_code == 200
        assert fs.json()["shipping_minor"] == 0
        assert fs.json()["total_minor"] == unit_price

        # CIPHER10 gives 10% off ₹1,999 = ₹199 (19990 minor units)
        c10 = live_client.post("/api/v1/cart/coupon", json={"code": "CIPHER10"})
        assert c10.status_code == 200
        c10_body = c10.json()
        expected_discount = (unit_price * 1000) // 10000
        assert c10_body["discount_minor"] == expected_discount
        assert c10_body["applied_coupon"]["code"] == "CIPHER10"

        # Simulate stale snapshot price drift -> GET /cart detects price_changed
        with SessionLocal() as db:
            ci = db.scalar(select(CartItem).where(CartItem.id == item_id))
            assert ci is not None
            ci.unit_price_snapshot_minor = 100000
            db.commit()

        refreshed = live_client.get("/api/v1/cart").json()
        assert refreshed["items"][0]["price_changed"] is True
        assert refreshed["items"][0]["unit_price_minor"] == unit_price

        # Raise quantity to 2 -> ₹3,998 - ₹399 = ₹3,599 >= ₹2,999 -> free shipping!
        qty2 = live_client.patch(f"/api/v1/cart/items/{item_id}", json={"quantity": 2})
        assert qty2.status_code == 200
        q2 = qty2.json()
        assert q2["subtotal_minor"] == unit_price * 2
        assert q2["shipping_minor"] == 0
        assert q2["free_shipping_remaining_minor"] == 0

        # Remove coupon -> subtotal unchanged, discount 0
        rem_c = live_client.delete("/api/v1/cart/coupon")
        assert rem_c.status_code == 200
        assert rem_c.json()["discount_minor"] == 0
        assert rem_c.json()["applied_coupon"] is None

        # Validate endpoint returns valid=True
        val = live_client.post("/api/v1/cart/validate")
        assert val.status_code == 200
        assert val.json()["valid"] is True

        # Remove item -> cart empty, can_checkout=False
        rm = live_client.delete(f"/api/v1/cart/items/{item_id}")
        assert rm.status_code == 200
        assert rm.json()["item_count"] == 0
        assert rm.json()["can_checkout"] is False
    finally:
        guest_tok = live_client.cookies.get("mc_guest_cart")
        if guest_tok:
            with SessionLocal() as db:
                db.execute(delete(Cart).where(Cart.guest_token == guest_tok))
                db.commit()


def test_wishlist_move_to_cart_unavailable_handling_and_login_merge(
    live_client: TestClient,
) -> None:
    tag = uuid4().hex[:8]
    email = f"mc-m7-{tag}@example.com"

    with SessionLocal() as db:
        tee = db.scalar(
            select(Product).where(Product.slug == "cipher-heavyweight-boxy-tee-obsidian")
        )
        sold_out = db.scalar(select(Product).where(Product.slug == "sold-out-archive-tee"))
        assert tee and sold_out
        tee_var = db.scalar(select(ProductVariant).where(ProductVariant.product_id == tee.id))
        assert tee_var
        tee_id = str(tee.id)
        tee_var_id = str(tee_var.id)
        sold_out_id = str(sold_out.id)

    try:
        # Guest adds item & coupon before registering
        live_client.post("/api/v1/cart/items", json={"variant_id": tee_var_id, "quantity": 1})
        live_client.post("/api/v1/cart/coupon", json={"code": "CIPHER10"})

        # Register -> guest cart + coupon promoted to authenticated PostgreSQL cart
        reg = live_client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "CipherUser123",
                "first_name": "Rohan",
                "last_name": "Shah",
            },
        )
        assert reg.status_code == 201
        assert reg.json()["merged_cart_items"] == 1

        user_cart = live_client.get("/api/v1/cart").json()
        assert user_cart["item_count"] == 1
        assert user_cart["applied_coupon"]["code"] == "CIPHER10"

        # Add active & sold-out product to wishlist
        t1 = live_client.post(
            "/api/v1/wishlist/toggle", json={"product_id": tee_id, "variant_id": tee_var_id}
        )
        assert t1.status_code == 200
        t2 = live_client.post("/api/v1/wishlist/toggle", json={"product_id": sold_out_id})
        assert t2.status_code == 200

        wl = live_client.get("/api/v1/wishlist").json()
        assert wl["count"] == 2
        active_wi = next(i for i in wl["items"] if i["product_id"] == tee_id)
        oos_wi = next(i for i in wl["items"] if i["product_id"] == sold_out_id)
        assert active_wi["is_available"] is True
        assert oos_wi["is_available"] is False

        # Moving sold-out item to cart MUST fail with 409
        fail_move = live_client.post(f"/api/v1/wishlist/items/{oos_wi['id']}/move-to-cart", json={})
        assert fail_move.status_code == 409

        # Moving active item atomically increments cart & removes from wishlist
        ok_move = live_client.post(
            f"/api/v1/wishlist/items/{active_wi['id']}/move-to-cart",
            json={"variant_id": tee_var_id, "quantity": 1},
        )
        assert ok_move.status_code == 200
        moved = ok_move.json()
        assert moved["cart"]["item_count"] == 2
        assert moved["wishlist"]["count"] == 1

        # Remove remaining sold-out wishlist item explicitly
        rm_wl = live_client.delete(f"/api/v1/wishlist/items/{oos_wi['id']}")
        assert rm_wl.status_code == 200
        assert rm_wl.json()["count"] == 0
    finally:
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == email))
            if user is not None:
                db.execute(delete(Cart).where(Cart.user_id == user.id))
                db.execute(delete(Wishlist).where(Wishlist.user_id == user.id))
                db.delete(user)
                db.commit()


def test_guest_cart_header_fallback_without_cookies() -> None:
    """Ensure guest add-to-cart, update, and register-merge work even if cookies are blocked."""
    app = create_app()
    tag = uuid4().hex[:8]
    email = f"mc-m7-hdr-{tag}@example.com"

    with SessionLocal() as db:
        tee = db.scalar(
            select(Product).where(Product.slug == "cipher-heavyweight-boxy-tee-obsidian")
        )
        assert tee is not None
        tee_var = db.scalar(select(ProductVariant).where(ProductVariant.product_id == tee.id))
        assert tee_var is not None
        var_id = str(tee_var.id)

    guest_token: str | None = None
    try:
        with TestClient(app) as client:
            add = client.post(
                "/api/v1/cart/items",
                json={"variant_id": var_id, "quantity": 1},
            )
            assert add.status_code == 200
            guest_token = add.headers.get("X-Guest-Cart-Token")
            assert guest_token is not None and len(guest_token) >= 16

            # Simulate browser dropping cookies completely (e.g. 127.0.0.1 -> localhost)
            client.cookies.clear()
            hdr = {"X-Guest-Cart-Token": guest_token}

            fetched = client.get("/api/v1/cart", headers=hdr)
            assert fetched.status_code == 200
            assert fetched.json()["item_count"] == 1
            item_id = fetched.json()["items"][0]["id"]

            patched = client.patch(
                f"/api/v1/cart/items/{item_id}",
                json={"quantity": 2},
                headers=hdr,
            )
            assert patched.status_code == 200
            assert patched.json()["item_count"] == 2

            reg = client.post(
                "/api/v1/auth/register",
                json={
                    "email": email,
                    "password": "CipherUser123",
                    "first_name": "Guest",
                    "last_name": "Header",
                },
                headers=hdr,
            )
            assert reg.status_code == 201
            assert reg.json()["merged_cart_items"] == 1
            assert reg.headers.get("X-Guest-Cart-Clear") == "1"

            user_cart = client.get("/api/v1/cart").json()
            assert user_cart["item_count"] == 2
    finally:
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == email))
            if user is not None:
                db.execute(delete(Cart).where(Cart.user_id == user.id))
                db.delete(user)
            if guest_token:
                db.execute(delete(Cart).where(Cart.guest_token == guest_token))
            db.commit()
