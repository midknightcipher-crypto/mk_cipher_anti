"""End-to-end integration tests for Module 3 Homepage & Storefront APIs on live PostgreSQL."""

from collections.abc import Generator
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.rate_limit import auth_rate_limiter
from app.db.session import SessionLocal
from app.main import create_app
from app.models.auth import Role, User, UserRole
from app.models.catalog import Product, ProductVariant
from app.models.content_ops import ContactMessage, HomepageSection, NewsletterSubscriber
from app.models.orders import Order, OrderItem
from app.models.shopping import Cart, RecentlyViewedProduct


@pytest.fixture
def live_client() -> Generator[TestClient, None, None]:
    auth_rate_limiter.reset()
    app = create_app()
    with TestClient(app) as client:
        yield client
    auth_rate_limiter.reset()


def test_homepage_returns_ordered_sections_and_hides_inactive_or_sold_out(
    live_client: TestClient,
) -> None:
    res = live_client.get("/api/v1/storefront/homepage")
    assert res.status_code == 200
    body = res.json()

    # Chrome checks
    assert body["chrome"]["announcement"]["enabled"] is True
    assert "₹" in body["chrome"]["announcement"]["message"]
    nav_slugs = [c["slug"] for c in body["chrome"]["nav_categories"]]
    assert nav_slugs == ["t-shirts", "shirts", "jeans"]
    assert body["chrome"]["footer"]["brand_name"] == "MIDKNIGHT CIPHER"

    # Section order check (all 11 body sections after announcement bar)
    types = [s["section_type"] for s in body["sections"]]
    assert types == [
        "hero_banner",
        "new_arrivals",
        "trending_products",
        "category_grid",
        "featured_collections",
        "best_sellers",
        "recently_viewed",
        "featured_products",
        "brand_story",
        "services_benefits",
        "newsletter",
    ]

    # Draft & zero-stock fixtures must NEVER appear anywhere on homepage
    all_product_slugs: set[str] = set()
    for section in body["sections"]:
        for prod in section["products"]:
            all_product_slugs.add(prod["slug"])
            assert prod["available_stock"] > 0

    assert "draft-archive-shirt-hidden" not in all_product_slugs
    assert "sold-out-archive-tee" not in all_product_slugs
    assert len(all_product_slugs) > 0


def test_catalog_filtering_search_and_pdp_hides_draft(live_client: TestClient) -> None:
    cat = live_client.get("/api/v1/products?category=t-shirts")
    assert cat.status_code == 200
    cat_body = cat.json()
    assert cat_body["category"]["slug"] == "t-shirts"
    assert cat_body["meta"]["total_items"] >= 2
    assert all(p["slug"] != "sold-out-archive-tee" for p in cat_body["items"])

    search = live_client.get("/api/v1/products?q=selvedge")
    assert search.status_code == 200
    assert any(p["slug"] == "selvedge-straight-jean-raw-indigo" for p in search.json()["items"])

    draft_pdp = live_client.get("/api/v1/products/draft-archive-shirt-hidden")
    assert draft_pdp.status_code == 404

    pdp = live_client.get("/api/v1/products/cipher-heavyweight-boxy-tee-obsidian")
    assert pdp.status_code == 200
    pdp_body = pdp.json()
    assert len(pdp_body["variants"]) > 0
    assert len(pdp_body["images"]) > 0


def test_recently_viewed_guest_tracking_and_best_sellers_real_sales(
    live_client: TestClient,
) -> None:
    with SessionLocal() as db:
        product = db.scalar(select(Product).where(Product.slug == "nocturne-poplin-relaxed-shirt"))
        assert product is not None
        variant = db.scalar(select(ProductVariant).where(ProductVariant.product_id == product.id))
        assert variant is not None
        product_id = product.id
        variant_id = variant.id
        variant_sku = variant.sku

    order_id = None
    try:
        # Guest records recently viewed product
        rv_res = live_client.post(
            "/api/v1/recently-viewed",
            json={"product_id": str(product_id)},
        )
        assert rv_res.status_code == 204
        assert "mc_visitor_id" in live_client.cookies

        hp = live_client.get("/api/v1/storefront/homepage").json()
        rv_section = next(s for s in hp["sections"] if s["section_type"] == "recently_viewed")
        assert any(p["id"] == str(product_id) for p in rv_section["products"])

        # Create temporary real paid order -> verify Best Sellers ranks it
        with SessionLocal() as db:
            order = Order(
                order_number=f"MC-TEST-{uuid4().hex[:8].upper()}",
                guest_email="bestseller-test@example.com",
                currency="INR",
                status="confirmed",
                payment_status="paid",
                fulfillment_status="unfulfilled",
                subtotal_minor=349900,
                total_minor=349900,
                shipping_address_snapshot={"city": "Mumbai"},
                billing_address_snapshot={"city": "Mumbai"},
                placed_at=datetime.now(UTC),
                paid_at=datetime.now(UTC),
            )
            db.add(order)
            db.flush()
            order_id = order.id
            db.add(
                OrderItem(
                    order_id=order.id,
                    product_id=product_id,
                    variant_id=variant_id,
                    sku_snapshot=variant_sku,
                    product_name_snapshot="Nocturne Poplin Relaxed Shirt",
                    quantity=3,
                    unit_price_minor=349900,
                    line_total_minor=1049700,
                )
            )
            db.commit()

        hp2 = live_client.get("/api/v1/storefront/homepage").json()
        bs_section = next(s for s in hp2["sections"] if s["section_type"] == "best_sellers")
        assert len(bs_section["products"]) >= 1
        assert bs_section["products"][0]["id"] == str(product_id)
        assert bs_section["products"][0]["total_sold"] >= 3
    finally:
        with SessionLocal() as db:
            if order_id is not None:
                db.execute(delete(Order).where(Order.id == order_id))
            visitor = live_client.cookies.get("mc_visitor_id")
            if visitor:
                db.execute(
                    delete(RecentlyViewedProduct).where(
                        RecentlyViewedProduct.visitor_token == visitor
                    )
                )
            db.commit()


def test_guest_cart_wishlist_newsletter_contact_and_admin_section_toggle(
    live_client: TestClient,
) -> None:
    tag = uuid4().hex[:8]
    customer_email = f"mc-shop-{tag}@example.com"
    sub_email = f"mc-news-{tag}@example.com"
    contact_email = f"mc-contact-{tag}@example.com"

    with SessionLocal() as db:
        product = db.scalar(
            select(Product).where(Product.slug == "cipher-heavyweight-boxy-tee-obsidian")
        )
        assert product is not None
        variant = db.scalar(select(ProductVariant).where(ProductVariant.product_id == product.id))
        assert variant is not None
        product_id = product.id
        variant_id = variant.id

    try:
        # 1. Guest cart add/update/stock-clamp/remove
        add_res = live_client.post(
            "/api/v1/cart/items",
            json={"variant_id": str(variant_id), "quantity": 2},
        )
        assert add_res.status_code == 200
        cart = add_res.json()
        assert cart["item_count"] == 2
        item_id = cart["items"][0]["id"]

        upd = live_client.patch(f"/api/v1/cart/items/{item_id}", json={"quantity": 1})
        assert upd.status_code == 200
        assert upd.json()["item_count"] == 1

        over = live_client.patch(f"/api/v1/cart/items/{item_id}", json={"quantity": 20})
        assert over.status_code == 409

        # 2. Wishlist rejects anonymous
        assert live_client.get("/api/v1/wishlist").status_code == 401

        # 3. Newsletter subscribe + duplicate check
        ns1 = live_client.post(
            "/api/v1/newsletter/subscribe",
            json={"email": sub_email, "source": "homepage"},
        )
        assert ns1.status_code == 201
        assert ns1.json()["already_subscribed"] is False

        ns2 = live_client.post(
            "/api/v1/newsletter/subscribe",
            json={"email": sub_email.upper(), "source": "homepage"},
        )
        assert ns2.status_code == 201
        assert ns2.json()["already_subscribed"] is True

        # 4. Contact message persists
        cm = live_client.post(
            "/api/v1/contact",
            json={
                "name": "Test Customer",
                "email": contact_email,
                "subject": "Sizing Inquiry",
                "message": "Could you confirm the chest width for size L?",
            },
        )
        assert cm.status_code == 201

        # 5. Admin homepage control rejects anon & customer, succeeds for admin
        assert live_client.get("/api/v1/admin/homepage/sections").status_code == 401

        reg = live_client.post(
            "/api/v1/auth/register",
            json={
                "email": customer_email,
                "password": "CipherUser123",
                "first_name": "Arjun",
                "last_name": "Mehta",
            },
        )
        assert reg.status_code == 201
        assert reg.json()["merged_cart_items"] == 1

        # Authenticated wishlist toggle
        w1 = live_client.post("/api/v1/wishlist/toggle", json={"product_id": str(product_id)})
        assert w1.status_code == 200
        assert w1.json()["wishlisted"] is True
        assert w1.json()["count"] == 1

        w2 = live_client.post("/api/v1/wishlist/toggle", json={"product_id": str(product_id)})
        assert w2.status_code == 200
        assert w2.json()["wishlisted"] is False

        # Customer blocked from admin homepage endpoint
        assert live_client.get("/api/v1/admin/homepage/sections").status_code == 403

        # Grant admin role temporarily to verify admin toggle hides section live
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == customer_email))
            admin_role = db.scalar(select(Role).where(Role.slug == "admin"))
            assert user is not None and admin_role is not None
            db.add(UserRole(user_id=user.id, role_id=admin_role.id))
            db.commit()

        sections = live_client.get("/api/v1/admin/homepage/sections")
        assert sections.status_code == 200
        trending = next(s for s in sections.json() if s["section_key"] == "trending-products")
        toggled_off = live_client.patch(
            f"/api/v1/admin/homepage/sections/{trending['id']}",
            json={"is_active": False},
        )
        assert toggled_off.status_code == 200

        hp_after_hide = live_client.get("/api/v1/storefront/homepage").json()
        assert all(s["section_key"] != "trending-products" for s in hp_after_hide["sections"])

        # Restore section
        live_client.patch(
            f"/api/v1/admin/homepage/sections/{trending['id']}",
            json={"is_active": True},
        )
    finally:
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == customer_email))
            if user is not None:
                db.execute(delete(Cart).where(Cart.user_id == user.id))
                db.delete(user)
            guest_tok = live_client.cookies.get("mc_guest_cart")
            if guest_tok:
                db.execute(delete(Cart).where(Cart.guest_token == guest_tok))
            db.execute(delete(NewsletterSubscriber).where(NewsletterSubscriber.email == sub_email))
            db.execute(delete(ContactMessage).where(ContactMessage.email == contact_email))
            trending_row = db.scalar(
                select(HomepageSection).where(HomepageSection.section_key == "trending-products")
            )
            if trending_row is not None:
                trending_row.is_active = True
            db.commit()
