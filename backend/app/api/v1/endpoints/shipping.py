"""Shiprocket shipping, courier serviceability, customer tracking, webhook, and admin APIs."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, status

from app.api.deps import AppSettings, DbSession, OptionalUser, require_permissions
from app.models.auth import User
from app.repositories.user_repository import UserRepository
from app.schemas.shipping import (
    AssignAwbRequest,
    CancelShipmentRequest,
    CourierServiceabilityResponse,
    CreateReturnShipmentRequest,
    CreateShipmentRequest,
    FailedDeliveryNoteRequest,
    OrderTrackingResponse,
    ShipmentDetailResponse,
    ShipmentListResponse,
    ShipmentWebhookEventListResponse,
    ShippingConfigResponse,
    ShiprocketWebhookAckResponse,
)
from app.services.shipping_service import ShippingService

router = APIRouter(tags=["shipping"])

ShipmentsReader = Annotated[User, Depends(require_permissions("shipments.read"))]
ShipmentsWriter = Annotated[User, Depends(require_permissions("shipments.write"))]


def _is_shipping_admin(db: DbSession, user: User | None) -> bool:
    if user is None:
        return False
    roles = set(UserRepository.get_role_slugs(db, user.id))
    if "super_admin" in roles:
        return True
    perms = set(UserRepository.get_permission_codes(db, user.id))
    return "shipments.read" in perms or "orders.read" in perms


@router.get(
    "/shipping/config",
    response_model=ShippingConfigResponse,
    summary="Public-safe Shiprocket readiness and pickup configuration",
)
def get_shipping_config(settings: AppSettings) -> ShippingConfigResponse:
    return ShippingService(settings).get_shipping_config()


@router.get(
    "/shipping/serviceability",
    response_model=CourierServiceabilityResponse,
    summary="Check pincode & courier serviceability with live Shiprocket rates when configured",
)
def check_courier_serviceability(
    settings: AppSettings,
    postal_code: Annotated[str, Query(min_length=4, max_length=20)],
    weight_grams: Annotated[int | None, Query(ge=50, le=50000)] = None,
    cod: Annotated[bool, Query()] = False,
    pickup_postcode: Annotated[str | None, Query(min_length=4, max_length=20)] = None,
) -> CourierServiceabilityResponse:
    return ShippingService(settings).check_courier_serviceability(
        delivery_postcode=postal_code,
        weight_grams=weight_grams,
        cod=cod,
        pickup_postcode=pickup_postcode,
    )


@router.get(
    "/orders/{order_number}/tracking",
    response_model=OrderTrackingResponse,
    summary="Customer order tracking with courier, AWB, delivery status, and timeline",
)
def get_order_tracking(
    order_number: str,
    db: DbSession,
    settings: AppSettings,
    user: OptionalUser,
    token: Annotated[str | None, Query()] = None,
) -> OrderTrackingResponse:
    return ShippingService(settings).get_order_tracking(
        db,
        order_number=order_number,
        user=user,
        guest_token=token,
        is_admin=_is_shipping_admin(db, user),
    )


@router.post(
    "/webhooks/shiprocket",
    response_model=ShiprocketWebhookAckResponse,
    summary="Authenticated, idempotent Shiprocket tracking webhook receiver",
)
async def shiprocket_webhook(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    x_api_key: Annotated[str | None, Header(alias="x-api-key")] = None,
) -> ShiprocketWebhookAckResponse:
    raw_body = await request.body()
    return ShippingService(settings).handle_shiprocket_webhook(
        db, raw_body=raw_body, x_api_key=x_api_key
    )


@router.get(
    "/admin/shipments/pickup-locations",
    summary="Fetch Shiprocket pickup locations (shipments.read RBAC)",
)
def list_pickup_locations(
    _admin: ShipmentsReader,
    settings: AppSettings,
) -> dict:
    return {"locations": ShippingService(settings).get_pickup_locations()}


@router.get(
    "/admin/shipments",
    response_model=ShipmentListResponse,
    summary="List all shipments (shipments.read RBAC)",
)
def list_admin_shipments(
    _admin: ShipmentsReader,
    db: DbSession,
    settings: AppSettings,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    order_number: Annotated[str | None, Query()] = None,
) -> ShipmentListResponse:
    return ShippingService(settings).list_admin_shipments(
        db,
        page=page,
        page_size=page_size,
        status_filter=status_filter,
        order_number=order_number,
    )


@router.get(
    "/admin/shipments/events",
    response_model=ShipmentWebhookEventListResponse,
    summary="List Shiprocket webhook event audit log (shipments.read RBAC)",
)
def list_shipment_webhook_events(
    _admin: ShipmentsReader,
    db: DbSession,
    settings: AppSettings,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ShipmentWebhookEventListResponse:
    return ShippingService(settings).list_webhook_events(db, page=page, page_size=page_size)


@router.get(
    "/admin/shipments/{shipment_id}",
    response_model=ShipmentDetailResponse,
    summary="View single shipment details and tracking timeline (shipments.read RBAC)",
)
def get_admin_shipment(
    shipment_id: UUID,
    _admin: ShipmentsReader,
    db: DbSession,
    settings: AppSettings,
) -> ShipmentDetailResponse:
    return ShippingService(settings).get_admin_shipment(db, shipment_id)


@router.post(
    "/admin/shipments",
    response_model=ShipmentDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Shiprocket forward shipment for an order (shipments.write RBAC)",
)
def create_shipment(
    payload: CreateShipmentRequest,
    admin: ShipmentsWriter,
    db: DbSession,
    settings: AppSettings,
) -> ShipmentDetailResponse:
    return ShippingService(settings).create_shipment(db, payload, actor_id=admin.id)


@router.post(
    "/admin/shipments/{shipment_id}/awb",
    response_model=ShipmentDetailResponse,
    summary="Assign courier & generate AWB code (shipments.write RBAC)",
)
def assign_shipment_awb(
    shipment_id: UUID,
    payload: AssignAwbRequest,
    admin: ShipmentsWriter,
    db: DbSession,
    settings: AppSettings,
) -> ShipmentDetailResponse:
    return ShippingService(settings).assign_awb(db, shipment_id, payload, actor_id=admin.id)


@router.post(
    "/admin/shipments/{shipment_id}/label",
    response_model=ShipmentDetailResponse,
    summary="Generate printable shipping label URL (shipments.write RBAC)",
)
def generate_shipment_label(
    shipment_id: UUID,
    admin: ShipmentsWriter,
    db: DbSession,
    settings: AppSettings,
) -> ShipmentDetailResponse:
    return ShippingService(settings).generate_label(db, shipment_id, actor_id=admin.id)


@router.post(
    "/admin/shipments/{shipment_id}/pickup",
    response_model=ShipmentDetailResponse,
    summary="Request Shiprocket courier pickup (shipments.write RBAC)",
)
def request_shipment_pickup(
    shipment_id: UUID,
    admin: ShipmentsWriter,
    db: DbSession,
    settings: AppSettings,
) -> ShipmentDetailResponse:
    return ShippingService(settings).request_pickup(db, shipment_id, actor_id=admin.id)


@router.post(
    "/admin/shipments/{shipment_id}/track",
    response_model=ShipmentDetailResponse,
    summary="Sync live tracking updates from Shiprocket (shipments.write RBAC)",
)
def sync_shipment_tracking(
    shipment_id: UUID,
    admin: ShipmentsWriter,
    db: DbSession,
    settings: AppSettings,
) -> ShipmentDetailResponse:
    return ShippingService(settings).sync_tracking(db, shipment_id, actor_id=admin.id)


@router.post(
    "/admin/shipments/{shipment_id}/failed-delivery",
    response_model=ShipmentDetailResponse,
    summary="Log failed delivery / NDR attempt without falsely marking delivered",
)
def log_failed_delivery(
    shipment_id: UUID,
    payload: FailedDeliveryNoteRequest,
    admin: ShipmentsWriter,
    db: DbSession,
    settings: AppSettings,
) -> ShipmentDetailResponse:
    return ShippingService(settings).record_failed_delivery_note(
        db, shipment_id, payload, actor_id=admin.id
    )


@router.post(
    "/admin/shipments/{shipment_id}/cancel",
    response_model=ShipmentDetailResponse,
    summary="Cancel a Shiprocket shipment where supported (shipments.write RBAC)",
)
def cancel_shipment(
    shipment_id: UUID,
    payload: CancelShipmentRequest,
    admin: ShipmentsWriter,
    db: DbSession,
    settings: AppSettings,
) -> ShipmentDetailResponse:
    return ShippingService(settings).cancel_shipment(db, shipment_id, payload, actor_id=admin.id)


@router.post(
    "/admin/shipments/returns",
    response_model=ShipmentDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Shiprocket reverse pickup/return shipment for delivered order",
)
def create_return_shipment(
    payload: CreateReturnShipmentRequest,
    admin: ShipmentsWriter,
    db: DbSession,
    settings: AppSettings,
) -> ShipmentDetailResponse:
    return ShippingService(settings).create_return_shipment(db, payload, actor_id=admin.id)
