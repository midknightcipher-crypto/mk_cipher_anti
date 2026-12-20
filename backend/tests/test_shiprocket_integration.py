"""Integration & reliability tests for Module 10 Shiprocket Shipping Integration."""

import json
from collections.abc import Generator
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.db.session import SessionLocal
from app.integrations.shiprocket_client import (
    ShiprocketClient,
    clear_shiprocket_token_cache,
    verify_shiprocket_webhook_token,
)
from app.main import create_app
from app.models.auth import Role, User, UserRole
from app.models.catalog import Inventory, Product, ProductVariant
from app.models.content_ops import AdminActivityLog
from app.models.inventory import InventoryMovement
from app.models.orders import (
    Order,
    ReturnRequest,
    Shipment,
    ShipmentTrackingEvent,
    ShipmentWebhookEvent,
)
from app.models.shopping import Cart
from app.schemas.shipping import (
    AssignAwbRequest,
    CancelShipmentRequest,
    CreateReturnShipmentRequest,
    CreateShipmentRequest,
    FailedDeliveryNoteRequest,
)
from app.services.shipping_service import ShippingService

TEST_EMAIL = "api-user@midknightcipher.test"
TEST_PASS = "super-secret-sr-password"
TEST_WEBHOOK_TOKEN = "sr-wh-token-987654"


def _sample_address() -> dict[str, str]:
    return {
        "recipient_name": "Dev Kapoor",
        "phone": "9876543210",
        "line1": "88 MG Road",
        "city": "Bengaluru",
        "state": "Karnataka",
        "postal_code": "560001",
        "country_code": "IN",
    }


@pytest.fixture
def sr_app() -> Generator[tuple[TestClient, Settings], None, None]:
    clear_shiprocket_token_cache()
    settings = Settings(
        shiprocket_email=TEST_EMAIL,
        shiprocket_password=TEST_PASS,
        shiprocket_webhook_token=TEST_WEBHOOK_TOKEN,
        shiprocket_pickup_location="Primary",
        shiprocket_pickup_postcode="400001",
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as client:
        yield client, settings
    app.dependency_overrides.clear()
    clear_shiprocket_token_cache()


def test_shiprocket_auth_cache_retry_and_webhook_guard() -> None:
    clear_shiprocket_token_cache()
    assert verify_shiprocket_webhook_token(TEST_WEBHOOK_TOKEN, TEST_WEBHOOK_TOKEN)
    assert not verify_shiprocket_webhook_token("wrong", TEST_WEBHOOK_TOKEN)
    assert not verify_shiprocket_webhook_token(None, TEST_WEBHOOK_TOKEN)

    unconfigured = ShiprocketClient(Settings(shiprocket_email="", shiprocket_password=""))
    with pytest.raises(AppError) as exc:
        unconfigured.get_token()
    assert exc.value.code == "shiprocket_not_configured"
    assert exc.value.status_code == 503

    calls = {"login": 0, "serviceability": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/auth/login"):
            calls["login"] += 1
            return httpx.Response(200, json={"token": f"tok-{calls['login']}"})
        if "/courier/serviceability/" in request.url.path:
            calls["serviceability"] += 1
            # Simulate expired token on 1st call, transient 503 on 2nd, success on 3rd
            if calls["serviceability"] == 1:
                return httpx.Response(401, json={"message": "Token expired"})
            if calls["serviceability"] == 2:
                return httpx.Response(503, json={"message": "Temporary outage"})
            return httpx.Response(
                200,
                json={
                    "data": {
                        "available_courier_companies": [
                            {
                                "courier_company_id": 10,
                                "courier_name": "Delhivery Air",
                                "rate": 89.5,
                                "cod": 1,
                                "estimated_delivery_days": "3",
                                "etd": "2026-12-25",
                            }
                        ]
                    }
                },
            )
        return httpx.Response(404)

    settings = Settings(shiprocket_email=TEST_EMAIL, shiprocket_password=TEST_PASS)
    client = ShiprocketClient(settings, transport=httpx.MockTransport(handler), max_retries=2)
    couriers = client.check_serviceability(delivery_postcode="560001", weight_kg=0.5, cod=True)
    assert len(couriers) == 1
    assert couriers[0].courier_name == "Delhivery Air"
    assert couriers[0].rate_minor == 8950
    assert calls["login"] == 2  # initial + refresh on 401
    assert calls["serviceability"] == 3  # 401 + 503 retry + 200
    clear_shiprocket_token_cache()


def test_public_shipping_config_and_fallback_serviceability(
    sr_app: tuple[TestClient, Settings],
) -> None:
    client, _ = sr_app
    cfg = client.get("/api/v1/shipping/config")
    assert cfg.status_code == 200
    raw = json.dumps(cfg.json())
    assert TEST_EMAIL not in raw
    assert TEST_PASS not in raw
    assert TEST_WEBHOOK_TOKEN not in raw
    assert cfg.json()["configured"] is True
    assert cfg.json()["webhook_configured"] is True

    # Invalid pincode rejected cleanly
    bad = client.get("/api/v1/shipping/serviceability?postal_code=000123")
    assert bad.status_code == 200
    assert bad.json()["serviceable"] is False

    # Unconfigured serviceability honestly uses standard_rules fallback
    fallback_svc = ShippingService(Settings(shiprocket_email="", shiprocket_password=""))
    fb = fallback_svc.check_courier_serviceability(delivery_postcode="400001")
    assert fb.serviceable is True
    assert fb.source == "standard_rules"


def test_full_shiprocket_lifecycle_webhooks_ndr_cancel_and_return(
    sr_app: tuple[TestClient, Settings],
) -> None:
    client, settings = sr_app
    tag = uuid4().hex[:8]
    customer_email = f"mc-m10-cust-{tag}@example.com"
    admin_email = f"mc-m10-admin-{tag}@example.com"
    created_order_ids: list[UUID] = []
    created_event_ids: list[str] = []
    variant_reserved_before: dict[UUID, int] = {}

    awb_code = f"AWB{tag.upper()}"
    sr_order_id = 910001
    sr_shipment_id = 810001
    sr_return_order_id = 920001
    sr_return_shipment_id = 820001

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

    def mock_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/auth/login"):
            return httpx.Response(200, json={"token": "mock-sr-jwt"})
        if path.endswith("/orders/create/adhoc"):
            return httpx.Response(
                200,
                json={
                    "order_id": sr_order_id,
                    "shipment_id": sr_shipment_id,
                    "status": "NEW",
                },
            )
        if path.endswith("/courier/assign/awb"):
            return httpx.Response(
                200,
                json={
                    "awb_assign_status": 1,
                    "response": {
                        "data": {
                            "awb_code": awb_code,
                            "courier_company_id": 42,
                            "courier_name": "BlueDart Surface",
                            "pickup_scheduled_date": "2026-12-21",
                        }
                    },
                },
            )
        if path.endswith("/courier/generate/label"):
            return httpx.Response(
                200,
                json={"label_url": f"https://shiprocket.co/labels/{sr_shipment_id}.pdf"},
            )
        if path.endswith("/courier/generate/pickup"):
            return httpx.Response(
                200,
                json={"response": {"pickup_scheduled_date": "2026-12-21 15:00:00"}},
            )
        if path.endswith("/orders/create/return"):
            return httpx.Response(
                200,
                json={
                    "order_id": sr_return_order_id,
                    "shipment_id": sr_return_shipment_id,
                    "status": "RETURN INITIATED",
                },
            )
        if path.endswith("/orders/cancel") or path.endswith("/orders/cancel/shipment/awbs"):
            return httpx.Response(200, json={"message": "Cancellation processed"})
        return httpx.Response(404)

    mock_client = ShiprocketClient(settings, transport=httpx.MockTransport(mock_handler))
    svc = ShippingService(settings, client=mock_client)

    try:
        # 1. Register customer & place COD order (status=confirmed)
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": customer_email,
                "password": "CipherUser123",
                "first_name": "Dev",
                "last_name": "Kapoor",
            },
        )
        assert reg.status_code == 201
        client.post("/api/v1/cart/items", json={"variant_id": str(tee_var_id), "quantity": 1})
        order_resp = client.post(
            "/api/v1/checkout/orders",
            json={
                "contact_email": customer_email,
                "shipping_address": _sample_address(),
                "use_shipping_as_billing": True,
                "payment_method": "cod",
            },
        )
        assert order_resp.status_code == 201
        order_id = UUID(order_resp.json()["id"])
        order_number = order_resp.json()["order_number"]
        created_order_ids.append(order_id)

        # Customer MUST get 403 on admin shipment routes
        assert client.get("/api/v1/admin/shipments").status_code == 403

        # 2. Create admin user with super_admin role
        client.post("/api/v1/auth/logout")
        client.post(
            "/api/v1/auth/register",
            json={
                "email": admin_email,
                "password": "CipherAdmin123",
                "first_name": "Ops",
                "last_name": "Ship",
            },
        )
        with SessionLocal() as db:
            admin_u = db.scalar(select(User).where(User.email == admin_email))
            sa_role = db.scalar(select(Role).where(Role.slug == "super_admin"))
            assert admin_u is not None and sa_role is not None
            db.add(UserRole(user_id=admin_u.id, role_id=sa_role.id))
            db.commit()
            admin_id = admin_u.id

        # 3. Create forward shipment & verify duplicate prevention
        with SessionLocal() as db:
            sh = svc.create_shipment(
                db,
                CreateShipmentRequest(order_number=order_number, weight_grams=600),
                actor_id=admin_id,
            )
            shipment_id = sh.id
            assert sh.shiprocket_order_id == str(sr_order_id)
            assert sh.shiprocket_shipment_id == str(sr_shipment_id)

            with pytest.raises(AppError) as dup_exc:
                svc.create_shipment(
                    db, CreateShipmentRequest(order_number=order_number), actor_id=admin_id
                )
            assert dup_exc.value.code == "shipment_already_exists"
            assert dup_exc.value.status_code == 409

            # 4. Assign AWB, prevent double AWB, generate label, request pickup
            sh = svc.assign_awb(db, shipment_id, AssignAwbRequest(courier_id=42), actor_id=admin_id)
            assert sh.awb_code == awb_code
            assert sh.courier_name == "BlueDart Surface"
            assert sh.status == "ready_to_ship"

            with pytest.raises(AppError) as awb_dup:
                svc.assign_awb(db, shipment_id, AssignAwbRequest(), actor_id=admin_id)
            assert awb_dup.value.code == "awb_already_assigned"

            sh = svc.generate_label(db, shipment_id, actor_id=admin_id)
            assert sh.label_url == f"https://shiprocket.co/labels/{sr_shipment_id}.pdf"
            assert sh.status == "label_generated"

            sh = svc.request_pickup(db, shipment_id, actor_id=admin_id)
            assert sh.pickup_scheduled_date == "2026-12-21 15:00:00"

            # 5. Record failed delivery (NDR) without falsely marking delivered
            sh = svc.record_failed_delivery_note(
                db,
                shipment_id,
                FailedDeliveryNoteRequest(reason="Customer unavailable", location="Bengaluru Hub"),
                actor_id=admin_id,
            )
            assert sh.ndr_reason == "Customer unavailable"
            assert sh.status != "delivered"

        # 6. Invalid webhook token MUST fail 401
        bad_wh = client.post(
            "/api/v1/webhooks/shiprocket",
            json={"awb": awb_code, "current_status": "In Transit"},
            headers={"x-api-key": "wrong-token"},
        )
        assert bad_wh.status_code == 401

        # 7. Valid In Transit webhook updates shipment & order -> shipped
        evt1_id = f"sr-evt-transit-{tag}"
        created_event_ids.append(evt1_id)
        wh1 = client.post(
            "/api/v1/webhooks/shiprocket",
            json={
                "event_id": evt1_id,
                "awb": awb_code,
                "sr_order_id": sr_order_id,
                "courier_name": "BlueDart Surface",
                "current_status": "In Transit",
                "scans": [
                    {
                        "date": "2026-12-21 18:00:00",
                        "status": "In Transit",
                        "activity": "Dispatched from Mumbai hub",
                        "location": "Mumbai",
                    }
                ],
            },
            headers={"x-api-key": TEST_WEBHOOK_TOKEN},
        )
        assert wh1.status_code == 200
        assert wh1.json()["duplicate"] is False
        assert wh1.json()["processing_status"] == "processed"

        # 8. Duplicate webhook returns duplicate=True cleanly
        wh1_dup = client.post(
            "/api/v1/webhooks/shiprocket",
            json={"event_id": evt1_id, "awb": awb_code, "current_status": "In Transit"},
            headers={"x-api-key": TEST_WEBHOOK_TOKEN},
        )
        assert wh1_dup.status_code == 200
        assert wh1_dup.json()["duplicate"] is True

        # 9. Customer tracking endpoint shows courier, AWB, timeline
        client.post(
            "/api/v1/auth/login", json={"email": customer_email, "password": "CipherUser123"}
        )
        track = client.get(f"/api/v1/orders/{order_number}/tracking")
        assert track.status_code == 200
        tb = track.json()
        assert tb["order_status"] == "shipped"
        assert tb["has_shipment"] is True
        assert tb["shipments"][0]["awb_code"] == awb_code
        assert tb["shipments"][0]["courier_name"] == "BlueDart Surface"
        assert len(tb["shipments"][0]["tracking_events"]) >= 4

        # 10. Verified Delivered webhook marks shipment & order delivered
        evt2_id = f"sr-evt-deliv-{tag}"
        created_event_ids.append(evt2_id)
        wh2 = client.post(
            "/api/v1/webhooks/shiprocket",
            json={
                "event_id": evt2_id,
                "awb": awb_code,
                "current_status": "Delivered",
                "scans": [
                    {
                        "date": "2026-12-23 11:30:00",
                        "status": "Delivered",
                        "activity": "Handed over to recipient",
                        "location": "Bengaluru",
                    }
                ],
            },
            headers={"x-api-key": TEST_WEBHOOK_TOKEN},
        )
        assert wh2.status_code == 200
        assert client.get(f"/api/v1/orders/{order_number}/tracking").json()["order_status"] == (
            "delivered"
        )

        # 11. Return shipment created for delivered order & duplicate prevented; then cancel
        with SessionLocal() as db:
            ret = svc.create_return_shipment(
                db,
                CreateReturnShipmentRequest(order_number=order_number, reason="Size too large"),
                actor_id=admin_id,
            )
            assert ret.direction == "return"
            assert ret.shiprocket_order_id == str(sr_return_order_id)

            with pytest.raises(AppError) as ret_dup:
                svc.create_return_shipment(
                    db,
                    CreateReturnShipmentRequest(order_number=order_number, reason="Duplicate"),
                    actor_id=admin_id,
                )
            assert ret_dup.value.code == "return_shipment_already_exists"

            cancelled = svc.cancel_shipment(
                db, ret.id, CancelShipmentRequest(reason="Customer kept item"), actor_id=admin_id
            )
            assert cancelled.status == "cancelled"

        # 12. Admin list & webhook event audit
        client.post("/api/v1/auth/login", json={"email": admin_email, "password": "CipherAdmin123"})
        al = client.get(f"/api/v1/admin/shipments?order_number={order_number}")
        assert al.status_code == 200
        assert len(al.json()["items"]) == 2
        evl = client.get("/api/v1/admin/shipments/events")
        assert evl.status_code == 200
        assert any(e["external_event_id"] == evt2_id for e in evl.json()["items"])
    finally:
        with SessionLocal() as db:
            if created_event_ids:
                db.execute(
                    delete(ShipmentWebhookEvent).where(
                        ShipmentWebhookEvent.external_event_id.in_(created_event_ids)
                    )
                )
            if created_order_ids:
                sh_ids = list(
                    db.scalars(
                        select(Shipment.id).where(Shipment.order_id.in_(created_order_ids))
                    ).all()
                )
                if sh_ids:
                    db.execute(
                        delete(ShipmentTrackingEvent).where(
                            ShipmentTrackingEvent.shipment_id.in_(sh_ids)
                        )
                    )
                    db.execute(
                        delete(AdminActivityLog).where(
                            AdminActivityLog.entity_type == "shipment",
                            AdminActivityLog.entity_id.in_(sh_ids),
                        )
                    )
                db.execute(
                    delete(ReturnRequest).where(ReturnRequest.order_id.in_(created_order_ids))
                )
                db.execute(delete(Shipment).where(Shipment.order_id.in_(created_order_ids)))
                db.execute(
                    delete(InventoryMovement).where(
                        InventoryMovement.reference_id.in_(created_order_ids)
                    )
                )
                db.execute(delete(Order).where(Order.id.in_(created_order_ids)))
            for vid, reserved in variant_reserved_before.items():
                inv = db.scalar(select(Inventory).where(Inventory.variant_id == vid))
                if inv is not None:
                    inv.quantity_reserved = reserved
            for email in (customer_email, admin_email):
                u = db.scalar(select(User).where(User.email == email))
                if u is not None:
                    db.execute(delete(Cart).where(Cart.user_id == u.id))
                    db.delete(u)
            db.commit()
