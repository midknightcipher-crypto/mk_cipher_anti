"""End-to-end integration tests for Module 2 Auth & Account flows on live PostgreSQL."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.core.rate_limit import auth_rate_limiter
from app.core.security import GUEST_CART_COOKIE_NAME, create_access_token, hash_opaque_token
from app.db.session import SessionLocal
from app.main import create_app
from app.models.auth import User, UserSession
from app.models.catalog import Category, Color, Product, ProductVariant, Size
from app.models.shopping import Cart, CartItem


@pytest.fixture
def live_client() -> Generator[TestClient, None, None]:
    auth_rate_limiter.reset()
    settings = get_settings()
    prev_expose = settings.expose_dev_auth_tokens
    prev_limit = settings.login_rate_limit_attempts
    settings.expose_dev_auth_tokens = True
    settings.login_rate_limit_attempts = 20

    app = create_app()
    with TestClient(app) as client:
        yield client

    settings.expose_dev_auth_tokens = prev_expose
    settings.login_rate_limit_attempts = prev_limit
    auth_rate_limiter.reset()


def _cleanup_user_by_email(email: str) -> None:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if user is not None:
            db.delete(user)
            db.commit()


def test_full_auth_account_address_and_reset_lifecycle(live_client: TestClient) -> None:
    tag = uuid4().hex[:8]
    email = f"mc-test-{tag}@example.com"
    password = "CipherPass123"
    new_password = "UpdatedPass456"
    other_email = f"mc-other-{tag}@example.com"

    try:
        # 1. Register
        reg = live_client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": password,
                "first_name": "Aarav",
                "last_name": "Sen",
                "phone": "+919876543210",
            },
        )
        assert reg.status_code == 201, reg.text
        reg_body = reg.json()
        assert reg_body["user"]["email"] == email
        assert reg_body["user"]["roles"] == ["customer"]
        assert reg_body["user"]["is_email_verified"] is False
        assert "mc_access_token" in live_client.cookies
        verify_token = reg_body["dev_verification_token"]
        assert verify_token

        # Duplicate email rejected
        dup = live_client.post(
            "/api/v1/auth/register",
            json={"email": email.upper(), "password": password, "first_name": "Dup"},
        )
        assert dup.status_code == 409

        # 2. Verify email (single-use)
        ver_ok = live_client.post("/api/v1/auth/verify-email", json={"token": verify_token})
        assert ver_ok.status_code == 200
        ver_reuse = live_client.post("/api/v1/auth/verify-email", json={"token": verify_token})
        assert ver_reuse.status_code == 400

        # 3. Profile GET / PATCH
        me = live_client.get("/api/v1/users/me")
        assert me.status_code == 200
        assert me.json()["is_email_verified"] is True

        upd = live_client.patch(
            "/api/v1/users/me", json={"first_name": "Arjun", "phone": "+919000011111"}
        )
        assert upd.status_code == 200
        assert upd.json()["first_name"] == "Arjun"
        assert upd.json()["phone"] == "+919000011111"

        # 4. Address CRUD & default exclusivity
        addr1 = live_client.post(
            "/api/v1/users/addresses",
            json={
                "label": "Home",
                "recipient_name": "Arjun Sen",
                "phone": "+919000011111",
                "line1": "12 Park Street",
                "city": "Kolkata",
                "state": "West Bengal",
                "postal_code": "700016",
                "country_code": "IN",
                "address_type": "both",
            },
        )
        assert addr1.status_code == 201
        addr1_id = addr1.json()["id"]
        assert addr1.json()["is_default_shipping"] is True
        assert addr1.json()["is_default_billing"] is True

        addr2 = live_client.post(
            "/api/v1/users/addresses",
            json={
                "label": "Studio",
                "recipient_name": "Arjun Sen",
                "phone": "+919000011111",
                "line1": "44 Bandra West",
                "city": "Mumbai",
                "state": "Maharashtra",
                "postal_code": "400050",
                "country_code": "IN",
                "address_type": "shipping",
                "is_default_shipping": True,
            },
        )
        assert addr2.status_code == 201
        addr2_id = addr2.json()["id"]

        listed = live_client.get("/api/v1/users/addresses")
        assert listed.status_code == 200
        by_id = {row["id"]: row for row in listed.json()}
        assert by_id[addr2_id]["is_default_shipping"] is True
        assert by_id[addr1_id]["is_default_shipping"] is False

        patched = live_client.patch(
            f"/api/v1/users/addresses/{addr2_id}",
            json={"landmark": "Near Pali Hill"},
        )
        assert patched.status_code == 200
        assert patched.json()["landmark"] == "Near Pali Hill"

        # 5. Refresh rotation & reuse detection
        old_refresh = live_client.cookies.get("mc_refresh_token")
        assert old_refresh
        refreshed = live_client.post("/api/v1/auth/refresh")
        assert refreshed.status_code == 200
        new_refresh = live_client.cookies.get("mc_refresh_token")
        assert new_refresh and new_refresh != old_refresh

        # Reusing old refresh token must fail AND revoke all sessions
        live_client.cookies.set("mc_refresh_token", old_refresh, path="/api/v1/auth")
        reused = live_client.post("/api/v1/auth/refresh")
        assert reused.status_code == 401
        assert live_client.get("/api/v1/users/me").status_code == 401

        # 6. Wrong password login & valid login
        bad_login = live_client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "WrongPassword9"},
        )
        assert bad_login.status_code == 401

        good_login = live_client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert good_login.status_code == 200

        # 7. Forgot password & reset password (single-use + revokes sessions)
        unknown_fp = live_client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "nobody-unknown@example.com"},
        )
        assert unknown_fp.status_code == 200
        assert unknown_fp.json()["dev_token"] is None

        fp = live_client.post("/api/v1/auth/forgot-password", json={"email": email})
        assert fp.status_code == 200
        reset_token = fp.json()["dev_token"]
        assert reset_token

        reset_ok = live_client.post(
            "/api/v1/auth/reset-password",
            json={"token": reset_token, "new_password": new_password},
        )
        assert reset_ok.status_code == 200

        # Token cannot be reused
        reset_reuse = live_client.post(
            "/api/v1/auth/reset-password",
            json={"token": reset_token, "new_password": "AnotherPass789"},
        )
        assert reset_reuse.status_code == 400

        # Old password fails; new password succeeds
        assert (
            live_client.post(
                "/api/v1/auth/login", json={"email": email, "password": password}
            ).status_code
            == 401
        )
        assert (
            live_client.post(
                "/api/v1/auth/login", json={"email": email, "password": new_password}
            ).status_code
            == 200
        )

        # 8. Change password
        bad_cp = live_client.post(
            "/api/v1/auth/change-password",
            json={"current_password": "WrongPassword9", "new_password": "FinalPass999"},
        )
        assert bad_cp.status_code == 400
        good_cp = live_client.post(
            "/api/v1/auth/change-password",
            json={"current_password": new_password, "new_password": "FinalPass999"},
        )
        assert good_cp.status_code == 200

        # 9. Cross-user address isolation check
        other_reg = live_client.post(
            "/api/v1/auth/register",
            json={"email": other_email, "password": password, "first_name": "Other"},
        )
        assert other_reg.status_code == 201
        forbidden_del = live_client.delete(f"/api/v1/users/addresses/{addr1_id}")
        assert forbidden_del.status_code == 404

        # 10. Logout revokes session
        assert live_client.post("/api/v1/auth/logout").status_code == 200
        assert live_client.get("/api/v1/users/me").status_code == 401

        # 11. Expired access token rejected cleanly
        expired_tok = create_access_token(
            settings=get_settings(),
            user_id=uuid4(),
            session_id=uuid4(),
            roles=["customer"],
            expires_minutes=-5,
        )
        exp_resp = live_client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {expired_tok}"},
        )
        assert exp_resp.status_code == 401
        assert exp_resp.json()["error"]["code"] == "access_token_expired"

        # 12. Expired refresh session rejected cleanly
        with SessionLocal() as db:
            u = db.scalar(select(User).where(User.email == email))
            assert u is not None
            raw_exp = f"exp-refresh-{uuid4().hex}"
            db.add(
                UserSession(
                    user_id=u.id,
                    refresh_token_hash=hash_opaque_token(raw_exp),
                    expires_at=datetime.now(UTC) - timedelta(minutes=1),
                )
            )
            db.commit()
        live_client.cookies.set("mc_refresh_token", raw_exp, path="/api/v1/auth")
        assert live_client.post("/api/v1/auth/refresh").status_code == 401

        # Delete own addresses test after signing back in
        assert (
            live_client.post(
                "/api/v1/auth/login", json={"email": email, "password": "FinalPass999"}
            ).status_code
            == 200
        )
        assert live_client.delete(f"/api/v1/users/addresses/{addr2_id}").status_code == 204
        assert live_client.delete(f"/api/v1/users/addresses/{addr1_id}").status_code == 204
        assert live_client.get("/api/v1/users/addresses").json() == []
    finally:
        _cleanup_user_by_email(email)
        _cleanup_user_by_email(other_email)


def test_login_rate_limiting_returns_429(live_client: TestClient) -> None:
    auth_rate_limiter.reset()
    settings = get_settings()
    prev = settings.login_rate_limit_attempts
    settings.login_rate_limit_attempts = 2
    try:
        email = f"ratelimit-{uuid4().hex[:6]}@example.com"
        assert (
            live_client.post(
                "/api/v1/auth/login", json={"email": email, "password": "bad"}
            ).status_code
            == 401
        )
        assert (
            live_client.post(
                "/api/v1/auth/login", json={"email": email, "password": "bad"}
            ).status_code
            == 401
        )
        blocked = live_client.post("/api/v1/auth/login", json={"email": email, "password": "bad"})
        assert blocked.status_code == 429
        assert blocked.json()["error"]["code"] == "rate_limited"
    finally:
        settings.login_rate_limit_attempts = prev
        auth_rate_limiter.reset()


def test_guest_cart_merges_into_user_cart_on_login(live_client: TestClient) -> None:
    tag = uuid4().hex[:8]
    email = f"mc-merge-{tag}@example.com"
    password = "MergePass123"
    guest_token = f"guest-token-{tag}"
    product_id = None
    variant_id = None

    try:
        reg = live_client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "first_name": "Merge"},
        )
        assert reg.status_code == 201
        user_id = reg.json()["user"]["id"]
        live_client.post("/api/v1/auth/logout")

        # Seed a temp product, variant, user cart (qty 2), and guest cart (qty 3).
        with SessionLocal() as db:
            cat = db.scalar(select(Category).where(Category.slug == "t-shirts"))
            size = db.scalar(select(Size).where(Size.code == "M"))
            color = db.scalar(select(Color).where(Color.slug == "obsidian-black"))
            assert cat and size and color

            product = Product(
                category_id=cat.id,
                name=f"Temp Tee {tag}",
                slug=f"temp-tee-{tag}",
                base_price_minor=149900,
                status="draft",
            )
            db.add(product)
            db.flush()
            product_id = product.id

            variant = ProductVariant(
                product_id=product.id,
                size_id=size.id,
                color_id=color.id,
                sku=f"MC-TMP-{tag}",
            )
            db.add(variant)
            db.flush()
            variant_id = variant.id

            user_cart = Cart(user_id=user_id, currency="INR", status="active")
            guest_cart = Cart(guest_token=guest_token, currency="INR", status="active")
            db.add_all([user_cart, guest_cart])
            db.flush()

            db.add(
                CartItem(
                    cart_id=user_cart.id,
                    variant_id=variant.id,
                    quantity=2,
                    unit_price_snapshot_minor=149900,
                )
            )
            db.add(
                CartItem(
                    cart_id=guest_cart.id,
                    variant_id=variant.id,
                    quantity=3,
                    unit_price_snapshot_minor=149900,
                )
            )
            db.commit()

        live_client.cookies.set(GUEST_CART_COOKIE_NAME, guest_token, path="/")
        login_res = live_client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert login_res.status_code == 200
        assert login_res.json()["merged_cart_items"] == 1

        with SessionLocal() as db:
            merged_cart = db.scalar(
                select(Cart).where(Cart.user_id == user_id, Cart.status == "active")
            )
            assert merged_cart is not None
            item = db.scalar(
                select(CartItem).where(
                    CartItem.cart_id == merged_cart.id,
                    CartItem.variant_id == variant_id,
                )
            )
            assert item is not None
            assert item.quantity == 5
            g_cart = db.scalar(select(Cart).where(Cart.guest_token == guest_token))
            assert g_cart is not None and g_cart.status == "converted"
    finally:
        with SessionLocal() as db:
            db.execute(delete(Cart).where(Cart.guest_token == guest_token))
            if product_id is not None:
                db.execute(delete(Product).where(Product.id == product_id))
            db.commit()
        _cleanup_user_by_email(email)
