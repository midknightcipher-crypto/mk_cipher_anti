"""Stripe REST API v1 client and strict HMAC-SHA256 webhook signature verifier.

Uses httpx against Stripe's official REST API so every request carries explicit
Idempotency-Key headers, zero secrets are ever logged, no card details touch our
servers, and integration tests can verify exact payloads with httpx.MockTransport.
"""

import hashlib
import hmac
import time
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError

STRIPE_API_BASE = "https://api.stripe.com/v1"


@dataclass(frozen=True)
class StripeCheckoutSessionResult:
    session_id: str
    url: str
    payment_intent_id: str | None
    payment_status: str
    status: str
    amount_total: int | None
    currency: str | None
    raw_metadata: dict[str, Any]


@dataclass(frozen=True)
class StripePaymentIntentResult:
    payment_intent_id: str
    client_secret: str
    status: str
    amount: int
    currency: str


@dataclass(frozen=True)
class StripeRefundResult:
    refund_id: str
    status: str
    amount: int
    currency: str
    payment_intent_id: str | None


def detect_stripe_mode(secret_key: str) -> str:
    key = secret_key.strip()
    if key.startswith("sk_live_") or key.startswith("rk_live_"):
        return "live"
    if key.startswith("sk_test_") or key.startswith("rk_test_"):
        return "test"
    return "unconfigured"


def compute_stripe_signature(payload: bytes, secret: str, timestamp: int) -> str:
    """Compute Stripe-Signature v1 HMAC-SHA256 hex digest (used by tests & verifier)."""
    signed_payload = f"{timestamp}.".encode() + payload
    return hmac.new(secret.encode(), signed_payload, hashlib.sha256).hexdigest()


def verify_stripe_webhook_signature(
    payload: bytes,
    sig_header: str | None,
    webhook_secret: str,
    *,
    tolerance_seconds: int = 300,
    now_timestamp: int | None = None,
) -> bool:
    """Verify Stripe-Signature header per official Stripe webhook security specification."""
    if not sig_header or not webhook_secret:
        return False

    timestamp_val: int | None = None
    v1_signatures: list[str] = []
    for part in sig_header.split(","):
        piece = part.strip()
        if "=" not in piece:
            continue
        k, v = piece.split("=", 1)
        k = k.strip()
        v = v.strip()
        if k == "t":
            try:
                timestamp_val = int(v)
            except ValueError:
                return False
        elif k == "v1" and v:
            v1_signatures.append(v)

    if timestamp_val is None or not v1_signatures:
        return False

    current_ts = int(time.time()) if now_timestamp is None else now_timestamp
    if tolerance_seconds > 0 and abs(current_ts - timestamp_val) > tolerance_seconds:
        return False

    expected = compute_stripe_signature(payload, webhook_secret, timestamp_val)
    return any(hmac.compare_digest(expected, candidate) for candidate in v1_signatures)


class StripeClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None) -> None:
        self._secret_key = settings.stripe_secret_key.strip()
        self._webhook_secret = settings.stripe_webhook_secret.strip()
        self._api_version = settings.stripe_api_version.strip() or "2024-06-20"
        self._inr_enabled = bool(settings.stripe_inr_enabled)
        self._transport = transport

    @property
    def is_configured(self) -> bool:
        return bool(self._secret_key)

    @property
    def webhook_configured(self) -> bool:
        return bool(self._webhook_secret)

    @property
    def mode(self) -> str:
        return detect_stripe_mode(self._secret_key)

    @property
    def inr_enabled(self) -> bool:
        return self._inr_enabled

    def _require_configured(self) -> None:
        if not self.is_configured:
            raise AppError(
                code="stripe_not_configured",
                message=(
                    "Stripe credentials are not configured on the backend. "
                    "Set STRIPE_SECRET_KEY (test key sk_test_...) and STRIPE_WEBHOOK_SECRET "
                    "in backend/.env to enable online payments."
                ),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

    def _validate_currency(self, currency: str) -> str:
        code = currency.strip().lower()
        if code == "inr" and not self._inr_enabled:
            raise AppError(
                code="currency_not_enabled",
                message=(
                    "INR payments are not enabled for this Stripe configuration. "
                    "Enable INR on your Stripe account and set STRIPE_INR_ENABLED=true."
                ),
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return code

    def _headers(self, idempotency_key: str | None = None) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self._secret_key}",
            "Stripe-Version": self._api_version,
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    def _raise_stripe_error(self, response: httpx.Response, default_msg: str) -> None:
        detail = default_msg
        err_code = "stripe_api_error"
        try:
            body = response.json()
            err = body.get("error") or {}
            if err.get("message"):
                detail = str(err["message"])
            if err.get("code"):
                err_code = f"stripe_{err['code']}"
        except Exception:
            pass
        raise AppError(
            code=err_code,
            message=detail,
            status_code=status.HTTP_502_BAD_GATEWAY,
        )

    def create_checkout_session(
        self,
        *,
        order_id: str,
        order_number: str,
        payment_id: str,
        amount_minor: int,
        currency: str,
        customer_email: str | None,
        success_url: str,
        cancel_url: str,
        description: str,
        idempotency_key: str,
    ) -> StripeCheckoutSessionResult:
        self._require_configured()
        curr = self._validate_currency(currency)

        form_data: dict[str, str] = {
            "mode": "payment",
            "client_reference_id": order_number,
            "success_url": success_url,
            "cancel_url": cancel_url,
            "line_items[0][quantity]": "1",
            "line_items[0][price_data][currency]": curr,
            "line_items[0][price_data][unit_amount]": str(amount_minor),
            "line_items[0][price_data][product_data][name]": (
                f"MIDKNIGHT CIPHER Order {order_number}"
            ),
            "line_items[0][price_data][product_data][description]": description[:400],
            "metadata[order_id]": order_id,
            "metadata[order_number]": order_number,
            "metadata[payment_id]": payment_id,
            "payment_intent_data[metadata][order_id]": order_id,
            "payment_intent_data[metadata][order_number]": order_number,
            "payment_intent_data[metadata][payment_id]": payment_id,
        }
        if customer_email:
            form_data["customer_email"] = customer_email

        try:
            with httpx.Client(timeout=20.0, transport=self._transport) as client:
                response = client.post(
                    f"{STRIPE_API_BASE}/checkout/sessions",
                    headers=self._headers(idempotency_key),
                    data=form_data,
                )
        except httpx.HTTPError as exc:
            raise AppError(
                code="stripe_unreachable",
                message=f"Could not reach Stripe API: {exc}",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if response.status_code >= 400:
            self._raise_stripe_error(response, "Stripe rejected checkout session creation.")

        data = response.json()
        return StripeCheckoutSessionResult(
            session_id=str(data["id"]),
            url=str(data["url"]),
            payment_intent_id=(str(data["payment_intent"]) if data.get("payment_intent") else None),
            payment_status=str(data.get("payment_status") or "unpaid"),
            status=str(data.get("status") or "open"),
            amount_total=int(data["amount_total"])
            if data.get("amount_total") is not None
            else None,
            currency=str(data["currency"]) if data.get("currency") else None,
            raw_metadata=dict(data.get("metadata") or {}),
        )

    def retrieve_checkout_session(self, session_id: str) -> StripeCheckoutSessionResult:
        self._require_configured()
        try:
            with httpx.Client(timeout=15.0, transport=self._transport) as client:
                response = client.get(
                    f"{STRIPE_API_BASE}/checkout/sessions/{session_id}",
                    headers=self._headers(),
                )
        except httpx.HTTPError as exc:
            raise AppError(
                code="stripe_unreachable",
                message=f"Could not verify Stripe session: {exc}",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if response.status_code >= 400:
            self._raise_stripe_error(response, "Could not retrieve Stripe checkout session.")

        data = response.json()
        return StripeCheckoutSessionResult(
            session_id=str(data["id"]),
            url=str(data.get("url") or ""),
            payment_intent_id=(str(data["payment_intent"]) if data.get("payment_intent") else None),
            payment_status=str(data.get("payment_status") or "unpaid"),
            status=str(data.get("status") or "open"),
            amount_total=int(data["amount_total"])
            if data.get("amount_total") is not None
            else None,
            currency=str(data["currency"]) if data.get("currency") else None,
            raw_metadata=dict(data.get("metadata") or {}),
        )

    def create_payment_intent(
        self,
        *,
        order_id: str,
        order_number: str,
        payment_id: str,
        amount_minor: int,
        currency: str,
        receipt_email: str | None,
        idempotency_key: str,
    ) -> StripePaymentIntentResult:
        self._require_configured()
        curr = self._validate_currency(currency)

        form_data: dict[str, str] = {
            "amount": str(amount_minor),
            "currency": curr,
            "automatic_payment_methods[enabled]": "true",
            "description": f"MIDKNIGHT CIPHER Order {order_number}",
            "metadata[order_id]": order_id,
            "metadata[order_number]": order_number,
            "metadata[payment_id]": payment_id,
        }
        if receipt_email:
            form_data["receipt_email"] = receipt_email

        try:
            with httpx.Client(timeout=20.0, transport=self._transport) as client:
                response = client.post(
                    f"{STRIPE_API_BASE}/payment_intents",
                    headers=self._headers(idempotency_key),
                    data=form_data,
                )
        except httpx.HTTPError as exc:
            raise AppError(
                code="stripe_unreachable",
                message=f"Could not reach Stripe API: {exc}",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if response.status_code >= 400:
            self._raise_stripe_error(response, "Stripe rejected PaymentIntent creation.")

        data = response.json()
        return StripePaymentIntentResult(
            payment_intent_id=str(data["id"]),
            client_secret=str(data["client_secret"]),
            status=str(data.get("status") or "requires_payment_method"),
            amount=int(data["amount"]),
            currency=str(data["currency"]),
        )

    def create_refund(
        self,
        *,
        payment_intent_id: str,
        amount_minor: int,
        reason: str | None,
        idempotency_key: str,
    ) -> StripeRefundResult:
        self._require_configured()
        form_data: dict[str, str] = {
            "payment_intent": payment_intent_id,
            "amount": str(amount_minor),
        }
        if reason in {"duplicate", "fraudulent", "requested_by_customer"}:
            form_data["reason"] = reason

        try:
            with httpx.Client(timeout=20.0, transport=self._transport) as client:
                response = client.post(
                    f"{STRIPE_API_BASE}/refunds",
                    headers=self._headers(idempotency_key),
                    data=form_data,
                )
        except httpx.HTTPError as exc:
            raise AppError(
                code="stripe_unreachable",
                message=f"Could not reach Stripe refund API: {exc}",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if response.status_code >= 400:
            self._raise_stripe_error(response, "Stripe rejected refund creation.")

        data = response.json()
        return StripeRefundResult(
            refund_id=str(data["id"]),
            status=str(data.get("status") or "pending"),
            amount=int(data["amount"]),
            currency=str(data.get("currency") or "inr"),
            payment_intent_id=(str(data["payment_intent"]) if data.get("payment_intent") else None),
        )
