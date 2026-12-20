"""Shiprocket shipment lifecycle, tracking sync, webhook processing, returns, and NDR."""

import hashlib
import json
import re
from datetime import UTC, datetime
from math import ceil
from typing import Any
from uuid import UUID

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.integrations.shiprocket_client import (
    ShiprocketClient,
    ShiprocketTrackingResult,
    verify_shiprocket_webhook_token,
)
from app.models.auth import User
from app.models.content_ops import AdminActivityLog
from app.models.orders import (
    Order,
    OrderItem,
    OrderStatusHistory,
    ReturnRequest,
    Shipment,
    ShipmentItem,
    ShipmentTrackingEvent,
    ShipmentWebhookEvent,
)
from app.schemas.shipping import (
    AssignAwbRequest,
    CancelShipmentRequest,
    CourierOptionResponse,
    CourierServiceabilityResponse,
    CreateReturnShipmentRequest,
    CreateShipmentRequest,
    FailedDeliveryNoteRequest,
    OrderTrackingResponse,
    ShipmentDetailResponse,
    ShipmentListResponse,
    ShipmentTrackingEventResponse,
    ShipmentWebhookEventListResponse,
    ShipmentWebhookEventResponse,
    ShippingConfigResponse,
    ShiprocketWebhookAckResponse,
)
from app.schemas.storefront import PaginationMeta
from app.services.order_service import verify_guest_order_token

PINCODE_REGEX = re.compile(r"^\d{6}$")
SENSITIVE_KEYS = {"password", "token", "authorization", "api_key", "x-api-key"}


def _sanitize(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _sanitize(v) for k, v in value.items() if str(k).lower() not in SENSITIVE_KEYS}
    if isinstance(value, list):
        return [_sanitize(i) for i in value]
    return value


def _parse_ts(raw: str | None) -> datetime:
    if not raw:
        return datetime.now(UTC)
    text = raw.strip()
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%dT%H:%M:%SZ",
        "%d-%m-%Y %H:%M:%S",
        "%Y-%m-%d",
    ):
        try:
            dt = datetime.strptime(text, fmt)
            return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    except ValueError:
        return datetime.now(UTC)


def _split_name(full_name: str) -> tuple[str, str]:
    parts = (full_name or "Customer").strip().split(None, 1)
    first = parts[0] if parts else "Customer"
    last = parts[1] if len(parts) > 1 else ""
    return first, last


def _map_shiprocket_status(raw_status: str) -> tuple[str | None, bool]:
    """Map Shiprocket status label to (internal_shipment_status, is_failed_delivery)."""
    s = (raw_status or "").strip().lower()
    if not s:
        return None, False
    if "undelivered" in s or "failed delivery" in s or "delivery failed" in s or "ndr" in s:
        return "out_for_delivery", True
    if "rto" in s or "return to origin" in s:
        return "rto", False
    if "cancel" in s:
        return "cancelled", False
    if "delivered" in s and "out for" not in s and "un" not in s:
        return "delivered", False
    if "out for delivery" in s or "ofd" == s:
        return "out_for_delivery", False
    if "in transit" in s or "in-transit" in s or "reached" in s or "hub" in s:
        return "in_transit", False
    if "picked" in s or "pick up" in s or "shipped" in s:
        return "picked_up", False
    if "label" in s:
        return "label_generated", False
    if "ready to ship" in s or "awb" in s or "pickup scheduled" in s:
        return "ready_to_ship", False
    return None, False


def _deterministic_event_id(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("|".join(parts).encode()).hexdigest()[:32]
    return f"{prefix}:{digest}"


class ShippingService:
    def __init__(self, settings: Settings, client: ShiprocketClient | None = None) -> None:
        self._settings = settings
        self._client = client or ShiprocketClient(settings)

    def get_shipping_config(self) -> ShippingConfigResponse:
        return ShippingConfigResponse(
            provider="shiprocket",
            configured=self._client.is_configured,
            webhook_configured=self._client.webhook_configured,
            pickup_location=self._client.pickup_location,
            pickup_postcode=self._client.pickup_postcode,
            default_weight_grams=self._settings.shiprocket_default_weight_grams,
        )

    def _build_shipment_detail(
        self, db: Session, s: Shipment, order_number: str
    ) -> ShipmentDetailResponse:
        events = list(
            db.scalars(
                select(ShipmentTrackingEvent)
                .where(ShipmentTrackingEvent.shipment_id == s.id)
                .order_by(ShipmentTrackingEvent.event_timestamp.desc())
            ).all()
        )
        meta = dict(s.metadata_json or {})
        return ShipmentDetailResponse(
            id=s.id,
            order_id=s.order_id,
            order_number=order_number,
            provider=s.provider,
            direction=str(meta.get("direction") or "forward"),
            shiprocket_order_id=s.shiprocket_order_id,
            shiprocket_shipment_id=s.shiprocket_shipment_id,
            awb_code=s.awb_code,
            courier_name=s.courier_name,
            courier_company_id=s.courier_company_id,
            tracking_url=s.tracking_url,
            label_url=s.label_url,
            shipping_cost_minor=s.shipping_cost_minor,
            weight_grams=s.weight_grams,
            status=s.status,
            estimated_delivery_at=s.estimated_delivery_at,
            shipped_at=s.shipped_at,
            delivered_at=s.delivered_at,
            ndr_reason=str(meta["ndr_reason"]) if meta.get("ndr_reason") else None,
            pickup_scheduled_date=(
                str(meta["pickup_scheduled_date"]) if meta.get("pickup_scheduled_date") else None
            ),
            metadata_json=_sanitize(meta),
            created_at=s.created_at,
            updated_at=s.updated_at,
            tracking_events=[
                ShipmentTrackingEventResponse(
                    id=e.id,
                    external_event_id=e.external_event_id,
                    status_code=e.status_code,
                    status_label=e.status_label,
                    location=e.location,
                    description=e.description,
                    event_timestamp=e.event_timestamp,
                )
                for e in events
            ],
        )

    def check_courier_serviceability(
        self,
        *,
        delivery_postcode: str,
        weight_grams: int | None = None,
        cod: bool = False,
        pickup_postcode: str | None = None,
    ) -> CourierServiceabilityResponse:
        pin = delivery_postcode.strip()
        origin = (pickup_postcode or self._client.pickup_postcode).strip()
        weight_g = weight_grams or self._settings.shiprocket_default_weight_grams

        if not PINCODE_REGEX.match(pin) or pin.startswith("0"):
            return CourierServiceabilityResponse(
                pickup_postcode=origin,
                delivery_postcode=pin,
                weight_grams=weight_g,
                cod=cod,
                serviceable=False,
                source="validation",
                recommended_shipping_minor=0,
                couriers=[],
                message="Please enter a valid 6-digit Indian pincode.",
            )

        if self._client.is_configured:
            options = self._client.check_serviceability(
                pickup_postcode=origin,
                delivery_postcode=pin,
                weight_kg=weight_g / 1000.0,
                cod=cod,
            )
            if not options:
                return CourierServiceabilityResponse(
                    pickup_postcode=origin,
                    delivery_postcode=pin,
                    weight_grams=weight_g,
                    cod=cod,
                    serviceable=False,
                    source="shiprocket",
                    recommended_shipping_minor=0,
                    couriers=[],
                    message=f"No Shiprocket couriers currently serve pincode {pin}.",
                )
            cheapest = options[0]
            return CourierServiceabilityResponse(
                pickup_postcode=origin,
                delivery_postcode=pin,
                weight_grams=weight_g,
                cod=cod,
                serviceable=True,
                source="shiprocket",
                recommended_shipping_minor=cheapest.rate_minor,
                couriers=[
                    CourierOptionResponse(
                        courier_company_id=o.courier_company_id,
                        courier_name=o.courier_name,
                        rate_minor=o.rate_minor,
                        cod_available=o.cod_available,
                        estimated_days=o.estimated_days,
                        etd=o.etd,
                    )
                    for o in options
                ],
                message=f"{len(options)} Shiprocket courier(s) available for pincode {pin}.",
            )

        # Honest fallback when Shiprocket credentials are not configured
        metro_prefixes = {"11", "40", "56", "60", "50", "70", "41", "38", "30"}
        is_metro = pin[:2] in metro_prefixes
        base_rate = 14900 if is_metro else 19900
        return CourierServiceabilityResponse(
            pickup_postcode=origin,
            delivery_postcode=pin,
            weight_grams=weight_g,
            cod=cod,
            serviceable=True,
            source="standard_rules",
            recommended_shipping_minor=base_rate,
            couriers=[],
            message=(
                f"Estimated delivery to {pin} (standard rules; configure Shiprocket API "
                "credentials for live courier rates)."
            ),
        )

    def get_pickup_locations(self) -> list[dict[str, Any]]:
        if not self._client.is_configured:
            return [
                {
                    "pickup_location": self._client.pickup_location,
                    "pin_code": self._client.pickup_postcode,
                    "source": "env_default",
                }
            ]
        return self._client.get_pickup_locations()

    def create_shipment(
        self,
        db: Session,
        payload: CreateShipmentRequest,
        *,
        actor_id: UUID,
    ) -> ShipmentDetailResponse:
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
        if order.status in {"cancelled", "refunded", "delivered"}:
            raise AppError(
                code="order_not_shippable",
                message=f"Cannot create a shipment for an order in '{order.status}' status.",
                status_code=status.HTTP_409_CONFLICT,
            )

        # Prevent duplicate forward shipments
        existing = list(
            db.scalars(
                select(Shipment).where(
                    Shipment.order_id == order.id,
                    Shipment.status != "cancelled",
                )
            ).all()
        )
        for sh in existing:
            direction = str((sh.metadata_json or {}).get("direction") or "forward")
            if direction == "forward":
                raise AppError(
                    code="shipment_already_exists",
                    message=(
                        f"Order #{order.order_number} already has an active shipment "
                        f"({sh.shiprocket_shipment_id or sh.id})."
                    ),
                    status_code=status.HTTP_409_CONFLICT,
                )

        items = list(db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all())
        if not items:
            raise AppError(
                code="order_empty",
                message="Order contains no items to ship.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        ship_addr = dict(order.shipping_address_snapshot or {})
        bill_addr = dict(order.billing_address_snapshot or ship_addr)
        bf, bl = _split_name(str(bill_addr.get("recipient_name") or "Customer"))
        sf, sl = _split_name(str(ship_addr.get("recipient_name") or "Customer"))

        weight_g = payload.weight_grams or self._settings.shiprocket_default_weight_grams
        length_cm = payload.length_cm or self._settings.shiprocket_default_length_cm
        breadth_cm = payload.breadth_cm or self._settings.shiprocket_default_breadth_cm
        height_cm = payload.height_cm or self._settings.shiprocket_default_height_cm
        pickup_loc = (payload.pickup_location or self._client.pickup_location).strip()

        is_cod = order.payment_status != "paid" and order.status == "confirmed"
        email = order.guest_email or "orders@midknightcipher.example"
        if order.user_id is not None:
            owner = db.scalar(select(User).where(User.id == order.user_id))
            if owner is not None:
                email = owner.email

        sr_payload: dict[str, Any] = {
            "order_id": order.order_number,
            "order_date": (order.placed_at or order.created_at).strftime("%Y-%m-%d %H:%M"),
            "pickup_location": pickup_loc,
            "billing_customer_name": bf,
            "billing_last_name": bl,
            "billing_address": str(bill_addr.get("line1") or ""),
            "billing_address_2": str(bill_addr.get("line2") or ""),
            "billing_city": str(bill_addr.get("city") or ""),
            "billing_pincode": str(bill_addr.get("postal_code") or ""),
            "billing_state": str(bill_addr.get("state") or ""),
            "billing_country": "India"
            if bill_addr.get("country_code", "IN") == "IN"
            else str(bill_addr.get("country_code")),
            "billing_email": email,
            "billing_phone": str(bill_addr.get("phone") or ""),
            "shipping_is_billing": ship_addr == bill_addr,
            "shipping_customer_name": sf,
            "shipping_last_name": sl,
            "shipping_address": str(ship_addr.get("line1") or ""),
            "shipping_address_2": str(ship_addr.get("line2") or ""),
            "shipping_city": str(ship_addr.get("city") or ""),
            "shipping_pincode": str(ship_addr.get("postal_code") or ""),
            "shipping_country": "India"
            if ship_addr.get("country_code", "IN") == "IN"
            else str(ship_addr.get("country_code")),
            "shipping_state": str(ship_addr.get("state") or ""),
            "shipping_email": email,
            "shipping_phone": str(ship_addr.get("phone") or ""),
            "order_items": [
                {
                    "name": i.product_name_snapshot[:120],
                    "sku": i.sku_snapshot,
                    "units": i.quantity,
                    "selling_price": round(i.unit_price_minor / 100.0, 2),
                    "discount": round(i.discount_minor / 100.0, 2),
                }
                for i in items
            ],
            "payment_method": "COD" if is_cod else "Prepaid",
            "shipping_charges": round(order.shipping_minor / 100.0, 2),
            "total_discount": round(order.discount_minor / 100.0, 2),
            "sub_total": round(order.subtotal_minor / 100.0, 2),
            "length": length_cm,
            "breadth": breadth_cm,
            "height": height_cm,
            "weight": round(weight_g / 1000.0, 3),
        }

        sr_res = self._client.create_adhoc_order(sr_payload)

        shipment = Shipment(
            order_id=order.id,
            provider="shiprocket",
            shiprocket_order_id=sr_res.shiprocket_order_id,
            shiprocket_shipment_id=sr_res.shiprocket_shipment_id,
            awb_code=sr_res.awb_code,
            courier_name=sr_res.courier_name,
            shipping_cost_minor=order.shipping_minor,
            weight_grams=weight_g,
            status="pending",
            metadata_json={
                "direction": "forward",
                "pickup_location": pickup_loc,
                "dimensions_cm": {"length": length_cm, "breadth": breadth_cm, "height": height_cm},
                "shiprocket_status": sr_res.status,
            },
        )
        db.add(shipment)
        db.flush()

        for oi in items:
            db.add(ShipmentItem(shipment_id=shipment.id, order_item_id=oi.id, quantity=oi.quantity))

        db.add(
            ShipmentTrackingEvent(
                shipment_id=shipment.id,
                external_event_id=f"create:{sr_res.shiprocket_shipment_id}",
                status_code="CREATED",
                status_label="Shipment Created",
                description=f"Created in Shiprocket (ID {sr_res.shiprocket_shipment_id}).",
                event_timestamp=datetime.now(UTC),
            )
        )

        if order.status == "confirmed":
            order.status = "processing"
            order.fulfillment_status = "processing"
            db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status="confirmed",
                    to_status="processing",
                    note=f"Shiprocket shipment {sr_res.shiprocket_shipment_id} created.",
                    changed_by=actor_id,
                )
            )

        db.add(
            AdminActivityLog(
                actor_user_id=actor_id,
                action="shipment.created",
                entity_type="shipment",
                entity_id=shipment.id,
                changes_json={
                    "order_number": order.order_number,
                    "shiprocket_order_id": sr_res.shiprocket_order_id,
                    "shiprocket_shipment_id": sr_res.shiprocket_shipment_id,
                },
            )
        )
        db.commit()
        db.refresh(shipment)
        return self._build_shipment_detail(db, shipment, order.order_number)

    def _get_locked_shipment_and_order(
        self, db: Session, shipment_id: UUID
    ) -> tuple[Shipment, Order]:
        shipment = db.scalar(select(Shipment).where(Shipment.id == shipment_id).with_for_update())
        if shipment is None:
            raise AppError(
                code="shipment_not_found",
                message="Shipment not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        order = db.scalar(select(Order).where(Order.id == shipment.order_id).with_for_update())
        if order is None:
            raise AppError(
                code="order_not_found",
                message="Associated order not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return shipment, order

    def assign_awb(
        self,
        db: Session,
        shipment_id: UUID,
        payload: AssignAwbRequest,
        *,
        actor_id: UUID,
    ) -> ShipmentDetailResponse:
        shipment, order = self._get_locked_shipment_and_order(db, shipment_id)
        if shipment.status in {"cancelled", "delivered"}:
            raise AppError(
                code="shipment_invalid_state",
                message=f"Cannot assign AWB for shipment in '{shipment.status}' status.",
                status_code=status.HTTP_409_CONFLICT,
            )
        if shipment.awb_code:
            raise AppError(
                code="awb_already_assigned",
                message=f"Shipment already has AWB {shipment.awb_code}.",
                status_code=status.HTTP_409_CONFLICT,
            )
        if not shipment.shiprocket_shipment_id:
            raise AppError(
                code="missing_shiprocket_id",
                message="Shipment is missing a Shiprocket shipment_id.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        res = self._client.assign_awb(
            shipment_id=shipment.shiprocket_shipment_id, courier_id=payload.courier_id
        )
        shipment.awb_code = res.awb_code
        shipment.courier_name = res.courier_name
        shipment.courier_company_id = res.courier_company_id
        shipment.tracking_url = f"https://shiprocket.co/tracking/{res.awb_code}"
        shipment.status = "ready_to_ship"
        meta = dict(shipment.metadata_json or {})
        if res.pickup_scheduled_date:
            meta["pickup_scheduled_date"] = res.pickup_scheduled_date
        shipment.metadata_json = meta

        db.add(
            ShipmentTrackingEvent(
                shipment_id=shipment.id,
                external_event_id=f"awb:{res.awb_code}",
                status_code="AWB_ASSIGNED",
                status_label="Courier Assigned & AWB Generated",
                description=f"Assigned {res.courier_name or 'courier'} (AWB {res.awb_code}).",
                event_timestamp=datetime.now(UTC),
            )
        )
        db.add(
            AdminActivityLog(
                actor_user_id=actor_id,
                action="shipment.awb_assigned",
                entity_type="shipment",
                entity_id=shipment.id,
                changes_json={"awb_code": res.awb_code, "courier_name": res.courier_name},
            )
        )
        db.commit()
        db.refresh(shipment)
        return self._build_shipment_detail(db, shipment, order.order_number)

    def generate_label(
        self, db: Session, shipment_id: UUID, *, actor_id: UUID
    ) -> ShipmentDetailResponse:
        shipment, order = self._get_locked_shipment_and_order(db, shipment_id)
        if not shipment.shiprocket_shipment_id:
            raise AppError(
                code="missing_shiprocket_id",
                message="Shipment is missing a Shiprocket shipment_id.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        label_url = self._client.generate_label([shipment.shiprocket_shipment_id])
        shipment.label_url = label_url
        if shipment.status in {"pending", "ready_to_ship"}:
            shipment.status = "label_generated"
        db.add(
            AdminActivityLog(
                actor_user_id=actor_id,
                action="shipment.label_generated",
                entity_type="shipment",
                entity_id=shipment.id,
                changes_json={"label_url": label_url},
            )
        )
        db.commit()
        db.refresh(shipment)
        return self._build_shipment_detail(db, shipment, order.order_number)

    def request_pickup(
        self, db: Session, shipment_id: UUID, *, actor_id: UUID
    ) -> ShipmentDetailResponse:
        shipment, order = self._get_locked_shipment_and_order(db, shipment_id)
        if not shipment.shiprocket_shipment_id or not shipment.awb_code:
            raise AppError(
                code="awb_required",
                message="Assign an AWB before scheduling a Shiprocket pickup.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        res = self._client.request_pickup([shipment.shiprocket_shipment_id])
        resp_obj = res.get("response") or {}
        pickup_date = str(
            resp_obj.get("pickup_scheduled_date") or res.get("pickup_scheduled_date") or ""
        ).strip()
        meta = dict(shipment.metadata_json or {})
        if pickup_date:
            meta["pickup_scheduled_date"] = pickup_date
        meta["pickup_requested"] = True
        shipment.metadata_json = meta

        ext_id = _deterministic_event_id(
            "pickup", str(shipment.id), pickup_date or datetime.now(UTC).strftime("%Y-%m-%d")
        )
        if (
            db.scalar(
                select(ShipmentTrackingEvent.id).where(
                    ShipmentTrackingEvent.shipment_id == shipment.id,
                    ShipmentTrackingEvent.external_event_id == ext_id,
                )
            )
            is None
        ):
            db.add(
                ShipmentTrackingEvent(
                    shipment_id=shipment.id,
                    external_event_id=ext_id,
                    status_code="PICKUP_SCHEDULED",
                    status_label="Pickup Requested",
                    description=(
                        f"Courier pickup scheduled ({pickup_date or 'pending confirmation'})."
                    ),
                    event_timestamp=datetime.now(UTC),
                )
            )
        db.add(
            AdminActivityLog(
                actor_user_id=actor_id,
                action="shipment.pickup_requested",
                entity_type="shipment",
                entity_id=shipment.id,
                changes_json={"pickup_scheduled_date": pickup_date or None},
            )
        )
        db.commit()
        db.refresh(shipment)
        return self._build_shipment_detail(db, shipment, order.order_number)

    def _apply_tracking_update(
        self,
        db: Session,
        *,
        shipment: Shipment,
        order: Order,
        tracking: ShiprocketTrackingResult,
        source_label: str,
    ) -> None:
        now = datetime.now(UTC)
        if tracking.courier_name and not shipment.courier_name:
            shipment.courier_name = tracking.courier_name
        if tracking.tracking_url:
            shipment.tracking_url = tracking.tracking_url
        if tracking.etd:
            shipment.estimated_delivery_at = _parse_ts(tracking.etd)

        mapped_status, is_ndr = _map_shiprocket_status(tracking.current_status)
        meta = dict(shipment.metadata_json or {})
        meta["last_tracking_status"] = tracking.current_status
        if is_ndr:
            meta["ndr_reason"] = tracking.current_status
            meta["delivery_failed"] = True
        elif mapped_status == "delivered":
            meta["delivery_failed"] = False
            meta.pop("ndr_reason", None)
        shipment.metadata_json = meta

        direction = str(meta.get("direction") or "forward")
        if mapped_status and shipment.status != "cancelled":
            shipment.status = mapped_status
            if (
                mapped_status in {"picked_up", "in_transit", "out_for_delivery"}
                and not shipment.shipped_at
            ):
                shipment.shipped_at = now
                if direction == "forward" and order.status in {"confirmed", "processing"}:
                    prev = order.status
                    order.status = "shipped"
                    order.fulfillment_status = "shipped"
                    db.add(
                        OrderStatusHistory(
                            order_id=order.id,
                            from_status=prev,
                            to_status="shipped",
                            note=(
                                f"Order shipped via {shipment.courier_name or 'Shiprocket'} "
                                f"({source_label})."
                            ),
                        )
                    )
            elif mapped_status == "delivered":
                shipment.delivered_at = shipment.delivered_at or now
                if direction == "forward" and order.status != "delivered":
                    prev = order.status
                    order.status = "delivered"
                    order.fulfillment_status = "delivered"
                    db.add(
                        OrderStatusHistory(
                            order_id=order.id,
                            from_status=prev,
                            to_status="delivered",
                            note=f"Delivery verified by {source_label}.",
                        )
                    )

        for scan in tracking.scans:
            ext_id = _deterministic_event_id(
                "scan",
                str(shipment.id),
                scan.timestamp_raw,
                scan.status_label,
                scan.location or "",
            )
            exists = db.scalar(
                select(ShipmentTrackingEvent.id).where(
                    ShipmentTrackingEvent.shipment_id == shipment.id,
                    ShipmentTrackingEvent.external_event_id == ext_id,
                )
            )
            if exists is None:
                db.add(
                    ShipmentTrackingEvent(
                        shipment_id=shipment.id,
                        external_event_id=ext_id,
                        status_code=scan.status_code,
                        status_label=scan.status_label[:120],
                        location=scan.location,
                        description=scan.description,
                        event_timestamp=_parse_ts(scan.timestamp_raw),
                        raw_payload_json={
                            "date": scan.timestamp_raw,
                            "status_code": scan.status_code,
                            "location": scan.location,
                        },
                    )
                )

    def sync_tracking(
        self, db: Session, shipment_id: UUID, *, actor_id: UUID | None = None
    ) -> ShipmentDetailResponse:
        shipment, order = self._get_locked_shipment_and_order(db, shipment_id)
        if shipment.awb_code:
            tracking = self._client.track_by_awb(shipment.awb_code)
        elif shipment.shiprocket_shipment_id:
            tracking = self._client.track_by_shipment(shipment.shiprocket_shipment_id)
        else:
            raise AppError(
                code="tracking_unavailable",
                message="Shipment has no AWB or Shiprocket shipment ID to track yet.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        self._apply_tracking_update(
            db,
            shipment=shipment,
            order=order,
            tracking=tracking,
            source_label="Shiprocket Tracking API",
        )
        if actor_id is not None:
            db.add(
                AdminActivityLog(
                    actor_user_id=actor_id,
                    action="shipment.tracking_synced",
                    entity_type="shipment",
                    entity_id=shipment.id,
                    changes_json={"current_status": tracking.current_status},
                )
            )
        db.commit()
        db.refresh(shipment)
        return self._build_shipment_detail(db, shipment, order.order_number)

    def record_failed_delivery_note(
        self,
        db: Session,
        shipment_id: UUID,
        payload: FailedDeliveryNoteRequest,
        *,
        actor_id: UUID,
    ) -> ShipmentDetailResponse:
        shipment, order = self._get_locked_shipment_and_order(db, shipment_id)
        if shipment.status in {"delivered", "cancelled"}:
            raise AppError(
                code="shipment_invalid_state",
                message=f"Cannot record failed delivery for '{shipment.status}' shipment.",
                status_code=status.HTTP_409_CONFLICT,
            )
        meta = dict(shipment.metadata_json or {})
        meta["delivery_failed"] = True
        meta["ndr_reason"] = payload.reason.strip()
        shipment.metadata_json = meta

        db.add(
            ShipmentTrackingEvent(
                shipment_id=shipment.id,
                external_event_id=_deterministic_event_id(
                    "ndr", str(shipment.id), payload.reason, datetime.now(UTC).isoformat()
                ),
                status_code="NDR",
                status_label="Failed Delivery Attempt",
                location=payload.location,
                description=payload.reason.strip(),
                event_timestamp=datetime.now(UTC),
            )
        )
        db.add(
            AdminActivityLog(
                actor_user_id=actor_id,
                action="shipment.failed_delivery_logged",
                entity_type="shipment",
                entity_id=shipment.id,
                changes_json={"reason": payload.reason.strip()},
            )
        )
        db.commit()
        db.refresh(shipment)
        return self._build_shipment_detail(db, shipment, order.order_number)

    def cancel_shipment(
        self,
        db: Session,
        shipment_id: UUID,
        payload: CancelShipmentRequest,
        *,
        actor_id: UUID,
    ) -> ShipmentDetailResponse:
        shipment, order = self._get_locked_shipment_and_order(db, shipment_id)
        if shipment.status in {"delivered", "cancelled"}:
            raise AppError(
                code="shipment_not_cancellable",
                message=f"Shipment cannot be cancelled while in '{shipment.status}' status.",
                status_code=status.HTTP_409_CONFLICT,
            )

        if shipment.awb_code and self._client.is_configured:
            self._client.cancel_shipments_by_awb([shipment.awb_code])
        elif shipment.shiprocket_order_id and self._client.is_configured:
            self._client.cancel_orders([shipment.shiprocket_order_id])

        shipment.status = "cancelled"
        db.add(
            ShipmentTrackingEvent(
                shipment_id=shipment.id,
                external_event_id=_deterministic_event_id(
                    "cancel", str(shipment.id), datetime.now(UTC).isoformat()
                ),
                status_code="CANCELLED",
                status_label="Shipment Cancelled",
                description=payload.reason or "Shipment cancelled by admin.",
                event_timestamp=datetime.now(UTC),
            )
        )
        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=order.status,
                to_status=order.status,
                note=payload.reason or f"Shipment {shipment.awb_code or shipment.id} cancelled.",
                changed_by=actor_id,
            )
        )
        db.add(
            AdminActivityLog(
                actor_user_id=actor_id,
                action="shipment.cancelled",
                entity_type="shipment",
                entity_id=shipment.id,
                changes_json={"reason": payload.reason},
            )
        )
        db.commit()
        db.refresh(shipment)
        return self._build_shipment_detail(db, shipment, order.order_number)

    def create_return_shipment(
        self,
        db: Session,
        payload: CreateReturnShipmentRequest,
        *,
        actor_id: UUID,
    ) -> ShipmentDetailResponse:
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
        if order.status != "delivered":
            raise AppError(
                code="return_not_eligible",
                message="Return shipments can only be created for delivered orders.",
                status_code=status.HTTP_409_CONFLICT,
            )

        existing = list(
            db.scalars(
                select(Shipment).where(
                    Shipment.order_id == order.id, Shipment.status != "cancelled"
                )
            ).all()
        )
        for sh in existing:
            if (sh.metadata_json or {}).get("direction") == "return":
                raise AppError(
                    code="return_shipment_already_exists",
                    message=f"Order #{order.order_number} already has an active return shipment.",
                    status_code=status.HTTP_409_CONFLICT,
                )

        items = list(db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all())
        ship_addr = dict(order.shipping_address_snapshot or {})
        pf, pl = _split_name(str(ship_addr.get("recipient_name") or "Customer"))
        weight_g = payload.weight_grams or self._settings.shiprocket_default_weight_grams
        length_cm = payload.length_cm or self._settings.shiprocket_default_length_cm
        breadth_cm = payload.breadth_cm or self._settings.shiprocket_default_breadth_cm
        height_cm = payload.height_cm or self._settings.shiprocket_default_height_cm

        email = order.guest_email or "returns@midknightcipher.example"
        if order.user_id is not None:
            owner = db.scalar(select(User).where(User.id == order.user_id))
            if owner is not None:
                email = owner.email

        ret_order_ref = f"RET-{order.order_number}"
        sr_payload = {
            "order_id": ret_order_ref,
            "order_date": datetime.now(UTC).strftime("%Y-%m-%d"),
            "pickup_customer_name": pf,
            "pickup_last_name": pl,
            "pickup_address": str(ship_addr.get("line1") or ""),
            "pickup_address_2": str(ship_addr.get("line2") or ""),
            "pickup_city": str(ship_addr.get("city") or ""),
            "pickup_state": str(ship_addr.get("state") or ""),
            "pickup_country": "India",
            "pickup_pincode": str(ship_addr.get("postal_code") or ""),
            "pickup_email": email,
            "pickup_phone": str(ship_addr.get("phone") or ""),
            "shipping_customer_name": "MIDKNIGHT CIPHER Warehouse",
            "shipping_last_name": "",
            "shipping_address": self._client.pickup_location,
            "shipping_city": "Mumbai",
            "shipping_state": "Maharashtra",
            "shipping_country": "India",
            "shipping_pincode": self._client.pickup_postcode,
            "shipping_email": email,
            "shipping_phone": str(ship_addr.get("phone") or ""),
            "order_items": [
                {
                    "name": i.product_name_snapshot[:120],
                    "sku": i.sku_snapshot,
                    "units": i.quantity,
                    "selling_price": round(i.unit_price_minor / 100.0, 2),
                }
                for i in items
            ],
            "payment_method": "PREPAID",
            "sub_total": round(order.subtotal_minor / 100.0, 2),
            "length": length_cm,
            "breadth": breadth_cm,
            "height": height_cm,
            "weight": round(weight_g / 1000.0, 3),
        }

        sr_res = self._client.create_return_order(sr_payload)

        ret_req = ReturnRequest(
            return_number=ret_order_ref[:32],
            order_id=order.id,
            user_id=order.user_id,
            status="pickup_scheduled",
            reason=payload.reason.strip(),
            requested_at=datetime.now(UTC),
        )
        db.add(ret_req)
        db.flush()

        shipment = Shipment(
            order_id=order.id,
            provider="shiprocket",
            shiprocket_order_id=sr_res.shiprocket_order_id,
            shiprocket_shipment_id=sr_res.shiprocket_shipment_id,
            weight_grams=weight_g,
            status="pending",
            metadata_json={
                "direction": "return",
                "return_id": str(ret_req.id),
                "return_number": ret_req.return_number,
                "reason": payload.reason.strip(),
            },
        )
        db.add(shipment)
        db.flush()

        db.add(
            ShipmentTrackingEvent(
                shipment_id=shipment.id,
                external_event_id=f"return_create:{sr_res.shiprocket_shipment_id}",
                status_code="RETURN_INITIATED",
                status_label="Return Shipment Created",
                description=f"Reverse pickup initiated: {payload.reason.strip()}",
                event_timestamp=datetime.now(UTC),
            )
        )
        db.add(
            AdminActivityLog(
                actor_user_id=actor_id,
                action="shipment.return_created",
                entity_type="shipment",
                entity_id=shipment.id,
                changes_json={
                    "order_number": order.order_number,
                    "shiprocket_order_id": sr_res.shiprocket_order_id,
                    "reason": payload.reason.strip(),
                },
            )
        )
        db.commit()
        db.refresh(shipment)
        return self._build_shipment_detail(db, shipment, order.order_number)

    def handle_shiprocket_webhook(
        self, db: Session, *, raw_body: bytes, x_api_key: str | None
    ) -> ShiprocketWebhookAckResponse:
        expected_token = self._settings.shiprocket_webhook_token.strip()
        if not expected_token:
            raise AppError(
                code="shiprocket_webhook_not_configured",
                message="SHIPROCKET_WEBHOOK_TOKEN is not configured on the backend.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if not verify_shiprocket_webhook_token(x_api_key, expected_token):
            raise AppError(
                code="invalid_shiprocket_webhook_token",
                message="Webhook authentication failed.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise AppError(
                code="invalid_webhook_payload",
                message="Webhook body must be valid JSON.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc

        awb = str(payload.get("awb") or "").strip() or None
        sr_order_id = str(payload.get("sr_order_id") or "").strip() or None
        sr_shipment_id = str(payload.get("shipment_id") or "").strip() or None
        curr_status = str(
            payload.get("current_status") or payload.get("shipment_status") or "UNKNOWN"
        ).strip()
        scans = payload.get("scans") or []

        ext_event_id = str(payload.get("event_id") or "").strip()
        if not ext_event_id:
            ext_event_id = _deterministic_event_id(
                "sr",
                awb or "",
                sr_order_id or "",
                sr_shipment_id or "",
                curr_status,
                str(len(scans)),
                str(payload.get("current_timestamp") or ""),
            )

        existing = db.scalar(
            select(ShipmentWebhookEvent).where(
                ShipmentWebhookEvent.provider == "shiprocket",
                ShipmentWebhookEvent.external_event_id == ext_event_id,
            )
        )
        if existing is not None:
            return ShiprocketWebhookAckResponse(
                received=True,
                duplicate=True,
                event_id=ext_event_id,
                event_type=curr_status,
                processing_status=existing.processing_status,
            )

        we = ShipmentWebhookEvent(
            provider="shiprocket",
            external_event_id=ext_event_id,
            awb_code=awb,
            event_type=curr_status[:120],
            signature_verified=True,
            processing_status="received",
            payload_json=_sanitize(payload),
        )
        db.add(we)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            return ShiprocketWebhookAckResponse(
                received=True,
                duplicate=True,
                event_id=ext_event_id,
                event_type=curr_status,
                processing_status="processed",
            )

        shipment: Shipment | None = None
        if awb:
            shipment = db.scalar(select(Shipment).where(Shipment.awb_code == awb).with_for_update())
        if shipment is None and sr_shipment_id:
            shipment = db.scalar(
                select(Shipment)
                .where(Shipment.shiprocket_shipment_id == sr_shipment_id)
                .with_for_update()
            )
        if shipment is None and sr_order_id:
            shipment = db.scalar(
                select(Shipment)
                .where(Shipment.shiprocket_order_id == sr_order_id)
                .with_for_update()
            )

        now = datetime.now(UTC)
        if shipment is None:
            we.processing_status = "ignored"
            we.error_message = "No matching local shipment found."
            we.processed_at = now
            db.commit()
            return ShiprocketWebhookAckResponse(
                received=True,
                duplicate=False,
                event_id=ext_event_id,
                event_type=curr_status,
                processing_status="ignored",
            )

        we.shipment_id = shipment.id
        order = db.scalar(select(Order).where(Order.id == shipment.order_id).with_for_update())
        if order is None:
            we.processing_status = "ignored"
            we.error_message = "Associated order missing."
            we.processed_at = now
            db.commit()
            return ShiprocketWebhookAckResponse(
                received=True,
                duplicate=False,
                event_id=ext_event_id,
                event_type=curr_status,
                processing_status="ignored",
            )

        from app.integrations.shiprocket_client import ShiprocketTrackingScan

        parsed_scans = [
            ShiprocketTrackingScan(
                timestamp_raw=str(sc.get("date") or ""),
                status_code=str(sc.get("sr-status") or sc.get("status") or "") or None,
                status_label=str(sc.get("status") or sc.get("activity") or curr_status),
                location=str(sc["location"]) if sc.get("location") else None,
                description=str(sc["activity"]) if sc.get("activity") else None,
            )
            for sc in scans
            if isinstance(sc, dict)
        ]

        tracking = ShiprocketTrackingResult(
            awb_code=awb or shipment.awb_code,
            current_status=curr_status,
            courier_name=str(payload["courier_name"]) if payload.get("courier_name") else None,
            tracking_url=(
                f"https://shiprocket.co/tracking/{awb}" if awb else shipment.tracking_url
            ),
            etd=str(payload["etd"]) if payload.get("etd") else None,
            scans=parsed_scans,
        )
        self._apply_tracking_update(
            db,
            shipment=shipment,
            order=order,
            tracking=tracking,
            source_label="Shiprocket webhook",
        )
        we.processing_status = "processed"
        we.processed_at = now
        db.commit()
        return ShiprocketWebhookAckResponse(
            received=True,
            duplicate=False,
            event_id=ext_event_id,
            event_type=curr_status,
            processing_status="processed",
        )

    def get_order_tracking(
        self,
        db: Session,
        *,
        order_number: str,
        user: User | None,
        guest_token: str | None,
        is_admin: bool = False,
    ) -> OrderTrackingResponse:
        order = db.scalar(select(Order).where(Order.order_number == order_number.strip().upper()))
        if order is None:
            raise AppError(
                code="order_not_found",
                message="Order not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        authorized = (
            is_admin
            or (user is not None and order.user_id == user.id)
            or verify_guest_order_token(order, guest_token, self._settings)
        )
        if not authorized:
            raise AppError(
                code="forbidden",
                message="You do not have permission to view tracking for this order.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        shipments = list(
            db.scalars(
                select(Shipment)
                .where(Shipment.order_id == order.id)
                .order_by(Shipment.created_at.desc())
            ).all()
        )
        return OrderTrackingResponse(
            order_number=order.order_number,
            order_status=order.status,
            fulfillment_status=order.fulfillment_status,
            has_shipment=bool(shipments),
            shipments=[self._build_shipment_detail(db, sh, order.order_number) for sh in shipments],
        )

    def list_admin_shipments(
        self,
        db: Session,
        *,
        page: int = 1,
        page_size: int = 20,
        status_filter: str | None = None,
        order_number: str | None = None,
    ) -> ShipmentListResponse:
        query = select(Shipment, Order.order_number).join(Order, Order.id == Shipment.order_id)
        if status_filter:
            query = query.where(Shipment.status == status_filter.strip().lower())
        if order_number:
            query = query.where(Order.order_number == order_number.strip().upper())
        total_items = int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)
        total_pages = ceil(total_items / page_size) if total_items > 0 else 0
        rows = db.execute(
            query.order_by(Shipment.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return ShipmentListResponse(
            items=[self._build_shipment_detail(db, sh, onum) for sh, onum in rows],
            meta=PaginationMeta(
                page=page, page_size=page_size, total_items=total_items, total_pages=total_pages
            ),
        )

    def get_admin_shipment(self, db: Session, shipment_id: UUID) -> ShipmentDetailResponse:
        row = db.execute(
            select(Shipment, Order.order_number)
            .join(Order, Order.id == Shipment.order_id)
            .where(Shipment.id == shipment_id)
        ).first()
        if row is None:
            raise AppError(
                code="shipment_not_found",
                message="Shipment not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        sh, onum = row
        return self._build_shipment_detail(db, sh, onum)

    def list_webhook_events(
        self, db: Session, *, page: int = 1, page_size: int = 20
    ) -> ShipmentWebhookEventListResponse:
        query = select(ShipmentWebhookEvent)
        total_items = int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)
        total_pages = ceil(total_items / page_size) if total_items > 0 else 0
        rows = list(
            db.scalars(
                query.order_by(ShipmentWebhookEvent.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return ShipmentWebhookEventListResponse(
            items=[
                ShipmentWebhookEventResponse(
                    id=e.id,
                    shipment_id=e.shipment_id,
                    provider=e.provider,
                    external_event_id=e.external_event_id,
                    awb_code=e.awb_code,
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
