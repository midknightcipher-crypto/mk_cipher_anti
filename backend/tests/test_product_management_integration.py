"""End-to-end tests for Module 5 Product Management, PDP, Reviews, and Cloudinary adapter."""

from collections.abc import Generator
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.config import Settings
from app.core.exceptions import AppError
from app.db.session import SessionLocal
from app.integrations.cloudinary_client import CloudinaryClient, sign_cloudinary_params
from app.main import create_app
from app.models.auth import Role, User, UserRole
from app.models.catalog import Category, Color, Product, ProductVariant, Size
from app.models.content_ops import AdminActivityLog
from app.models.inventory import InventoryMovement
from app.models.media import MediaAsset
from app.models.orders import Order, OrderItem
from app.models.returns_reviews import Review


@pytest.fixture
def live_client() -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as client:
        yield client


def test_cloudinary_signature_validation_and_mocked_upload() -> None:
    sig = sign_cloudinary_params(
        {"folder": "midknight-cipher/products", "timestamp": "123456"}, "secret"
    )
    assert len(sig) == 40

    # Missing keys returns clean 503
    unconfigured = CloudinaryClient(
        Settings(cloudinary_cloud_name="", cloudinary_api_key="", cloudinary_api_secret="")
    )
    with pytest.raises(AppError) as exc:
        unconfigured.upload_image(content=b"fakejpeg", filename="a.jpg", content_type="image/jpeg")
    assert exc.value.code == "cloudinary_not_configured"
    assert exc.value.status_code == 503

    # Valid upload via MockTransport verifies request payload and response mapping
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        return httpx.Response(
            200,
            json={
                "public_id": "midknight-cipher/products/test/img1",
                "url": "http://res.cloudinary.com/demo/image/upload/v1/img1.jpg",
                "secure_url": "https://res.cloudinary.com/demo/image/upload/v1/img1.jpg",
                "resource_type": "image",
                "format": "jpg",
                "width": 900,
                "height": 1200,
                "bytes": 12345,
            },
        )

    configured = CloudinaryClient(
        Settings(
            cloudinary_cloud_name="demo-cloud",
            cloudinary_api_key="123456",
            cloudinary_api_secret="test-secret",
        ),
        transport=httpx.MockTransport(handler),
    )
    # Invalid mime rejected
    with pytest.raises(AppError) as bad_mime:
        configured.upload_image(content=b"pdf", filename="a.pdf", content_type="application/pdf")
    assert bad_mime.value.code == "invalid_image_type"

    res = configured.upload_image(
        content=b"\xff\xd8\xff\xe0test",
        filename="tee.jpg",
        content_type="image/jpeg",
        subfolder="products/test-tee",
    )
    assert "api.cloudinary.com/v1_1/demo-cloud/image/upload" in str(captured["url"])
    assert res.secure_url.startswith("https://res.cloudinary.com/")
    assert res.width == 900

    assert configured.destroy_image(res.public_id) is True


def test_admin_product_variant_archive_preserves_orders_and_review_flow(
    live_client: TestClient,
) -> None:
    tag = uuid4().hex[:8]
    email = f"mc-admin-{tag}@example.com"
    slug = f"test-cipher-shirt-{tag}"
    sku = f"MC-TST-{tag.upper()}-M"
    product_id = None
    order_id = None
    media_ids: list = []

    with SessionLocal() as db:
        cat = db.scalar(select(Category).where(Category.slug == "formal-shirts"))
        size = db.scalar(select(Size).where(Size.code == "M"))
        color = db.scalar(select(Color).where(Color.slug == "obsidian-black"))
        assert cat and size and color
        cat_id, size_id, color_id = str(cat.id), str(size.id), str(color.id)

    try:
        # Anonymous rejected
        assert live_client.get("/api/v1/admin/products").status_code == 401

        # Register customer -> blocked from admin
        reg = live_client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "AdminPassword123",
                "first_name": "Karan",
                "last_name": "Verma",
            },
        )
        assert reg.status_code == 201
        assert live_client.get("/api/v1/admin/products").status_code == 403

        # Promote to admin
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == email))
            admin_role = db.scalar(select(Role).where(Role.slug == "admin"))
            assert user and admin_role
            db.add(UserRole(user_id=user.id, role_id=admin_role.id))
            db.commit()

        # Media status reports honestly (unconfigured locally without keys)
        mstat = live_client.get("/api/v1/admin/media/status")
        assert mstat.status_code == 200
        assert mstat.json()["provider"] == "cloudinary"

        # Invalid compare-at price rejected
        bad = live_client.post(
            "/api/v1/admin/products",
            json={
                "name": "Bad Price Shirt",
                "slug": f"bad-{tag}",
                "category_id": cat_id,
                "base_price_minor": 300000,
                "compare_at_price_minor": 200000,
            },
        )
        assert bad.status_code == 400

        # Create product
        created = live_client.post(
            "/api/v1/admin/products",
            json={
                "name": "Test Cipher Tailored Shirt",
                "slug": slug,
                "category_id": cat_id,
                "sku_prefix": f"MC-TST-{tag[:4].upper()}",
                "base_price_minor": 299900,
                "compare_at_price_minor": 399900,
                "status": "active",
                "is_featured": True,
                "fabric_composition": "100% Egyptian Cotton",
                "seo_title": "Test Shirt SEO",
            },
        )
        assert created.status_code == 201
        product_id = created.json()["id"]

        # Add variant with initial stock
        v_res = live_client.post(
            f"/api/v1/admin/products/{product_id}/variants",
            json={
                "size_id": size_id,
                "color_id": color_id,
                "sku": sku,
                "quantity_on_hand": 10,
            },
        )
        assert v_res.status_code == 201
        variant_id = v_res.json()["variants"][0]["id"]

        # Duplicate SKU rejected
        dup_sku = live_client.post(
            f"/api/v1/admin/products/{product_id}/variants",
            json={
                "size_id": size_id,
                "color_id": color_id,
                "sku": sku,
                "quantity_on_hand": 5,
            },
        )
        assert dup_sku.status_code == 409

        # Adjust stock -> records InventoryMovement audit log
        adj = live_client.patch(
            f"/api/v1/admin/products/{product_id}/variants/{variant_id}",
            json={"quantity_on_hand": 15, "stock_reason": "Restock batch"},
        )
        assert adj.status_code == 200
        assert adj.json()["variants"][0]["available_stock"] == 15

        with SessionLocal() as db:
            moves = list(
                db.scalars(
                    select(InventoryMovement).where(InventoryMovement.variant_id == variant_id)
                ).all()
            )
            assert len(moves) == 2

        # Customer PDP shows discount_percent, parent_category, fabric, variant SKU
        pdp = live_client.get(f"/api/v1/products/{slug}")
        assert pdp.status_code == 200
        pdp_body = pdp.json()
        assert pdp_body["discount_percent"] == 25
        assert pdp_body["parent_category"]["slug"] == "shirts"
        assert pdp_body["variants"][0]["sku"] == sku

        # Submit review -> pending -> duplicate 409 -> admin approves -> public count = 1
        rev = live_client.post(
            f"/api/v1/products/{slug}/reviews",
            json={
                "rating": 5,
                "title": "Sharp tailoring",
                "body": "Heavy poplin fabric with an immaculate collar structure.",
            },
        )
        assert rev.status_code == 201
        review_id = rev.json()["items"][0]["id"]
        assert rev.json()["items"][0]["status"] == "pending"

        dup_rev = live_client.post(
            f"/api/v1/products/{slug}/reviews",
            json={"rating": 4, "body": "Trying to submit a duplicate review."},
        )
        assert dup_rev.status_code == 409

        mod = live_client.patch(
            f"/api/v1/admin/reviews/{review_id}",
            json={"status": "approved"},
        )
        assert mod.status_code == 200
        pub_revs = live_client.get(f"/api/v1/products/{slug}/reviews")
        assert pub_revs.json()["summary"]["total_reviews"] == 1
        assert pub_revs.json()["summary"]["average_rating"] == 5.0

        # Attach historical order referencing product & variant
        with SessionLocal() as db:
            order = Order(
                order_number=f"MC-HIS-{tag.upper()}",
                guest_email="history@example.com",
                currency="INR",
                status="delivered",
                payment_status="paid",
                fulfillment_status="delivered",
                subtotal_minor=299900,
                total_minor=299900,
                shipping_address_snapshot={"city": "Delhi"},
                billing_address_snapshot={"city": "Delhi"},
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
                    sku_snapshot=sku,
                    product_name_snapshot="Test Cipher Tailored Shirt",
                    quantity=1,
                    unit_price_minor=299900,
                    line_total_minor=299900,
                )
            )
            db.commit()

        # Archive product -> hidden from storefront PDP, order item INTACT
        arch = live_client.delete(f"/api/v1/admin/products/{product_id}")
        assert arch.status_code == 200
        assert arch.json()["status"] == "archived"
        assert live_client.get(f"/api/v1/products/{slug}").status_code == 404

        with SessionLocal() as db:
            oi = db.scalar(select(OrderItem).where(OrderItem.order_id == order_id))
            assert oi is not None
            assert str(oi.product_id) == product_id
            assert oi.sku_snapshot == sku
    finally:
        with SessionLocal() as db:
            if order_id is not None:
                db.execute(delete(Order).where(Order.id == order_id))
            if product_id is not None:
                db.execute(delete(Review).where(Review.product_id == product_id))
                var_ids = list(
                    db.scalars(
                        select(ProductVariant.id).where(ProductVariant.product_id == product_id)
                    ).all()
                )
                if var_ids:
                    db.execute(
                        delete(InventoryMovement).where(InventoryMovement.variant_id.in_(var_ids))
                    )
                db.execute(delete(Product).where(Product.id == product_id))
            for mid in media_ids:
                db.execute(delete(MediaAsset).where(MediaAsset.id == mid))
            user = db.scalar(select(User).where(User.email == email))
            if user is not None:
                db.execute(
                    delete(AdminActivityLog).where(AdminActivityLog.actor_user_id == user.id)
                )
                db.delete(user)
            db.commit()
