"""Official Shiprocket External API v2 client with token caching, retry, and webhook auth.

References: https://apidocs.shiprocket.in/ (base: https://apiv2.shiprocket.in/v1/external).
All credentials and bearer tokens remain strictly server-side and are never logged or returned.
"""

import hmac
import threading
import time
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import status

from app.core.config import Settings
from app.core.exceptions import AppError

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


@dataclass(frozen=True)
class ShiprocketCourierOption:
    courier_company_id: int
    courier_name: str
    rate_minor: int
    cod_available: bool
    estimated_days: int | None
    etd: str | None


@dataclass(frozen=True)
class ShiprocketOrderResult:
    shiprocket_order_id: str
    shiprocket_shipment_id: str
    status: str | None
    awb_code: str | None = None
    courier_name: str | None = None


@dataclass(frozen=True)
class ShiprocketAwbResult:
    awb_code: str
    courier_company_id: str | None
    courier_name: str | None
    pickup_scheduled_date: str | None = None


@dataclass(frozen=True)
class ShiprocketTrackingScan:
    timestamp_raw: str
    status_code: str | None
    status_label: str
    location: str | None
    description: str | None


@dataclass(frozen=True)
class ShiprocketTrackingResult:
    awb_code: str | None
    current_status: str
    courier_name: str | None
    tracking_url: str | None
    etd: str | None
    scans: list[ShiprocketTrackingScan]


def verify_shiprocket_webhook_token(provided: str | None, expected: str) -> bool:
    """Constant-time verification of Shiprocket's configured webhook x-api-key header."""
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided.strip(), expected.strip())


# Process-level token cache keyed by (base_url, email) so tokens (10-day TTL) are reused safely
_TOKEN_CACHE: dict[tuple[str, str], tuple[str, float]] = {}
_TOKEN_LOCK = threading.Lock()


def clear_shiprocket_token_cache() -> None:
    with _TOKEN_LOCK:
        _TOKEN_CACHE.clear()


class ShiprocketClient:
    def __init__(
        self,
        settings: Settings,
        transport: httpx.BaseTransport | None = None,
        *,
        max_retries: int = 2,
    ) -> None:
        self._email = settings.shiprocket_email.strip()
        self._password = settings.shiprocket_password.strip()
        self._webhook_token = settings.shiprocket_webhook_token.strip()
        self._base_url = settings.shiprocket_base_url.rstrip("/")
        self._pickup_location = settings.shiprocket_pickup_location.strip() or "Primary"
        self._pickup_postcode = settings.shiprocket_pickup_postcode.strip() or "400001"
        self._token_ttl = max(300, int(settings.shiprocket_token_ttl_seconds))
        self._transport = transport
        self._max_retries = max(0, max_retries)

    @property
    def is_configured(self) -> bool:
        return bool(self._email and self._password)

    @property
    def webhook_configured(self) -> bool:
        return bool(self._webhook_token)

    @property
    def pickup_location(self) -> str:
        return self._pickup_location

    @property
    def pickup_postcode(self) -> str:
        return self._pickup_postcode

    def _require_configured(self) -> None:
        if not self.is_configured:
            raise AppError(
                code="shiprocket_not_configured",
                message=(
                    "Shiprocket API user credentials are not configured on the backend. "
                    "Set SHIPROCKET_EMAIL and SHIPROCKET_PASSWORD in backend/.env."
                ),
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

    def _cache_key(self) -> tuple[str, str]:
        return (self._base_url, self._email.lower())

    def get_token(self, *, force_refresh: bool = False) -> str:
        self._require_configured()
        key = self._cache_key()
        now = time.time()

        if not force_refresh:
            with _TOKEN_LOCK:
                cached = _TOKEN_CACHE.get(key)
                if cached and cached[1] > now + 300:
                    return cached[0]

        try:
            with httpx.Client(timeout=15.0, transport=self._transport) as client:
                response = client.post(
                    f"{self._base_url}/auth/login",
                    json={"email": self._email, "password": self._password},
                )
        except httpx.HTTPError as exc:
            raise AppError(
                code="shiprocket_unreachable",
                message=f"Could not reach Shiprocket authentication API: {exc}",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if response.status_code >= 400:
            raise AppError(
                code="shiprocket_auth_failed",
                message="Shiprocket authentication failed. Check API user credentials.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )

        data = response.json()
        token = str(data.get("token") or "").strip()
        if not token:
            raise AppError(
                code="shiprocket_auth_failed",
                message="Shiprocket login response did not include a bearer token.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )

        # Tokens are valid for 10 days (864000s); cache with 5-min safety buffer on read
        expires_at = now + self._token_ttl
        with _TOKEN_LOCK:
            _TOKEN_CACHE[key] = (token, expires_at)
        return token

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_configured()
        url = f"{self._base_url}/{path.lstrip('/')}"
        did_refresh = False
        need_refresh = False
        attempt = 0

        while True:
            token = self.get_token(force_refresh=need_refresh)
            need_refresh = False
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }
            try:
                with httpx.Client(timeout=20.0, transport=self._transport) as client:
                    response = client.request(
                        method,
                        url,
                        headers=headers,
                        params=params,
                        json=json_body,
                    )
            except httpx.HTTPError as exc:
                if attempt < self._max_retries:
                    attempt += 1
                    time.sleep(0.05 * attempt)
                    continue
                raise AppError(
                    code="shiprocket_unreachable",
                    message=f"Could not reach Shiprocket API: {exc}",
                    status_code=status.HTTP_502_BAD_GATEWAY,
                ) from exc

            if response.status_code == 401 and not did_refresh:
                did_refresh = True
                need_refresh = True
                continue

            if response.status_code in RETRYABLE_STATUS_CODES and attempt < self._max_retries:
                attempt += 1
                time.sleep(0.05 * attempt)
                continue

            if response.status_code >= 400:
                detail = "Shiprocket API request failed."
                try:
                    err = response.json()
                    if isinstance(err, dict):
                        detail = str(err.get("message") or err.get("errors") or detail)
                except Exception:
                    pass
                raise AppError(
                    code="shiprocket_api_error",
                    message=detail[:400],
                    status_code=status.HTTP_502_BAD_GATEWAY,
                )

            if response.status_code == 204 or not response.content:
                return {}
            try:
                return dict(response.json())
            except Exception:
                return {}

    def get_pickup_locations(self) -> list[dict[str, Any]]:
        data = self._request("GET", "/settings/company/pickup")
        shipping = (data.get("data") or {}).get("shipping_address")
        if isinstance(shipping, list):
            return shipping
        return []

    def check_serviceability(
        self,
        *,
        pickup_postcode: str | None = None,
        delivery_postcode: str,
        weight_kg: float = 0.5,
        cod: bool = False,
    ) -> list[ShiprocketCourierOption]:
        data = self._request(
            "GET",
            "/courier/serviceability/",
            params={
                "pickup_postcode": (pickup_postcode or self._pickup_postcode).strip(),
                "delivery_postcode": delivery_postcode.strip(),
                "weight": round(max(0.1, weight_kg), 3),
                "cod": 1 if cod else 0,
            },
        )
        couriers = (data.get("data") or {}).get("available_courier_companies") or []
        options: list[ShiprocketCourierOption] = []
        for c in couriers:
            try:
                rate_inr = float(c.get("rate") or 0)
            except (TypeError, ValueError):
                rate_inr = 0.0
            est_raw = c.get("estimated_delivery_days")
            try:
                est_days = int(est_raw) if est_raw is not None and str(est_raw).strip() else None
            except (TypeError, ValueError):
                est_days = None
            options.append(
                ShiprocketCourierOption(
                    courier_company_id=int(c["courier_company_id"]),
                    courier_name=str(c.get("courier_name") or "Courier"),
                    rate_minor=max(0, round(rate_inr * 100)),
                    cod_available=bool(c.get("cod", 0)),
                    estimated_days=est_days,
                    etd=str(c["etd"]) if c.get("etd") else None,
                )
            )
        options.sort(key=lambda o: o.rate_minor)
        return options

    def create_adhoc_order(self, payload: dict[str, Any]) -> ShiprocketOrderResult:
        data = self._request("POST", "/orders/create/adhoc", json_body=payload)
        sr_order_id = data.get("order_id")
        sr_shipment_id = data.get("shipment_id")
        if not sr_order_id or not sr_shipment_id:
            raise AppError(
                code="shiprocket_invalid_response",
                message="Shiprocket did not return order_id and shipment_id.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )
        return ShiprocketOrderResult(
            shiprocket_order_id=str(sr_order_id),
            shiprocket_shipment_id=str(sr_shipment_id),
            status=str(data.get("status") or "NEW"),
            awb_code=str(data["awb_code"]) if data.get("awb_code") else None,
            courier_name=str(data["courier_name"]) if data.get("courier_name") else None,
        )

    def assign_awb(
        self, *, shipment_id: str | int, courier_id: int | None = None
    ) -> ShiprocketAwbResult:
        body: dict[str, Any] = {"shipment_id": shipment_id}
        if courier_id is not None:
            body["courier_id"] = courier_id
        data = self._request("POST", "/courier/assign/awb", json_body=body)
        resp = data.get("response") or {}
        inner = resp.get("data") or data
        awb = str(inner.get("awb_code") or "").strip()
        if not awb:
            raise AppError(
                code="shiprocket_awb_failed",
                message=str(data.get("message") or "Shiprocket did not assign an AWB code."),
                status_code=status.HTTP_502_BAD_GATEWAY,
            )
        return ShiprocketAwbResult(
            awb_code=awb,
            courier_company_id=(
                str(inner["courier_company_id"]) if inner.get("courier_company_id") else None
            ),
            courier_name=str(inner["courier_name"]) if inner.get("courier_name") else None,
            pickup_scheduled_date=(
                str(inner["pickup_scheduled_date"]) if inner.get("pickup_scheduled_date") else None
            ),
        )

    def generate_label(self, shipment_ids: list[int | str]) -> str:
        data = self._request(
            "POST", "/courier/generate/label", json_body={"shipment_id": shipment_ids}
        )
        label_url = str(data.get("label_url") or "").strip()
        if not label_url:
            raise AppError(
                code="shiprocket_label_failed",
                message=str(data.get("response") or "Shiprocket did not return a label URL."),
                status_code=status.HTTP_502_BAD_GATEWAY,
            )
        return label_url

    def request_pickup(self, shipment_ids: list[int | str]) -> dict[str, Any]:
        return self._request(
            "POST", "/courier/generate/pickup", json_body={"shipment_id": shipment_ids}
        )

    def _parse_tracking_response(
        self, data: dict[str, Any], *, fallback_awb: str | None = None
    ) -> ShiprocketTrackingResult:
        td = data.get("tracking_data") or {}
        shipment_track = (td.get("shipment_track") or [{}])[0] or {}
        activities = td.get("shipment_track_activities") or []
        scans: list[ShiprocketTrackingScan] = []
        for a in activities:
            scans.append(
                ShiprocketTrackingScan(
                    timestamp_raw=str(a.get("date") or ""),
                    status_code=str(a.get("sr-status") or a.get("status") or "") or None,
                    status_label=str(
                        a.get("sr-status-label") or a.get("activity") or "Status Update"
                    ),
                    location=str(a.get("location")) if a.get("location") else None,
                    description=str(a.get("activity")) if a.get("activity") else None,
                )
            )
        return ShiprocketTrackingResult(
            awb_code=str(shipment_track.get("awb_code") or fallback_awb or "") or None,
            current_status=str(
                shipment_track.get("current_status") or td.get("track_status") or "UNKNOWN"
            ),
            courier_name=(
                str(shipment_track["courier_name"]) if shipment_track.get("courier_name") else None
            ),
            tracking_url=str(td["track_url"]) if td.get("track_url") else None,
            etd=str(shipment_track["edd"]) if shipment_track.get("edd") else None,
            scans=scans,
        )

    def track_by_awb(self, awb_code: str) -> ShiprocketTrackingResult:
        data = self._request("GET", f"/courier/track/awb/{awb_code.strip()}")
        return self._parse_tracking_response(data, fallback_awb=awb_code)

    def track_by_shipment(self, shipment_id: str | int) -> ShiprocketTrackingResult:
        data = self._request("GET", f"/courier/track/shipment/{shipment_id}")
        return self._parse_tracking_response(data)

    def cancel_orders(self, order_ids: list[str | int]) -> dict[str, Any]:
        return self._request("POST", "/orders/cancel", json_body={"ids": order_ids})

    def cancel_shipments_by_awb(self, awbs: list[str]) -> dict[str, Any]:
        return self._request("POST", "/orders/cancel/shipment/awbs", json_body={"awbs": awbs})

    def create_return_order(self, payload: dict[str, Any]) -> ShiprocketOrderResult:
        data = self._request("POST", "/orders/create/return", json_body=payload)
        sr_order_id = data.get("order_id")
        sr_shipment_id = data.get("shipment_id")
        if not sr_order_id or not sr_shipment_id:
            raise AppError(
                code="shiprocket_return_failed",
                message="Shiprocket did not return return order_id and shipment_id.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )
        return ShiprocketOrderResult(
            shiprocket_order_id=str(sr_order_id),
            shiprocket_shipment_id=str(sr_shipment_id),
            status=str(data.get("status") or "RETURN INITIATED"),
        )
