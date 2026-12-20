"""Integration & security tests for Module 9 Stripe Payment Integration."""

import json
import time
from collections.abc import Generator
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.db.session import SessionLocal
from app.integrations.stripe_client import (
    StripeClient,
    compute_stripe_signature,
    verify_stripe_webhook_signature,
)
from app.main import create_app
from app.models.auth import Role, User, UserRole
from app.models.catalog import Inventory, Product, ProductVariant
from app.models.content_ops import AdminActivityLog
from app.models.inventory import InventoryMovement
from app.models.orders import Order, Payment, PaymentEvent
from app.models.returns_reviews import Refund
from app.models.shopping import Cart
from app.schemas.payment import CreateStripePaymentRequest, RefundCreateRequest
from app.services.payment_service import PaymentService

TEST_SECRET_KEY = "sk_test_mock_key_do_not_use_in_prod"
TEST_WEBHOOK_SECRET = "whsec_test_mock_secret_12345"


def _signed_headers(raw_body: bytes, secret: str = TEST_WEBHOOK_SECRET) -> dict[str, str]:
    ts = int(time.time())
    sig = compute_stripe_signature(raw_body, secret, ts)
    return {
        "Content-Type": "application/json",
        "Stripe-Signature": f"t={ts},v1={sig}",
    }


def _sample_address() -> dict[str, str]:
    return {
        "recipient_name": "Kabir Verma",
        "phone": "9876543210",
        "line1": "21 Linking Road",
        "city": "Mumbai",
        "state": "Maharashtra",
        "postal_code": "400050",
        "country_code": "IN",
    }


@pytest.fixture
def stripe_client_app() -> Generator[tuple[TestClient, Settings], None, None]:
    settings = Settings(
        stripe_secret_key=TEST_SECRET_KEY,
        stripe_webhook_secret=TEST_WEBHOOK_SECRET,
        stripe_inr_enabled=True,
        frontend_url="http://localhost:3000",
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as client:
        yield client, settings
    app.dependency_overrides.clear()


def test_stripe_signature_verifier_and_client_guards() -> None:
    payload = b'{"id":"evt_1","type":"payment_intent.succeeded"}'
    now = 1700000000
    good_sig = compute_stripe_signature(payload, TEST_WEBHOOK_SECRET, now)
    header = f"t={now},v1={good_sig}"

    assert verify_stripe_webhook_signature(payload, header, TEST_WEBHOOK_SECRET, now_timestamp=now)
    # Tampered payload fails
    assert not verify_stripe_webhook_signature(
        payload + b" ", header, TEST_WEBHOOK_SECRET, now_timestamp=now
    )
    # Wrong secret fails
    assert not verify_stripe_webhook_signature(payload, header, "whsec_wrong", now_timestamp=now)
    # Expired timestamp fails
    assert not verify_stripe_webhook_signature(
        payload, header, TEST_WEBHOOK_SECRET, tolerance_seconds=300, now_timestamp=now + 600
    )
    # Missing/malformed header fails
    assert not verify_stripe_webhook_signature(
        payload, "garbage", TEST_WEBHOOK_SECRET, now_timestamp=now
    )

    # Unconfigured client returns 503
    unconfigured = StripeClient(Settings(stripe_secret_key=""))
    with pytest.raises(AppError) as exc_unconf:
        unconfigured.create_checkout_session(
            order_id="1",
            order_number="MC-1",
            payment_id="2",
            amount_minor=10000,
            currency="INR",
            customer_email="a@example.com",
            success_url="http://localhost/ok",
            cancel_url="http://localhost/cancel",
            description="Test",
            idempotency_key="idem-1",
        )
    assert exc_unconf.value.code == "stripe_not_configured"
    assert exc_unconf.value.status_code == 503

    # INR disabled rejects INR cleanly
    no_inr = StripeClient(Settings(stripe_secret_key=TEST_SECRET_KEY, stripe_inr_enabled=False))
    with pytest.raises(AppError) as exc_inr:
        no_inr.create_payment_intent(
            order_id="1",
            order_number="MC-1",
            payment_id="2",
            amount_minor=10000,
            currency="INR",
            receipt_email="a@example.com",
            idempotency_key="idem-2",
        )
    assert exc_inr.value.code == "currency_not_enabled"
    assert exc_inr.value.status_code == 400


def test_public_payment_config_never_exposes_secrets(
    stripe_client_app: tuple[TestClient, Settings],
) -> None:
    client, _ = stripe_client_app
    resp = client.get("/api/v1/payments/config")
    assert resp.status_code == 200
    body = resp.json()
    raw = json.dumps(body)
    assert TEST_SECRET_KEY not in raw
    assert TEST_WEBHOOK_SECRET not in raw
    assert body["configured"] is True
    assert body["webhook_configured"] is True
    assert body["mode"] == "test"
    assert body["inr_enabled"] is True


def test_full_stripe_lifecycle_webhooks_idempotency_and_refunds(
    stripe_client_app: tuple[TestClient, Settings],
) -> None:
    client, settings = stripe_client_app
    tag = uuid4().hex[:8]
    customer_email = f"mc-m9-cust-{tag}@example.com"
    admin_email = f"mc-m9-admin-{tag}@example.com"
    created_order_ids: list[UUID] = []
    created_event_ids: list[str] = []
    variant_before: dict[UUID, tuple[int, int]] = {}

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
        on_hand_before = inv.quantity_on_hand
        reserved_before = inv.quantity_reserved
        variant_before[tee_var_id] = (on_hand_before, reserved_before)

    session_counter = {"n": 0}
    refund_counter = {"n": 0}

    def mock_stripe_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("Authorization") == f"Bearer {TEST_SECRET_KEY}"
        assert request.url.host == "api.stripe.com"
        if request.url.path == "/v1/checkout/sessions" and request.method == "POST":
            session_counter["n"] += 1
            assert request.headers.get("Idempotency-Key")
            sid = f"cs_test_{tag}_{session_counter['n']}"
            return httpx.Response(
                200,
                json={
                    "id": sid,
                    "url": f"https://checkout.stripe.com/c/pay/{sid}",
                    "payment_intent": f"pi_test_{tag}_{session_counter['n']}",
                    "payment_status": "unpaid",
                    "status": "open",
                    "amount_total": expected_total,
                    "currency": "inr",
                    "metadata": {},
                },
            )
        if request.url.path == "/v1/refunds" and request.method == "POST":
            refund_counter["n"] += 1
            assert request.headers.get("Idempotency-Key")
            rid = f"re_test_{tag}_{refund_counter['n']}"
            return httpx.Response(
                200,
                json={
                    "id": rid,
                    "status": "succeeded",
                    "amount": 50000 if refund_counter["n"] == 1 else expected_total - 50000,
                    "currency": "inr",
                    "payment_intent": f"pi_test_{tag}_2",
                },
            )
        return httpx.Response(404, json={"error": {"message": "unexpected mock route"}})

    mock_stripe = StripeClient(settings, transport=httpx.MockTransport(mock_stripe_handler))
    pay_service = PaymentService(settings, stripe_client=mock_stripe)

    try:
        # 1. Register customer & place order (pending_payment, reserved stock +1)
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": customer_email,
                "password": "CipherUser123",
                "first_name": "Kabir",
                "last_name": "Verma",
            },
        )
        assert reg.status_code == 201
        add = client.post("/api/v1/cart/items", json={"variant_id": str(tee_var_id), "quantity": 1})
        assert add.status_code == 200
        order_resp = client.post(
            "/api/v1/checkout/orders",
            json={
                "contact_email": customer_email,
                "shipping_address": _sample_address(),
                "use_shipping_as_billing": True,
                "payment_method": "stripe",
            },
        )
        assert order_resp.status_code == 201
        order_data = order_resp.json()
        order_id = UUID(order_data["id"])
        order_number = order_data["order_number"]
        expected_total = order_data["total_minor"]
        created_order_ids.append(order_id)
        assert order_data["status"] == "pending_payment"
        assert order_data["payment_status"] == "pending"

        # 2. Create Stripe Checkout Session & verify reuse on duplicate call
        with SessionLocal() as db:
            cust_user = db.scalar(select(User).where(User.email == customer_email))
            assert cust_user is not None
            s1 = pay_service.create_stripe_payment(
                db,
                CreateStripePaymentRequest(order_number=order_number, flow="checkout_session"),
                user=cust_user,
                guest_token=None,
            )
            assert s1.checkout_session_id == f"cs_test_{tag}_1"
            assert s1.reused is False
            assert s1.amount_minor == expected_total

            s1_reuse = pay_service.create_stripe_payment(
                db,
                CreateStripePaymentRequest(order_number=order_number, flow="checkout_session"),
                user=cust_user,
                guest_token=None,
            )
            assert s1_reuse.reused is True
            assert s1_reuse.checkout_session_id == s1.checkout_session_id
            assert session_counter["n"] == 1

        # 3. Invalid webhook signature MUST fail 400
        bad_raw = json.dumps(
            {
                "id": f"evt_bad_{tag}",
                "type": "checkout.session.completed",
                "data": {"object": {}},
            }
        ).encode()
        bad_wh = client.post(
            "/api/v1/webhooks/stripe",
            content=bad_raw,
            headers={"Content-Type": "application/json", "Stripe-Signature": "t=1,v1=deadbeef"},
        )
        assert bad_wh.status_code == 400

        # 4. Amount mismatch webhook MUST NOT mark order paid
        mismatch_id = f"evt_mismatch_{tag}"
        created_event_ids.append(mismatch_id)
        mismatch_raw = json.dumps(
            {
                "id": mismatch_id,
                "type": "checkout.session.completed",
                "data": {
                    "object": {
                        "id": s1.checkout_session_id,
                        "object": "checkout.session",
                        "payment_intent": f"pi_test_{tag}_1",
                        "payment_status": "paid",
                        "amount_total": 100,  # Wrong amount!
                        "currency": "inr",
                        "metadata": {"order_id": str(order_id), "payment_id": str(s1.payment_id)},
                    }
                },
            }
        ).encode()
        mm = client.post(
            "/api/v1/webhooks/stripe",
            content=mismatch_raw,
            headers=_signed_headers(mismatch_raw),
        )
        assert mm.status_code == 200
        assert mm.json()["processing_status"] == "failed"

        # 5. Failed payment webhook keeps order pending_payment & payment_status='failed'
        fail_evt_id = f"evt_fail_{tag}"
        created_event_ids.append(fail_evt_id)
        fail_raw = json.dumps(
            {
                "id": fail_evt_id,
                "type": "payment_intent.payment_failed",
                "data": {
                    "object": {
                        "id": f"pi_test_{tag}_1",
                        "object": "payment_intent",
                        "last_payment_error": {
                            "code": "card_declined",
                            "message": "Your card was declined.",
                        },
                        "metadata": {"order_id": str(order_id), "payment_id": str(s1.payment_id)},
                    }
                },
            }
        ).encode()
        fw = client.post(
            "/api/v1/webhooks/stripe", content=fail_raw, headers=_signed_headers(fail_raw)
        )
        assert fw.status_code == 200
        assert fw.json()["processing_status"] == "processed"

        after_fail = client.get(f"/api/v1/orders/{order_number}").json()
        assert after_fail["status"] == "pending_payment"
        assert after_fail["payment_status"] == "failed"

        # 6. Retry creates a SECOND payment attempt preserving failed attempt in DB
        with SessionLocal() as db:
            cust_user = db.scalar(select(User).where(User.email == customer_email))
            s2 = pay_service.create_stripe_payment(
                db,
                CreateStripePaymentRequest(order_number=order_number, flow="checkout_session"),
                user=cust_user,
                guest_token=None,
            )
            assert s2.payment_id != s1.payment_id
            assert s2.checkout_session_id == f"cs_test_{tag}_2"

        # 7. Cancel checkout return marks attempt 2 cancelled while keeping order retryable
        cancelled_ret = client.post(
            f"/api/v1/payments/orders/{order_number}/cancel-checkout",
            json={"session_id": s2.checkout_session_id, "reason": "User backed out"},
        )
        assert cancelled_ret.status_code == 200
        assert cancelled_ret.json()["status"] == "pending_payment"
        assert any(p["status"] == "cancelled" for p in cancelled_ret.json()["payments"])

        # 8. Pending processing event keeps order pending_payment
        proc_evt_id = f"evt_proc_{tag}"
        created_event_ids.append(proc_evt_id)
        proc_raw = json.dumps(
            {
                "id": proc_evt_id,
                "type": "payment_intent.processing",
                "data": {
                    "object": {
                        "id": f"pi_test_{tag}_2",
                        "object": "payment_intent",
                        "metadata": {"order_id": str(order_id), "payment_id": str(s2.payment_id)},
                    }
                },
            }
        ).encode()
        pw = client.post(
            "/api/v1/webhooks/stripe", content=proc_raw, headers=_signed_headers(proc_raw)
        )
        assert pw.status_code == 200

        # 9. Verify success webhook commits payment, order, and inventory ONCE & strips card fields
        ok_evt_id = f"evt_ok_{tag}"
        created_event_ids.append(ok_evt_id)
        ok_raw = json.dumps(
            {
                "id": ok_evt_id,
                "type": "checkout.session.completed",
                "data": {
                    "object": {
                        "id": s2.checkout_session_id,
                        "object": "checkout.session",
                        "payment_intent": f"pi_test_{tag}_2",
                        "payment_status": "paid",
                        "amount_total": expected_total,
                        "currency": "inr",
                        "card_number": "4242424242424242",  # MUST be stripped!
                        "cvc": "424",  # MUST be stripped!
                        "metadata": {"order_id": str(order_id), "payment_id": str(s2.payment_id)},
                    }
                },
            }
        ).encode()
        okw = client.post(
            "/api/v1/webhooks/stripe", content=ok_raw, headers=_signed_headers(ok_raw)
        )
        assert okw.status_code == 200
        assert okw.json()["duplicate"] is False
        assert okw.json()["processing_status"] == "processed"

        # 10. Duplicate webhook replay MUST return duplicate=True and NOT double-deduct stock
        dup = client.post(
            "/api/v1/webhooks/stripe", content=ok_raw, headers=_signed_headers(ok_raw)
        )
        assert dup.status_code == 200
        assert dup.json()["duplicate"] is True

        with SessionLocal() as db:
            inv_after = db.scalar(select(Inventory).where(Inventory.variant_id == tee_var_id))
            assert inv_after is not None
            assert inv_after.quantity_on_hand == on_hand_before - 1
            assert inv_after.quantity_reserved == reserved_before

            sales = list(
                db.scalars(
                    select(InventoryMovement).where(
                        InventoryMovement.reference_type == "order_sale",
                        InventoryMovement.reference_id == order_id,
                    )
                ).all()
            )
            assert len(sales) == 1

            stored_evt = db.scalar(
                select(PaymentEvent).where(PaymentEvent.external_event_id == ok_evt_id)
            )
            assert stored_evt is not None
            assert stored_evt.signature_verified is True
            stored_json = json.dumps(stored_evt.payload_json)
            assert "4242424242424242" not in stored_json
            assert "card_number" not in stored_json
            assert "cvc" not in stored_json

        # 11. Verify endpoint confirms paid status honestly
        ver = client.get(f"/api/v1/payments/orders/{order_number}/verify")
        assert ver.status_code == 200
        assert ver.json()["payment_status"] == "paid"
        assert ver.json()["order_status"] == "confirmed"
        assert ver.json()["verified_by_stripe"] is True

        # 12. Customer cannot call refund or admin payment audit endpoints (403)
        assert client.post(f"/api/v1/admin/orders/{order_id}/refunds", json={}).status_code == 403
        assert client.get("/api/v1/admin/payments").status_code == 403
        assert client.get("/api/v1/admin/payments/events").status_code == 403

        # 13. Register admin user, grant super_admin, test partial + over + full refund & audit
        client.post("/api/v1/auth/logout")
        client.post(
            "/api/v1/auth/register",
            json={
                "email": admin_email,
                "password": "CipherAdmin123",
                "first_name": "Pay",
                "last_name": "Admin",
            },
        )
        with SessionLocal() as db:
            admin_u = db.scalar(select(User).where(User.email == admin_email))
            sa_role = db.scalar(select(Role).where(Role.slug == "super_admin"))
            assert admin_u is not None and sa_role is not None
            db.add(UserRole(user_id=admin_u.id, role_id=sa_role.id))
            db.commit()
            admin_id = admin_u.id

        client.post("/api/v1/auth/login", json={"email": admin_email, "password": "CipherAdmin123"})

        # Partial refund (₹500 = 50000 minor)
        with SessionLocal() as db:
            r1 = pay_service.issue_refund(
                db,
                order_id=order_id,
                payload=RefundCreateRequest(amount_minor=50000, reason="Partial goodwill refund"),
                actor_id=admin_id,
            )
            assert r1.status == "succeeded"
            assert r1.provider_refund_id == f"re_test_{tag}_1"

            # Over-refund MUST fail cleanly
            with pytest.raises(AppError) as over_exc:
                pay_service.issue_refund(
                    db,
                    order_id=order_id,
                    payload=RefundCreateRequest(amount_minor=expected_total, reason="Too high"),
                    actor_id=admin_id,
                )
            assert over_exc.value.code == "refund_exceeds_balance"

            # Full remaining refund transitions order to refunded
            r2 = pay_service.issue_refund(
                db,
                order_id=order_id,
                payload=RefundCreateRequest(reason="Remaining balance refund"),
                actor_id=admin_id,
            )
            assert r2.amount_minor == expected_total - 50000
            ord_final = db.scalar(select(Order).where(Order.id == order_id))
            assert ord_final is not None
            assert ord_final.status == "refunded"
            assert ord_final.payment_status == "refunded"

        # Admin audit list returns payments and webhook events without secrets
        ap = client.get(f"/api/v1/admin/payments?order_number={order_number}")
        assert ap.status_code == 200
        assert len(ap.json()["items"]) == 2
        assert TEST_SECRET_KEY not in ap.text

        ae = client.get("/api/v1/admin/payments/events")
        assert ae.status_code == 200
        assert any(e["external_event_id"] == ok_evt_id for e in ae.json()["items"])
    finally:
        with SessionLocal() as db:
            if created_event_ids:
                db.execute(
                    delete(PaymentEvent).where(
                        PaymentEvent.external_event_id.in_(created_event_ids)
                    )
                )
            if created_order_ids:
                db.execute(delete(Refund).where(Refund.order_id.in_(created_order_ids)))
                db.execute(
                    delete(InventoryMovement).where(
                        InventoryMovement.reference_id.in_(created_order_ids)
                    )
                )
                db.execute(
                    delete(AdminActivityLog).where(
                        AdminActivityLog.entity_type == "order",
                        AdminActivityLog.entity_id.in_(created_order_ids),
                    )
                )
                db.execute(delete(Payment).where(Payment.order_id.in_(created_order_ids)))
                db.execute(delete(Order).where(Order.id.in_(created_order_ids)))
            for vid, (on_hand, reserved) in variant_before.items():
                inv = db.scalar(select(Inventory).where(Inventory.variant_id == vid))
                if inv is not None:
                    inv.quantity_on_hand = on_hand
                    inv.quantity_reserved = reserved
            for email in (customer_email, admin_email):
                u = db.scalar(select(User).where(User.email == email))
                if u is not None:
                    db.execute(delete(Cart).where(Cart.user_id == u.id))
                    db.delete(u)
            db.commit()
