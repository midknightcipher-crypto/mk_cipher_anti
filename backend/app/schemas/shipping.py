"""Pydantic v2 DTOs for Shiprocket shipping, couriers, tracking, returns, and webhooks."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.storefront import PaginationMeta


class ShippingConfigResponse(BaseModel):
    provider: str = "shiprocket"
    configured: bool
    webhook_configured: bool
    pickup_location: str
    pickup_postcode: str
    default_weight_grams: int


class CourierOptionResponse(BaseModel):
    courier_company_id: int
    courier_name: str
    rate_minor: int
    cod_available: bool
    estimated_days: int | None = None
    etd: str | None = None


class CourierServiceabilityResponse(BaseModel):
    pickup_postcode: str
    delivery_postcode: str
    weight_grams: int
    cod: bool
    serviceable: bool
    source: str
    recommended_shipping_minor: int
    couriers: list[CourierOptionResponse] = Field(default_factory=list)
    message: str


class ShipmentTrackingEventResponse(BaseModel):
    id: UUID
    external_event_id: str | None = None
    status_code: str | None = None
    status_label: str
    location: str | None = None
    description: str | None = None
    event_timestamp: datetime


class ShipmentDetailResponse(BaseModel):
    id: UUID
    order_id: UUID
    order_number: str
    provider: str
    direction: str = "forward"
    shiprocket_order_id: str | None = None
    shiprocket_shipment_id: str | None = None
    awb_code: str | None = None
    courier_name: str | None = None
    courier_company_id: str | None = None
    tracking_url: str | None = None
    label_url: str | None = None
    shipping_cost_minor: int
    weight_grams: int | None = None
    status: str
    estimated_delivery_at: datetime | None = None
    shipped_at: datetime | None = None
    delivered_at: datetime | None = None
    ndr_reason: str | None = None
    pickup_scheduled_date: str | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
    tracking_events: list[ShipmentTrackingEventResponse] = Field(default_factory=list)


class ShipmentListResponse(BaseModel):
    items: list[ShipmentDetailResponse]
    meta: PaginationMeta


class OrderTrackingResponse(BaseModel):
    order_number: str
    order_status: str
    fulfillment_status: str
    has_shipment: bool
    shipments: list[ShipmentDetailResponse] = Field(default_factory=list)


class CreateShipmentRequest(BaseModel):
    order_number: str = Field(min_length=4, max_length=32)
    weight_grams: int | None = Field(default=None, ge=50, le=50000)
    length_cm: int | None = Field(default=None, ge=1, le=200)
    breadth_cm: int | None = Field(default=None, ge=1, le=200)
    height_cm: int | None = Field(default=None, ge=1, le=200)
    pickup_location: str | None = Field(default=None, max_length=100)


class AssignAwbRequest(BaseModel):
    courier_id: int | None = Field(default=None, gt=0)


class CancelShipmentRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class FailedDeliveryNoteRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
    location: str | None = Field(default=None, max_length=200)


class CreateReturnShipmentRequest(BaseModel):
    order_number: str = Field(min_length=4, max_length=32)
    reason: str = Field(min_length=3, max_length=180)
    weight_grams: int | None = Field(default=None, ge=50, le=50000)
    length_cm: int | None = Field(default=None, ge=1, le=200)
    breadth_cm: int | None = Field(default=None, ge=1, le=200)
    height_cm: int | None = Field(default=None, ge=1, le=200)


class ShiprocketWebhookAckResponse(BaseModel):
    received: bool = True
    duplicate: bool = False
    event_id: str
    event_type: str
    processing_status: str


class ShipmentWebhookEventResponse(BaseModel):
    id: UUID
    shipment_id: UUID | None = None
    provider: str
    external_event_id: str
    awb_code: str | None = None
    event_type: str
    signature_verified: bool
    processing_status: str
    error_message: str | None = None
    processed_at: datetime | None = None
    created_at: datetime


class ShipmentWebhookEventListResponse(BaseModel):
    items: list[ShipmentWebhookEventResponse]
    meta: PaginationMeta
