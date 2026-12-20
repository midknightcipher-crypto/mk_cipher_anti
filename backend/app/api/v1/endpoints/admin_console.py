"""RBAC-protected REST endpoints for Module 12 Complete Admin Dashboard."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import AppSettings, CurrentUser, DbSession, require_permissions
from app.core.exceptions import AppError
from app.models.auth import User
from app.repositories.user_repository import UserRepository
from app.schemas.admin_console import (
    AdminActivityLogListResponse,
    AdminBannerCreateRequest,
    AdminBannerItem,
    AdminBannerListResponse,
    AdminCollectionCreateRequest,
    AdminCollectionListResponse,
    AdminCollectionResponse,
    AdminCollectionUpdateRequest,
    AdminContactMessageItem,
    AdminContactMessageListResponse,
    AdminContactMessageUpdateRequest,
    AdminCouponCreateRequest,
    AdminCouponItem,
    AdminCouponListResponse,
    AdminCouponUpdateRequest,
    AdminCustomerListResponse,
    AdminInventoryAdjustRequest,
    AdminInventoryItem,
    AdminInventoryListResponse,
    AdminInventoryMovementListResponse,
    AdminNewsletterItem,
    AdminNewsletterListResponse,
    AdminNewsletterUpdateRequest,
    AdminOrderListResponse,
    AdminRefundListResponse,
    AdminReturnItem,
    AdminReturnListResponse,
    AdminReturnPolicyUpdateRequest,
    AdminReturnRefundRequest,
    AdminReturnUpdateRequest,
    AdminReviewListResponse,
    AdminRoleItem,
    AdminSiteSettingItem,
    AdminStaffUserUpdateRolesRequest,
    DashboardAnalyticsResponse,
)
from app.schemas.order import OrderDetailResponse
from app.services.admin_console_service import AdminConsoleService

router = APIRouter(prefix="/admin", tags=["admin-console"])

CatalogReader = Annotated[User, Depends(require_permissions("catalog.read"))]
CatalogWriter = Annotated[User, Depends(require_permissions("catalog.write"))]
InventoryReader = Annotated[User, Depends(require_permissions("inventory.read"))]
InventoryWriter = Annotated[User, Depends(require_permissions("inventory.write"))]
OrdersReader = Annotated[User, Depends(require_permissions("orders.read"))]
CustomersReader = Annotated[User, Depends(require_permissions("customers.read"))]
PaymentsReader = Annotated[User, Depends(require_permissions("payments.read"))]
CouponsWriter = Annotated[User, Depends(require_permissions("coupons.write"))]
ContentWriter = Annotated[User, Depends(require_permissions("content.write"))]
ReviewsModerator = Annotated[User, Depends(require_permissions("reviews.moderate"))]
ReturnsWriter = Annotated[User, Depends(require_permissions("returns.write"))]
SupportWriter = Annotated[User, Depends(require_permissions("support.write"))]
SettingsWriter = Annotated[User, Depends(require_permissions("settings.write"))]
AuditReader = Annotated[User, Depends(require_permissions("audit.read"))]
RolesManager = Annotated[User, Depends(require_permissions("roles.manage"))]

ANY_ADMIN_PERMISSIONS = {
    "catalog.read",
    "inventory.read",
    "orders.read",
    "customers.read",
    "payments.read",
    "content.write",
    "support.write",
    "audit.read",
    "roles.manage",
}


def _require_any_admin(user: CurrentUser, db: DbSession) -> User:
    roles = set(UserRepository.get_role_slugs(db, user.id))
    if "super_admin" in roles or "admin" in roles:
        return user
    perms = set(UserRepository.get_permission_codes(db, user.id))
    if perms & ANY_ADMIN_PERMISSIONS:
        return user
    raise AppError(
        code="forbidden",
        message="Admin dashboard access required.",
        status_code=status.HTTP_403_FORBIDDEN,
    )


# ---- Analytics ----
@router.get("/analytics/dashboard", response_model=DashboardAnalyticsResponse)
def get_dashboard_analytics(
    user: Annotated[User, Depends(_require_any_admin)],
    db: DbSession,
) -> DashboardAnalyticsResponse:
    _ = user
    return AdminConsoleService.get_dashboard_analytics(db)


# ---- Collections ----
@router.get("/collections", response_model=AdminCollectionListResponse)
def list_collections(
    _: CatalogReader,
    db: DbSession,
    search: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AdminCollectionListResponse:
    return AdminConsoleService.list_collections(db, search=search, page=page, page_size=page_size)


@router.post("/collections", response_model=AdminCollectionResponse, status_code=201)
def create_collection(
    payload: AdminCollectionCreateRequest,
    admin: CatalogWriter,
    db: DbSession,
) -> AdminCollectionResponse:
    return AdminConsoleService.create_collection(db, payload, actor_id=admin.id)


@router.patch("/collections/{collection_id}", response_model=AdminCollectionResponse)
def update_collection(
    collection_id: UUID,
    payload: AdminCollectionUpdateRequest,
    admin: CatalogWriter,
    db: DbSession,
) -> AdminCollectionResponse:
    return AdminConsoleService.update_collection(db, collection_id, payload, actor_id=admin.id)


@router.delete("/collections/{collection_id}", status_code=204)
def delete_collection(collection_id: UUID, admin: CatalogWriter, db: DbSession) -> None:
    AdminConsoleService.delete_collection(db, collection_id, actor_id=admin.id)


# ---- Inventory ----
@router.get("/inventory", response_model=AdminInventoryListResponse)
def list_inventory(
    _: InventoryReader,
    db: DbSession,
    search: Annotated[str | None, Query(max_length=120)] = None,
    low_stock_only: Annotated[bool, Query()] = False,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> AdminInventoryListResponse:
    return AdminConsoleService.list_inventory(
        db, search=search, low_stock_only=low_stock_only, page=page, page_size=page_size
    )


@router.post("/inventory/{variant_id}/adjust", response_model=AdminInventoryItem)
def adjust_inventory(
    variant_id: UUID,
    payload: AdminInventoryAdjustRequest,
    admin: InventoryWriter,
    db: DbSession,
) -> AdminInventoryItem:
    return AdminConsoleService.adjust_inventory(db, variant_id, payload, actor_id=admin.id)


@router.get("/inventory/movements", response_model=AdminInventoryMovementListResponse)
def list_inventory_movements(
    _: InventoryReader,
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 30,
) -> AdminInventoryMovementListResponse:
    return AdminConsoleService.list_inventory_movements(db, page=page, page_size=page_size)


# ---- Orders ----
@router.get("/orders", response_model=AdminOrderListResponse)
def list_admin_orders(
    _: OrdersReader,
    db: DbSession,
    search: Annotated[str | None, Query(max_length=120)] = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    payment_status: Annotated[str | None, Query()] = None,
    sort_by: Annotated[str, Query()] = "newest",
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AdminOrderListResponse:
    return AdminConsoleService.list_orders(
        db,
        search=search,
        status_filter=status_filter,
        payment_status=payment_status,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )


@router.get("/orders/{order_id}", response_model=OrderDetailResponse)
def get_admin_order_detail(order_id: UUID, _: OrdersReader, db: DbSession) -> OrderDetailResponse:
    return AdminConsoleService.get_order_detail(db, order_id)


# ---- Customers & Users ----
@router.get("/customers", response_model=AdminCustomerListResponse)
def list_customers(
    _: CustomersReader,
    db: DbSession,
    search: Annotated[str | None, Query(max_length=120)] = None,
    role: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AdminCustomerListResponse:
    return AdminConsoleService.list_customers(
        db, search=search, role_slug=role, page=page, page_size=page_size
    )


# ---- Coupons ----
@router.get("/coupons", response_model=AdminCouponListResponse)
def list_coupons(
    _: CouponsWriter,
    db: DbSession,
    search: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AdminCouponListResponse:
    return AdminConsoleService.list_coupons(db, search=search, page=page, page_size=page_size)


@router.post("/coupons", response_model=AdminCouponItem, status_code=201)
def create_coupon(
    payload: AdminCouponCreateRequest, admin: CouponsWriter, db: DbSession
) -> AdminCouponItem:
    return AdminConsoleService.create_coupon(db, payload, actor_id=admin.id)


@router.patch("/coupons/{coupon_id}", response_model=AdminCouponItem)
def update_coupon(
    coupon_id: UUID, payload: AdminCouponUpdateRequest, admin: CouponsWriter, db: DbSession
) -> AdminCouponItem:
    return AdminConsoleService.update_coupon(db, coupon_id, payload, actor_id=admin.id)


@router.delete("/coupons/{coupon_id}", status_code=204)
def delete_coupon(coupon_id: UUID, admin: CouponsWriter, db: DbSession) -> None:
    AdminConsoleService.delete_coupon(db, coupon_id, actor_id=admin.id)


# ---- Banners ----
@router.get("/banners", response_model=AdminBannerListResponse)
def list_banners(
    _: ContentWriter,
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AdminBannerListResponse:
    return AdminConsoleService.list_banners(db, page=page, page_size=page_size)


@router.post("/banners", response_model=AdminBannerItem, status_code=201)
def create_banner(
    payload: AdminBannerCreateRequest, admin: ContentWriter, db: DbSession
) -> AdminBannerItem:
    return AdminConsoleService.create_banner(db, payload, actor_id=admin.id)


@router.delete("/banners/{banner_id}", status_code=204)
def delete_banner(banner_id: UUID, admin: ContentWriter, db: DbSession) -> None:
    AdminConsoleService.delete_banner(db, banner_id, actor_id=admin.id)


# ---- Reviews ----
@router.get("/reviews", response_model=AdminReviewListResponse)
def list_reviews(
    _: ReviewsModerator,
    db: DbSession,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AdminReviewListResponse:
    return AdminConsoleService.list_reviews(
        db, status_filter=status_filter, page=page, page_size=page_size
    )


# ---- Returns ----
@router.get("/returns", response_model=AdminReturnListResponse)
def list_returns(
    _: ReturnsWriter,
    db: DbSession,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AdminReturnListResponse:
    return AdminConsoleService.list_returns(
        db, status_filter=status_filter, page=page, page_size=page_size
    )


@router.patch("/returns/policy")
def update_return_policy(
    payload: AdminReturnPolicyUpdateRequest,
    admin: SettingsWriter,
    db: DbSession,
) -> dict[str, object]:
    return AdminConsoleService.update_return_policy(db, payload, actor_id=admin.id)


@router.patch("/returns/{return_id}", response_model=AdminReturnItem)
def update_return(
    return_id: UUID,
    payload: AdminReturnUpdateRequest,
    admin: ReturnsWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminReturnItem:
    return AdminConsoleService.update_return(
        db, return_id, payload, actor_id=admin.id, settings=settings
    )


@router.post("/returns/{return_id}/refund", status_code=201)
def refund_return_request(
    return_id: UUID,
    payload: AdminReturnRefundRequest,
    admin: Annotated[User, Depends(require_permissions("refunds.write"))],
    db: DbSession,
    settings: AppSettings,
) -> dict[str, object]:
    from app.models.orders import ReturnRequest
    from app.schemas.payment import RefundCreateRequest
    from app.services.payment_service import PaymentService

    ret = db.query(ReturnRequest).filter(ReturnRequest.id == return_id).first()
    if ret is None:
        raise AppError(
            code="return_not_found",
            message="Return request not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if ret.status not in {"approved", "received"}:
        raise AppError(
            code="return_not_eligible_for_refund",
            message=(
                "Refunds cannot be initiated until the return request is approved or received."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )
    if ret.status == "received" and ret.inspection_status not in {"passed", "partial"}:
        raise AppError(
            code="inspection_not_passed",
            message="Complete item inspection as passed or partial before initiating refund.",
            status_code=status.HTTP_409_CONFLICT,
        )
    refund = PaymentService(settings).issue_refund(
        db,
        order_id=ret.order_id,
        payload=RefundCreateRequest(
            amount_minor=payload.amount_minor,
            reason=payload.reason or f"Refund for return #{ret.return_number}",
            idempotency_key=payload.idempotency_key or f"ret-refund:{ret.return_number}",
        ),
        actor_id=admin.id,
    )
    ret.status = "refunded"
    from datetime import UTC, datetime

    ret.resolved_at = datetime.now(UTC)
    db.commit()
    return {
        "return_id": str(ret.id),
        "return_number": ret.return_number,
        "return_status": ret.status,
        "refund_id": str(refund.id),
        "provider_refund_id": refund.provider_refund_id,
        "amount_minor": refund.amount_minor,
        "refund_status": refund.status,
    }


# ---- Refunds ----
@router.get("/refunds", response_model=AdminRefundListResponse)
def list_refunds(
    _: PaymentsReader,
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AdminRefundListResponse:
    return AdminConsoleService.list_refunds(db, page=page, page_size=page_size)


# ---- Contact Messages ----
@router.get("/contact-messages", response_model=AdminContactMessageListResponse)
def list_contact_messages(
    _: SupportWriter,
    db: DbSession,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AdminContactMessageListResponse:
    return AdminConsoleService.list_contact_messages(
        db, status_filter=status_filter, search=search, page=page, page_size=page_size
    )


@router.patch("/contact-messages/{message_id}", response_model=AdminContactMessageItem)
def update_contact_message(
    message_id: UUID,
    payload: AdminContactMessageUpdateRequest,
    admin: SupportWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminContactMessageItem:
    return AdminConsoleService.update_contact_message(
        db, message_id, payload, actor_id=admin.id, settings=settings
    )


# ---- Newsletter ----
@router.get("/newsletter", response_model=AdminNewsletterListResponse)
def list_newsletter(
    _: SupportWriter,
    db: DbSession,
    search: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 30,
) -> AdminNewsletterListResponse:
    return AdminConsoleService.list_newsletter(db, search=search, page=page, page_size=page_size)


@router.patch("/newsletter/{sub_id}", response_model=AdminNewsletterItem)
def update_newsletter(
    sub_id: UUID,
    payload: AdminNewsletterUpdateRequest,
    admin: SupportWriter,
    db: DbSession,
) -> AdminNewsletterItem:
    return AdminConsoleService.update_newsletter(db, sub_id, payload, actor_id=admin.id)


# ---- Site Settings ----
@router.get("/settings", response_model=list[AdminSiteSettingItem])
def list_site_settings(_: SettingsWriter, db: DbSession) -> list[AdminSiteSettingItem]:
    return AdminConsoleService.list_settings(db)


# ---- Activity Logs ----
@router.get("/activity-logs", response_model=AdminActivityLogListResponse)
def list_activity_logs(
    _: AuditReader,
    db: DbSession,
    action: Annotated[str | None, Query(max_length=120)] = None,
    entity_type: Annotated[str | None, Query(max_length=80)] = None,
    page: Annotated[int, Query(ge=1, le=500)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 30,
) -> AdminActivityLogListResponse:
    return AdminConsoleService.list_activity_logs(
        db, action=action, entity_type=entity_type, page=page, page_size=page_size
    )


# ---- Roles & Staff ----
@router.get("/roles", response_model=list[AdminRoleItem])
def list_roles(_: RolesManager, db: DbSession) -> list[AdminRoleItem]:
    return AdminConsoleService.list_roles(db)


@router.put("/users/{user_id}/roles")
def update_user_roles(
    user_id: UUID,
    payload: AdminStaffUserUpdateRolesRequest,
    admin: RolesManager,
    db: DbSession,
) -> dict[str, object]:
    roles = AdminConsoleService.update_user_roles(db, user_id, payload, actor_id=admin.id)
    return {"user_id": str(user_id), "roles": roles}
