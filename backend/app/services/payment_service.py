"""Stripe payment sessions, verified idempotent webhooks, status verification, and refunds."""

import json
import secrets
from datetime import UTC, datetime
from math import ceil
from typing import Any
from urllib.parse import urlencode
from uuid import UUID

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.integrations.stripe_client import (
    StripeClient,
    verify_stripe_webhook_signature,
)
from app.models.auth import User
from app.models.catalog import Inventory
from app.models.content_ops import AdminActivityLog
from app.models.inventory import InventoryMovement
from app.models.orders import Order, OrderItem, OrderStatusHistory, Payment, PaymentEvent
from app.models.returns_reviews import Refund
from app.repositories.order_repository import OrderRepository
from app.schemas.payment import (
    AdminPaymentEventListResponse,
    AdminPaymentEventResponse,
    AdminPaymentListResponse,
    AdminPaymentRecordResponse,
    CreateStripePaymentRequest,
    CreateStripePaymentResponse,
    PaymentCancelRequest,
    PaymentConfigResponse,
    PaymentVerifyResponse,
    RefundCreateRequest,
    RefundResponse,
    WebhookAckResponse,
)
from app.schemas.storefront import PaginationMeta
from app.services.order_service import verify_guest_order_token

SENSITIVE_CARD_KEYS = {
    "card_number",
    "number",
    "cvc",
    "cvv",
    "security_code",
    "pan",
    "client_secret",
    "exp_month",
    "exp_year",
    "bank_account",
}


def _sanitize_payload(value: Any) -> Any:
    """Recursively strip any sensitive card/secret keys before persisting audit JSON."""
    if isinstance(value, dict):
        return {
            k: _sanitize_payload(v)
            for k, v in value.items()
            if str(k).lower() not in SENSITIVE_CARD_KEYS
        }
    if isinstance(value, list):
        return [_sanitize_payload(item) for item in value]
    return value


def _try_uuid(val: Any) -> UUID | None:
    if not val:
        return None
    try:
        return UUID(str(val))
    except (ValueError, TypeError):
        return None


def _build_return_url(
    base_url: str,
    order_number: str,
    path_suffix: str,
    *,
    guest_token: str | None,
    include_session_placeholder: bool = True,
) -> str:
    params: list[tuple[str, str]] = []
    if include_session_placeholder:
        # Keep literal {CHECKOUT_SESSION_ID} unencoded for Stripe template substitution
        params.append(("session_id", "{CHECKOUT_SESSION_ID}"))
    if guest_token:
        params.append(("token", guest_token))
    qs = ""
    if params:
        encoded = [
            f"session_id={v}"
            if k == "session_id" and v == "{CHECKOUT_SESSION_ID}"
            else urlencode([(k, v)])
            for k, v in params
        ]
        qs = "?" + "&".join(encoded)
    return f"{base_url.rstrip('/')}/orders/{order_number}/payment/{path_suffix}{qs}"


class PaymentService:
    def __init__(self, settings: Settings, stripe_client: StripeClient | None = None) -> None:
        self._settings = settings
        self._stripe = stripe_client or StripeClient(settings)

    def get_payment_config(self) -> PaymentConfigResponse:
        mode = self._stripe.mode
        return PaymentConfigResponse(
            provider="stripe",
            configured=self._stripe.is_configured,
            webhook_configured=self._stripe.webhook_configured,
            mode=mode if mode in {"test", "live", "unconfigured"} else "unconfigured",
            inr_enabled=self._stripe.inr_enabled,
            currency=self._settings.default_currency,
        )

    def _authorize_order_access(
        self,
        order: Order,
        *,
        user: User | None,
        guest_token: str | None,
        is_admin: bool = False,
    ) -> None:
        if is_admin:
            return
        if user is not None and order.user_id == user.id:
            return
        if verify_guest_order_token(order, guest_token, self._settings):
            return
        raise AppError(
            code="forbidden",
            message="You do not have permission to access payment details for this order.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    def _commit_order_inventory_once(
        self, db: Session, order: Order, *, actor_id: UUID | None, reason: str
    ) -> None:
        """Convert reserved stock into committed sale stock exactly once per order."""
        existing_sale = db.scalar(
            select(InventoryMovement.id)
            .where(
                InventoryMovement.reference_type == "order_sale",
                InventoryMovement.reference_id == order.id,
            )
            .limit(1)
        )
        if existing_sale is not None:
            return

        items = list(db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all())
        var_ids = sorted({i.variant_id for i in items if i.variant_id is not None})
        if not var_ids:
            return

        invs = {
            inv.variant_id: inv
            for inv in db.scalars(
                select(Inventory)
                .where(Inventory.variant_id.in_(var_ids))
                .order_by(Inventory.variant_id.asc())
                .with_for_update()
            ).all()
        }
        for oi in items:
            if oi.variant_id is None:
                continue
            inv = invs.get(oi.variant_id)
            if inv is None:
                continue
            before_on_hand = inv.quantity_on_hand
            deduct_reserved = min(inv.quantity_reserved, oi.quantity)
            deduct_on_hand = min(inv.quantity_on_hand, oi.quantity)
            inv.quantity_reserved -= deduct_reserved
            inv.quantity_on_hand -= deduct_on_hand
            inv.version += 1
            db.add(
                InventoryMovement(
                    variant_id=oi.variant_id,
                    movement_type="sale",
                    quantity_delta=-deduct_on_hand,
                    quantity_before=before_on_hand,
                    quantity_after=inv.quantity_on_hand,
                    reference_type="order_sale",
                    reference_id=order.id,
                    reason=reason,
                    performed_by=actor_id,
                )
            )

    def _settle_payment_succeeded(
        self,
        db: Session,
        *,
        order: Order,
        payment: Payment,
        payment_intent_id: str | None,
        charge_id: str | None,
        payment_method_type: str | None,
        event_note: str,
    ) -> None:
        now = datetime.now(UTC)
        was_paid = order.payment_status == "paid"

        if payment_intent_id and not payment.provider_payment_intent_id:
            payment.provider_payment_intent_id = payment_intent_id
        if charge_id:
            payment.provider_charge_id = charge_id
        if payment_method_type:
            payment.payment_method_type = payment_method_type
        payment.status = "succeeded"
        payment.paid_at = payment.paid_at or now
        payment.failure_code = None
        payment.failure_message = None

        if not was_paid:
            prev_status = order.status
            order.payment_status = "paid"
            order.paid_at = order.paid_at or now
            if order.status == "pending_payment":
                order.status = "confirmed"
            self._commit_order_inventory_once(
                db,
                order,
                actor_id=None,
                reason=f"Payment verified for order {order.order_number}",
            )
            db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=prev_status,
                    to_status=order.status,
                    note=event_note,
                    changed_by=None,
                )
            )

    def create_stripe_payment(
        self,
        db: Session,
        payload: CreateStripePaymentRequest,
        *,
        user: User | None,
        guest_token: str | None,
        header_idempotency_key: str | None = None,
        is_admin: bool = False,
    ) -> CreateStripePaymentResponse:
        order = db.scalar(
            select(Order)
            .where(Order.order_number == payload.order_number.strip().upper())
            .with_for_update()
        )
        if order is None:
            raise AppError(
                code="order_not_found",
                message="Order not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        self._authorize_order_access(order, user=user, guest_token=guest_token, is_admin=is_admin)

        if order.payment_status == "paid":
            raise AppError(
                code="order_already_paid",
                message="This order has already been paid.",
                status_code=status.HTTP_409_CONFLICT,
            )
        if order.status != "pending_payment":
            raise AppError(
                code="order_not_payable",
                message=(
                    f"Online payment cannot be started for an order in '{order.status}' status."
                ),
                status_code=status.HTTP_409_CONFLICT,
            )
        if order.total_minor <= 0:
            raise AppError(
                code="invalid_order_amount",
                message="Order total must be greater than zero to start Stripe payment.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if order.currency.upper() == "INR" and not self._stripe.inr_enabled:
            raise AppError(
                code="currency_not_enabled",
                message=(
                    "INR payments are not enabled for this Stripe configuration. "
                    "Enable INR on your Stripe account and set STRIPE_INR_ENABLED=true."
                ),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Fail cleanly (503) if Stripe credentials are missing — never fabricate payment sessions
        if not self._stripe.is_configured:
            raise AppError(
                code="stripe_not_configured",
                message=(
                    "Stripe credentials are not configured on the backend. "
                    "Set STRIPE_SECRET_KEY (sk_test_...) and STRIPE_WEBHOOK_SECRET "
                    "in backend/.env to launch Stripe Checkout."
                ),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        # Check for reusable active pending payment attempt matching flow & amount
        existing_payments = list(
            db.scalars(
                select(Payment)
                .where(Payment.order_id == order.id, Payment.provider == "stripe")
                .order_by(Payment.created_at.desc())
            ).all()
        )
        for p in existing_payments:
            meta = p.metadata_json or {}
            if (
                p.status == "pending"
                and p.amount_minor == order.total_minor
                and p.currency == order.currency
                and meta.get("flow") == payload.flow
            ):
                if payload.flow == "checkout_session" and meta.get("checkout_url"):
                    return CreateStripePaymentResponse(
                        payment_id=p.id,
                        order_id=order.id,
                        order_number=order.order_number,
                        flow="checkout_session",
                        status=p.status,
                        currency=p.currency,
                        amount_minor=p.amount_minor,
                        checkout_session_id=meta.get("checkout_session_id"),
                        checkout_url=meta.get("checkout_url"),
                        payment_intent_id=p.provider_payment_intent_id,
                        reused=True,
                    )

        # Reuse initial placeholder pending payment row only if it has no external session yet
        target_payment: Payment | None = None
        for p in existing_payments:
            meta = p.metadata_json or {}
            if (
                p.status == "pending"
                and not p.provider_payment_intent_id
                and not meta.get("checkout_session_id")
            ):
                target_payment = p
                break

        idem_key = (
            header_idempotency_key or payload.idempotency_key or ""
        ).strip() or f"stripe:{order.order_number}:{secrets.token_hex(6)}"

        if target_payment is None:
            target_payment = Payment(
                order_id=order.id,
                provider="stripe",
                currency=order.currency,
                amount_minor=order.total_minor,
                status="pending",
                payment_method_type="stripe",
                idempotency_key=idem_key,
                metadata_json={"flow": payload.flow, "mode": self._stripe.mode},
            )
            db.add(target_payment)
            db.flush()
        else:
            target_payment.amount_minor = order.total_minor
            target_payment.currency = order.currency
            target_payment.idempotency_key = target_payment.idempotency_key or idem_key

        customer_email = order.guest_email
        if customer_email is None and user is not None:
            customer_email = user.email

        item_count = int(
            db.scalar(
                select(func.coalesce(func.sum(OrderItem.quantity), 0)).where(
                    OrderItem.order_id == order.id
                )
            )
            or 0
        )
        description = f"{item_count} item(s) from MIDKNIGHT CIPHER"

        if payload.flow == "checkout_session":
            success_url = _build_return_url(
                self._settings.frontend_url,
                order.order_number,
                "success",
                guest_token=guest_token,
            )
            cancel_url = _build_return_url(
                self._settings.frontend_url,
                order.order_number,
                "cancelled",
                guest_token=guest_token,
            )
            session_res = self._stripe.create_checkout_session(
                order_id=str(order.id),
                order_number=order.order_number,
                payment_id=str(target_payment.id),
                amount_minor=order.total_minor,
                currency=order.currency,
                customer_email=customer_email,
                success_url=success_url,
                cancel_url=cancel_url,
                description=description,
                idempotency_key=target_payment.idempotency_key or idem_key,
            )
            if session_res.payment_intent_id:
                target_payment.provider_payment_intent_id = session_res.payment_intent_id
            target_payment.metadata_json = {
                "flow": "checkout_session",
                "mode": self._stripe.mode,
                "checkout_session_id": session_res.session_id,
                "checkout_url": session_res.url,
            }
            order.payment_status = "pending"
            db.commit()
            return CreateStripePaymentResponse(
                payment_id=target_payment.id,
                order_id=order.id,
                order_number=order.order_number,
                flow="checkout_session",
                status=target_payment.status,
                currency=target_payment.currency,
                amount_minor=target_payment.amount_minor,
                checkout_session_id=session_res.session_id,
                checkout_url=session_res.url,
                payment_intent_id=session_res.payment_intent_id,
                reused=False,
            )

        # PaymentIntent flow
        pi_res = self._stripe.create_payment_intent(
            order_id=str(order.id),
            order_number=order.order_number,
            payment_id=str(target_payment.id),
            amount_minor=order.total_minor,
            currency=order.currency,
            receipt_email=customer_email,
            idempotency_key=target_payment.idempotency_key or idem_key,
        )
        target_payment.provider_payment_intent_id = pi_res.payment_intent_id
        target_payment.metadata_json = {
            "flow": "payment_intent",
            "mode": self._stripe.mode,
            "stripe_status": pi_res.status,
        }
        order.payment_status = "pending"
        db.commit()
        return CreateStripePaymentResponse(
            payment_id=target_payment.id,
            order_id=order.id,
            order_number=order.order_number,
            flow="payment_intent",
            status=target_payment.status,
            currency=target_payment.currency,
            amount_minor=target_payment.amount_minor,
            payment_intent_id=pi_res.payment_intent_id,
            client_secret=pi_res.client_secret,
            reused=False,
        )

    def _find_payment_for_object(
        self, db: Session, obj: dict[str, Any]
    ) -> tuple[Payment | None, Order | None]:
        meta = obj.get("metadata") or {}
        payment: Payment | None = None
        order: Order | None = None

        pid = _try_uuid(meta.get("payment_id"))
        if pid is not None:
            payment = db.scalar(select(Payment).where(Payment.id == pid).with_for_update())

        pi_id = obj.get("payment_intent") or (
            obj.get("id") if str(obj.get("object") or "") == "payment_intent" else None
        )
        if payment is None and pi_id:
            payment = db.scalar(
                select(Payment)
                .where(Payment.provider_payment_intent_id == str(pi_id))
                .with_for_update()
            )

        session_id = obj.get("id") if str(obj.get("object") or "") == "checkout.session" else None
        if payment is None and session_id:
            payment = db.scalar(
                select(Payment)
                .where(Payment.metadata_json["checkout_session_id"].astext == str(session_id))
                .with_for_update()
            )

        charge_id = obj.get("id") if str(obj.get("object") or "") == "charge" else None
        if payment is None and charge_id:
            payment = db.scalar(
                select(Payment)
                .where(Payment.provider_charge_id == str(charge_id))
                .with_for_update()
            )

        if payment is not None:
            order = db.scalar(select(Order).where(Order.id == payment.order_id).with_for_update())
        else:
            oid = _try_uuid(meta.get("order_id"))
            if oid is not None:
                order = db.scalar(select(Order).where(Order.id == oid).with_for_update())
            elif obj.get("client_reference_id"):
                order = db.scalar(
                    select(Order)
                    .where(Order.order_number == str(obj["client_reference_id"]).upper())
                    .with_for_update()
                )
            if order is not None:
                payment = db.scalar(
                    select(Payment)
                    .where(Payment.order_id == order.id, Payment.provider == "stripe")
                    .order_by(Payment.created_at.desc())
                    .with_for_update()
                )
        return payment, order

    def handle_stripe_webhook(
        self, db: Session, *, raw_body: bytes, sig_header: str | None
    ) -> WebhookAckResponse:
        webhook_secret = self._settings.stripe_webhook_secret.strip()
        if not webhook_secret:
            raise AppError(
                code="stripe_webhook_not_configured",
                message="STRIPE_WEBHOOK_SECRET is not configured on the backend.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if not verify_stripe_webhook_signature(
            raw_body,
            sig_header,
            webhook_secret,
            tolerance_seconds=self._settings.stripe_webhook_tolerance_seconds,
        ):
            raise AppError(
                code="invalid_stripe_signature",
                message="Webhook signature verification failed.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            event = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise AppError(
                code="invalid_webhook_payload",
                message="Webhook body must be valid JSON.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc

        event_id = str(event.get("id") or "").strip()
        event_type = str(event.get("type") or "").strip()
        obj = dict((event.get("data") or {}).get("object") or {})
        if not event_id or not event_type:
            raise AppError(
                code="invalid_webhook_payload",
                message="Webhook event is missing required 'id' or 'type'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Idempotent event check: never process the same external event twice
        existing_event = db.scalar(
            select(PaymentEvent).where(
                PaymentEvent.provider == "stripe",
                PaymentEvent.external_event_id == event_id,
            )
        )
        if existing_event is not None:
            return WebhookAckResponse(
                received=True,
                duplicate=True,
                event_id=event_id,
                event_type=event_type,
                processing_status=existing_event.processing_status,
            )

        pe = PaymentEvent(
            provider="stripe",
            external_event_id=event_id,
            event_type=event_type,
            signature_verified=True,
            processing_status="received",
            payload_json=_sanitize_payload(event),
        )
        db.add(pe)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            return WebhookAckResponse(
                received=True,
                duplicate=True,
                event_id=event_id,
                event_type=event_type,
                processing_status="processed",
            )

        payment, order = self._find_payment_for_object(db, obj)
        if payment is not None:
            pe.payment_id = payment.id

        now = datetime.now(UTC)

        try:
            if payment is None or order is None:
                pe.processing_status = "ignored"
                pe.error_message = "No matching local payment/order found."
            elif event_type == "checkout.session.completed":
                amt_total = obj.get("amount_total")
                curr = str(obj.get("currency") or "").upper()
                if (amt_total is not None and int(amt_total) != payment.amount_minor) or (
                    curr and curr != payment.currency.upper()
                ):
                    pe.processing_status = "failed"
                    pe.error_message = "Stripe amount/currency does not match authoritative order."
                    db.commit()
                    return WebhookAckResponse(
                        received=True,
                        duplicate=False,
                        event_id=event_id,
                        event_type=event_type,
                        processing_status="failed",
                    )
                pi_id = str(obj["payment_intent"]) if obj.get("payment_intent") else None
                if obj.get("payment_status") == "paid":
                    self._settle_payment_succeeded(
                        db,
                        order=order,
                        payment=payment,
                        payment_intent_id=pi_id,
                        charge_id=None,
                        payment_method_type="card",
                        event_note=f"Payment confirmed via Stripe webhook ({event_type}).",
                    )
                else:
                    if pi_id and not payment.provider_payment_intent_id:
                        payment.provider_payment_intent_id = pi_id
                    payment.status = "requires_action"
                    db.add(
                        OrderStatusHistory(
                            order_id=order.id,
                            from_status=order.status,
                            to_status=order.status,
                            note="Stripe checkout completed; payment still pending confirmation.",
                        )
                    )
                pe.processing_status = "processed"
            elif event_type in {
                "checkout.session.async_payment_succeeded",
                "payment_intent.succeeded",
            }:
                amt = obj.get("amount_received") or obj.get("amount_total") or obj.get("amount")
                curr = str(obj.get("currency") or "").upper()
                if (amt is not None and int(amt) != payment.amount_minor) or (
                    curr and curr != payment.currency.upper()
                ):
                    pe.processing_status = "failed"
                    pe.error_message = "Stripe amount/currency does not match authoritative order."
                    db.commit()
                    return WebhookAckResponse(
                        received=True,
                        duplicate=False,
                        event_id=event_id,
                        event_type=event_type,
                        processing_status="failed",
                    )
                pi_id = obj.get("payment_intent") or (
                    obj.get("id") if str(obj.get("object") or "") == "payment_intent" else None
                )
                charge_id = obj.get("latest_charge")
                self._settle_payment_succeeded(
                    db,
                    order=order,
                    payment=payment,
                    payment_intent_id=str(pi_id) if pi_id else None,
                    charge_id=str(charge_id) if charge_id else None,
                    payment_method_type="stripe",
                    event_note=f"Payment confirmed via Stripe webhook ({event_type}).",
                )
                pe.processing_status = "processed"
            elif event_type in {
                "checkout.session.async_payment_failed",
                "payment_intent.payment_failed",
            }:
                last_err = obj.get("last_payment_error") or {}
                fail_code = str(last_err.get("code") or "payment_failed")[:80]
                fail_msg = str(last_err.get("message") or "Stripe reported that payment failed.")[
                    :500
                ]
                if payment.status != "succeeded":
                    payment.status = "failed"
                    payment.failure_code = fail_code
                    payment.failure_message = fail_msg
                if order.payment_status != "paid":
                    order.payment_status = "failed"
                    db.add(
                        OrderStatusHistory(
                            order_id=order.id,
                            from_status=order.status,
                            to_status=order.status,
                            note=(
                                f"Stripe payment failed ({fail_code}). "
                                "Order remains awaiting payment."
                            ),
                        )
                    )
                pe.processing_status = "processed"
            elif event_type == "payment_intent.processing":
                if payment.status not in {"succeeded", "refunded", "partially_refunded"}:
                    payment.status = "requires_action"
                db.add(
                    OrderStatusHistory(
                        order_id=order.id,
                        from_status=order.status,
                        to_status=order.status,
                        note="Payment is processing with Stripe.",
                    )
                )
                pe.processing_status = "processed"
            elif event_type in {"checkout.session.expired", "payment_intent.canceled"}:
                if payment.status not in {"succeeded", "refunded", "partially_refunded"}:
                    payment.status = "cancelled"
                    payment.failure_message = (
                        "Checkout session expired."
                        if event_type == "checkout.session.expired"
                        else "Payment intent cancelled."
                    )
                if order.payment_status != "paid":
                    db.add(
                        OrderStatusHistory(
                            order_id=order.id,
                            from_status=order.status,
                            to_status=order.status,
                            note=(
                                "Stripe checkout expired — retry payment or cancel the order."
                                if event_type == "checkout.session.expired"
                                else "Stripe payment cancelled — you can retry payment or cancel."
                            ),
                        )
                    )
                pe.processing_status = "processed"
            elif event_type == "charge.refunded":
                amt_refunded = int(obj.get("amount_refunded") or 0)
                if amt_refunded >= payment.amount_minor:
                    payment.status = "refunded"
                    order.payment_status = "refunded"
                    prev_st = order.status
                    order.status = "refunded"
                    order.fulfillment_status = "returned"
                elif amt_refunded > 0:
                    payment.status = "partially_refunded"
                    order.payment_status = "partially_refunded"
                    prev_st = order.status
                    order.status = "partially_refunded"
                else:
                    prev_st = order.status

                # Sync refund items from charge object idempotently
                refunds_data = (obj.get("refunds") or {}).get("data") or []
                for ref in refunds_data:
                    ext_ref_id = ref.get("id")
                    if not ext_ref_id:
                        continue
                    existing_ref = db.scalar(
                        select(Refund).where(Refund.provider_refund_id == str(ext_ref_id))
                    )
                    if existing_ref is None:
                        db.add(
                            Refund(
                                order_id=order.id,
                                payment_id=payment.id,
                                provider="stripe",
                                provider_refund_id=str(ext_ref_id),
                                currency=str(ref.get("currency") or order.currency).upper(),
                                amount_minor=int(ref.get("amount") or amt_refunded),
                                status="succeeded"
                                if ref.get("status") == "succeeded"
                                else "pending",
                                reason=ref.get("reason") or "Synced from Stripe webhook",
                                refunded_at=now if ref.get("status") == "succeeded" else None,
                            )
                        )
                    elif ref.get("status") == "succeeded":
                        existing_ref.status = "succeeded"
                        existing_ref.refunded_at = existing_ref.refunded_at or now

                db.add(
                    OrderStatusHistory(
                        order_id=order.id,
                        from_status=prev_st,
                        to_status=order.status,
                        note=f"Stripe refund webhook synced ({amt_refunded} minor units refunded).",
                    )
                )
                pe.processing_status = "processed"
            else:
                pe.processing_status = "ignored"
        except Exception as exc:
            pe.processing_status = "failed"
            pe.error_message = str(exc)[:500]
            pe.processed_at = now
            db.commit()
            raise

        pe.processed_at = now
        db.commit()
        return WebhookAckResponse(
            received=True,
            duplicate=False,
            event_id=event_id,
            event_type=event_type,
            processing_status=pe.processing_status,
        )

    def handle_checkout_cancelled_return(
        self,
        db: Session,
        *,
        order_number: str,
        payload: PaymentCancelRequest,
        user: User | None,
        guest_token: str | None,
    ) -> dict[str, Any]:
        order = db.scalar(
            select(Order)
            .where(Order.order_number == order_number.strip().upper())
            .with_for_update()
        )
        if order is None:
            raise AppError(
                code="order_not_found",
                message="Order not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        self._authorize_order_access(order, user=user, guest_token=guest_token)

        if order.payment_status != "paid":
            payments = list(
                db.scalars(
                    select(Payment).where(
                        Payment.order_id == order.id,
                        Payment.provider == "stripe",
                        Payment.status.in_(["pending", "requires_action"]),
                    )
                ).all()
            )
            updated_any = False
            for p in payments:
                meta = p.metadata_json or {}
                if payload.session_id and meta.get("checkout_session_id") not in {
                    None,
                    payload.session_id,
                }:
                    continue
                p.status = "cancelled"
                p.failure_message = payload.reason or "Customer cancelled Stripe Checkout."
                updated_any = True

            if updated_any:
                db.add(
                    OrderStatusHistory(
                        order_id=order.id,
                        from_status=order.status,
                        to_status=order.status,
                        note=payload.reason
                        or "Customer cancelled Stripe Checkout. Ready to retry.",
                        changed_by=user.id if user else None,
                    )
                )
            db.commit()
            db.refresh(order)

        return OrderRepository.build_order_detail(db, order).model_dump()

    def verify_order_payment_status(
        self,
        db: Session,
        *,
        order_number: str,
        session_id: str | None,
        user: User | None,
        guest_token: str | None,
    ) -> PaymentVerifyResponse:
        order = db.scalar(
            select(Order)
            .where(Order.order_number == order_number.strip().upper())
            .with_for_update()
        )
        if order is None:
            raise AppError(
                code="order_not_found",
                message="Order not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        self._authorize_order_access(order, user=user, guest_token=guest_token)

        if order.payment_status == "paid":
            return PaymentVerifyResponse(
                order_number=order.order_number,
                order_status=order.status,
                payment_status=order.payment_status,
                verified_by_stripe=True,
                message="Payment verified and order confirmed.",
                paid_at=order.paid_at,
            )

        # Never trust frontend query flags — only verify directly against Stripe backend-to-backend!
        if session_id and self._stripe.is_configured:
            payment = db.scalar(
                select(Payment)
                .where(
                    Payment.order_id == order.id,
                    Payment.metadata_json["checkout_session_id"].astext == session_id,
                )
                .with_for_update()
            )
            if payment is not None:
                try:
                    remote = self._stripe.retrieve_checkout_session(session_id)
                except AppError:
                    remote = None
                if (
                    remote is not None
                    and remote.payment_status == "paid"
                    and remote.amount_total == payment.amount_minor
                    and (remote.currency or "").upper() == payment.currency.upper()
                ):
                    self._settle_payment_succeeded(
                        db,
                        order=order,
                        payment=payment,
                        payment_intent_id=remote.payment_intent_id,
                        charge_id=None,
                        payment_method_type="card",
                        event_note="Payment verified directly with Stripe Checkout session API.",
                    )
                    db.commit()
                    db.refresh(order)
                    return PaymentVerifyResponse(
                        order_number=order.order_number,
                        order_status=order.status,
                        payment_status=order.payment_status,
                        verified_by_stripe=True,
                        message="Payment verified directly with Stripe and order confirmed.",
                        paid_at=order.paid_at,
                    )

        return PaymentVerifyResponse(
            order_number=order.order_number,
            order_status=order.status,
            payment_status=order.payment_status,
            verified_by_stripe=False,
            message=(
                "Awaiting verified payment confirmation from Stripe webhook."
                if order.payment_status == "pending"
                else "Payment has not been completed."
            ),
            paid_at=order.paid_at,
        )

    def issue_refund(
        self,
        db: Session,
        *,
        order_id: UUID,
        payload: RefundCreateRequest,
        actor_id: UUID,
    ) -> RefundResponse:
        order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
        if order is None:
            raise AppError(
                code="order_not_found",
                message="Order not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        payment = db.scalar(
            select(Payment)
            .where(
                Payment.order_id == order.id,
                Payment.status.in_(["succeeded", "partially_refunded"]),
            )
            .order_by(Payment.created_at.desc())
            .with_for_update()
        )
        if payment is None or order.payment_status not in {"paid", "partially_refunded"}:
            raise AppError(
                code="order_not_refundable",
                message="Only paid orders with a succeeded payment can be refunded.",
                status_code=status.HTTP_409_CONFLICT,
            )

        already_refunded = int(
            db.scalar(
                select(func.coalesce(func.sum(Refund.amount_minor), 0)).where(
                    Refund.payment_id == payment.id,
                    Refund.status.in_(["pending", "succeeded"]),
                )
            )
            or 0
        )
        remaining = payment.amount_minor - already_refunded
        refund_amount = payload.amount_minor if payload.amount_minor is not None else remaining
        if refund_amount <= 0 or refund_amount > remaining:
            raise AppError(
                code="refund_exceeds_balance",
                message=f"Refund amount exceeds refundable balance ({remaining} minor units).",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        idem_key = (
            payload.idempotency_key
            or f"refund:{order.order_number}:{refund_amount}:{already_refunded}"
        )
        now = datetime.now(UTC)
        provider_refund_id: str | None = None
        refund_status = "pending"

        if payment.provider == "stripe":
            if not payment.provider_payment_intent_id:
                raise AppError(
                    code="missing_payment_intent",
                    message="Payment is missing a Stripe PaymentIntent reference.",
                    status_code=status.HTTP_409_CONFLICT,
                )
            res = self._stripe.create_refund(
                payment_intent_id=payment.provider_payment_intent_id,
                amount_minor=refund_amount,
                reason=payload.stripe_reason,
                idempotency_key=idem_key,
            )
            provider_refund_id = res.refund_id
            refund_status = "succeeded" if res.status == "succeeded" else "pending"
        else:
            refund_status = "succeeded"

        refund_provider = "cod_bank" if payment.provider == "cod" else payment.provider
        refund = Refund(
            order_id=order.id,
            payment_id=payment.id,
            provider=refund_provider,
            provider_refund_id=provider_refund_id,
            currency=order.currency,
            amount_minor=refund_amount,
            status=refund_status,
            reason=payload.reason or "Admin-initiated refund",
            initiated_by=actor_id,
            refunded_at=now if refund_status == "succeeded" else None,
        )
        db.add(refund)

        new_total_refunded = already_refunded + refund_amount
        prev_status = order.status
        if new_total_refunded >= payment.amount_minor:
            payment.status = "refunded"
            order.payment_status = "refunded"
            order.status = "refunded"
            order.fulfillment_status = "returned"
        else:
            payment.status = "partially_refunded"
            order.payment_status = "partially_refunded"
            order.status = "partially_refunded"

        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=prev_status,
                to_status=order.status,
                note=f"Refund of {refund_amount} minor units initiated ({refund_status}).",
                changed_by=actor_id,
            )
        )
        db.add(
            AdminActivityLog(
                actor_user_id=actor_id,
                action="payment.refund_issued",
                entity_type="order",
                entity_id=order.id,
                changes_json={
                    "amount_minor": refund_amount,
                    "provider_refund_id": provider_refund_id,
                    "status": refund_status,
                },
            )
        )
        db.commit()
        db.refresh(refund)
        return RefundResponse(
            id=refund.id,
            order_id=refund.order_id,
            payment_id=refund.payment_id,
            provider=refund.provider,
            provider_refund_id=refund.provider_refund_id,
            currency=refund.currency,
            amount_minor=refund.amount_minor,
            status=refund.status,
            reason=refund.reason,
            refunded_at=refund.refunded_at,
            created_at=refund.created_at,
        )

    def list_admin_payments(
        self,
        db: Session,
        *,
        page: int = 1,
        page_size: int = 20,
        order_number: str | None = None,
        payment_status: str | None = None,
    ) -> AdminPaymentListResponse:
        query = select(Payment, Order.order_number).join(Order, Order.id == Payment.order_id)
        if order_number:
            query = query.where(Order.order_number == order_number.strip().upper())
        if payment_status:
            query = query.where(Payment.status == payment_status.strip().lower())

        total_items = int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)
        total_pages = ceil(total_items / page_size) if total_items > 0 else 0
        rows = db.execute(
            query.order_by(Payment.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return AdminPaymentListResponse(
            items=[
                AdminPaymentRecordResponse(
                    id=p.id,
                    order_id=p.order_id,
                    order_number=onum,
                    provider=p.provider,
                    provider_payment_intent_id=p.provider_payment_intent_id,
                    provider_charge_id=p.provider_charge_id,
                    currency=p.currency,
                    amount_minor=p.amount_minor,
                    status=p.status,
                    payment_method_type=p.payment_method_type,
                    failure_code=p.failure_code,
                    failure_message=p.failure_message,
                    paid_at=p.paid_at,
                    created_at=p.created_at,
                    metadata_json=_sanitize_payload(p.metadata_json or {}),
                )
                for p, onum in rows
            ],
            meta=PaginationMeta(
                page=page, page_size=page_size, total_items=total_items, total_pages=total_pages
            ),
        )

    def list_admin_payment_events(
        self,
        db: Session,
        *,
        page: int = 1,
        page_size: int = 20,
        event_type: str | None = None,
    ) -> AdminPaymentEventListResponse:
        query = select(PaymentEvent)
        if event_type:
            query = query.where(PaymentEvent.event_type == event_type.strip())
        total_items = int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)
        total_pages = ceil(total_items / page_size) if total_items > 0 else 0
        rows = list(
            db.scalars(
                query.order_by(PaymentEvent.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return AdminPaymentEventListResponse(
            items=[
                AdminPaymentEventResponse(
                    id=e.id,
                    payment_id=e.payment_id,
                    provider=e.provider,
                    external_event_id=e.external_event_id,
                    event_type=e.event_type,
                    signature_verified=e.signature_verified,
                    processing_status=e.processing_status,
                    error_message=e.error_message,
                    processed_at=e.processed_at,
                    created_at=e.created_at,
                )
                for e in rows
            ],
            meta=PaginationMeta(
                page=page, page_size=page_size, total_items=total_items, total_pages=total_pages
            ),
        )
