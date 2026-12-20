"""Service layer for Module 12 Complete Admin Dashboard (real SQL analytics & CRUD)."""

from datetime import UTC, datetime, timedelta
from math import ceil
from typing import Any
from uuid import UUID

from fastapi import status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.integrations.email import EmailService
from app.models.auth import Permission, Role, RolePermission, User, UserRole
from app.models.catalog import (
    Collection,
    Color,
    Inventory,
    Product,
    ProductCollection,
    ProductVariant,
    Size,
)
from app.models.content_ops import (
    AdminActivityLog,
    Banner,
    ContactMessage,
    NewsletterSubscriber,
    Notification,
    SiteSetting,
)
from app.models.coupons import Coupon
from app.models.inventory import InventoryMovement
from app.models.orders import Order, OrderItem, ReturnRequest
from app.models.returns_reviews import Refund, ReturnItem, Review
from app.repositories.order_repository import OrderRepository
from app.schemas.admin_console import (
    AdminActivityLogItem,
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
    AdminCustomerItem,
    AdminCustomerListResponse,
    AdminInventoryAdjustRequest,
    AdminInventoryItem,
    AdminInventoryListResponse,
    AdminInventoryMovementItem,
    AdminInventoryMovementListResponse,
    AdminNewsletterItem,
    AdminNewsletterListResponse,
    AdminNewsletterUpdateRequest,
    AdminOrderListResponse,
    AdminOrderSummaryItem,
    AdminRefundItem,
    AdminRefundListResponse,
    AdminReturnItem,
    AdminReturnListResponse,
    AdminReturnPolicyUpdateRequest,
    AdminReturnUpdateRequest,
    AdminReviewItem,
    AdminReviewListResponse,
    AdminRoleItem,
    AdminSiteSettingItem,
    AdminStaffUserUpdateRolesRequest,
    BestSellerMetric,
    DashboardAnalyticsResponse,
    LowStockMetric,
    NewCustomerMetric,
    RecentOrderMetric,
    RevenueTrendPoint,
)
from app.schemas.order import OrderDetailResponse
from app.schemas.storefront import PaginationMeta


def _log(
    db: Session,
    actor_id: UUID,
    action: str,
    entity_type: str,
    entity_id: UUID | None = None,
    changes: dict[str, Any] | None = None,
) -> None:
    db.add(
        AdminActivityLog(
            actor_user_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            changes_json=changes or {},
        )
    )


def _meta(page: int, page_size: int, total_items: int) -> PaginationMeta:
    return PaginationMeta(
        page=page,
        page_size=page_size,
        total_items=total_items,
        total_pages=ceil(total_items / page_size) if total_items > 0 else 0,
    )


class AdminConsoleService:
    # ---- 1. Dashboard Analytics (100% real PostgreSQL queries) ----
    @staticmethod
    def get_dashboard_analytics(db: Session) -> DashboardAnalyticsResponse:
        now = datetime.now(UTC)
        thirty_days_ago = now - timedelta(days=30)
        fourteen_days_ago = now - timedelta(days=13)

        total_sales = int(
            db.scalar(
                select(func.coalesce(func.sum(Order.total_minor), 0)).where(
                    Order.payment_status == "paid",
                    Order.status.not_in(["cancelled", "refunded"]),
                )
            )
            or 0
        )
        total_orders = int(db.scalar(select(func.count(Order.id))) or 0)
        pending_orders = int(
            db.scalar(
                select(func.count(Order.id)).where(
                    Order.status.in_(["pending_payment", "confirmed", "processing"])
                )
            )
            or 0
        )
        delivered_orders = int(
            db.scalar(select(func.count(Order.id)).where(Order.status == "delivered")) or 0
        )
        new_customers_30d = int(
            db.scalar(select(func.count(User.id)).where(User.created_at >= thirty_days_ago)) or 0
        )

        # 14-day revenue trend
        day_col = func.date_trunc("day", Order.created_at).label("day")
        trend_rows = db.execute(
            select(
                day_col,
                func.coalesce(func.sum(Order.total_minor), 0),
                func.count(Order.id),
            )
            .where(
                Order.created_at
                >= fourteen_days_ago.replace(hour=0, minute=0, second=0, microsecond=0),
                Order.status.not_in(["cancelled", "refunded"]),
            )
            .group_by(day_col)
            .order_by(day_col.asc())
        ).all()
        trend_map = {
            dt.strftime("%Y-%m-%d"): (int(rev), int(cnt)) for dt, rev, cnt in trend_rows if dt
        }
        revenue_trend: list[RevenueTrendPoint] = []
        for i in range(14):
            d = (fourteen_days_ago + timedelta(days=i)).strftime("%Y-%m-%d")
            rev, cnt = trend_map.get(d, (0, 0))
            revenue_trend.append(RevenueTrendPoint(date=d, revenue_minor=rev, order_count=cnt))

        # Best-selling products from real order_items
        bs_rows = db.execute(
            select(
                OrderItem.product_id,
                OrderItem.product_name_snapshot,
                OrderItem.sku_snapshot,
                func.coalesce(func.sum(OrderItem.quantity), 0).label("qty"),
                func.coalesce(func.sum(OrderItem.line_total_minor), 0).label("rev"),
            )
            .join(Order, Order.id == OrderItem.order_id)
            .where(Order.status.not_in(["cancelled", "refunded"]))
            .group_by(
                OrderItem.product_id,
                OrderItem.product_name_snapshot,
                OrderItem.sku_snapshot,
            )
            .order_by(desc("qty"))
            .limit(8)
        ).all()
        best_sellers = [
            BestSellerMetric(
                product_id=pid,
                product_name=pname,
                sku=sku,
                units_sold=int(qty),
                revenue_minor=int(rev),
            )
            for pid, pname, sku, qty, rev in bs_rows
        ]

        # Low-stock variants
        avail_expr = Inventory.quantity_on_hand - Inventory.quantity_reserved
        low_rows = db.execute(
            select(Inventory, ProductVariant, Product, Color, Size)
            .join(ProductVariant, ProductVariant.id == Inventory.variant_id)
            .join(Product, Product.id == ProductVariant.product_id)
            .join(Color, Color.id == ProductVariant.color_id)
            .join(Size, Size.id == ProductVariant.size_id)
            .where(
                Product.deleted_at.is_(None),
                ProductVariant.is_active.is_(True),
                avail_expr <= Inventory.low_stock_threshold,
            )
            .order_by(avail_expr.asc())
            .limit(10)
        ).all()
        low_stock_count = int(
            db.scalar(
                select(func.count(Inventory.id))
                .join(ProductVariant, ProductVariant.id == Inventory.variant_id)
                .join(Product, Product.id == ProductVariant.product_id)
                .where(
                    Product.deleted_at.is_(None),
                    ProductVariant.is_active.is_(True),
                    avail_expr <= Inventory.low_stock_threshold,
                )
            )
            or 0
        )
        low_stock_products = [
            LowStockMetric(
                variant_id=v.id,
                product_id=p.id,
                product_name=p.name,
                sku=v.sku,
                color_name=c.name,
                size_code=s.code,
                quantity_on_hand=inv.quantity_on_hand,
                quantity_reserved=inv.quantity_reserved,
                available=max(0, inv.quantity_on_hand - inv.quantity_reserved),
                low_stock_threshold=inv.low_stock_threshold,
            )
            for inv, v, p, c, s in low_rows
        ]

        # Recent orders
        rec_rows = db.execute(
            select(Order, User.email)
            .outerjoin(User, User.id == Order.user_id)
            .order_by(Order.created_at.desc())
            .limit(8)
        ).all()
        recent_orders = [
            RecentOrderMetric(
                id=o.id,
                order_number=o.order_number,
                customer_label=u_email or o.guest_email or "Guest",
                status=o.status,
                payment_status=o.payment_status,
                total_minor=o.total_minor,
                currency=o.currency,
                created_at=o.created_at,
            )
            for o, u_email in rec_rows
        ]

        # New customers
        new_cust_rows = list(
            db.scalars(select(User).order_by(User.created_at.desc()).limit(6)).all()
        )
        new_customers = [
            NewCustomerMetric(
                id=u.id,
                email=u.email,
                full_name=f"{u.first_name} {u.last_name}".strip(),
                created_at=u.created_at,
            )
            for u in new_cust_rows
        ]

        return DashboardAnalyticsResponse(
            total_sales_minor=total_sales,
            total_orders=total_orders,
            pending_orders=pending_orders,
            delivered_orders=delivered_orders,
            new_customers_30d=new_customers_30d,
            low_stock_count=low_stock_count,
            revenue_trend=revenue_trend,
            best_sellers=best_sellers,
            low_stock_products=low_stock_products,
            recent_orders=recent_orders,
            new_customers=new_customers,
        )

    # ---- 2. Collections CRUD ----
    @staticmethod
    def list_collections(
        db: Session, *, search: str | None = None, page: int = 1, page_size: int = 20
    ) -> AdminCollectionListResponse:
        q = select(Collection)
        if search:
            pat = f"%{search.strip()}%"
            q = q.where(or_(Collection.name.ilike(pat), Collection.slug.ilike(pat)))
        total = int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
        rows = list(
            db.scalars(
                q.order_by(Collection.sort_order.asc(), Collection.name.asc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        counts = dict(
            db.execute(
                select(
                    ProductCollection.collection_id, func.count(ProductCollection.product_id)
                ).group_by(ProductCollection.collection_id)
            ).all()
        )
        return AdminCollectionListResponse(
            items=[
                AdminCollectionResponse(
                    id=c.id,
                    name=c.name,
                    slug=c.slug,
                    description=c.description,
                    is_featured=c.is_featured,
                    is_active=c.is_active,
                    sort_order=c.sort_order,
                    product_count=int(counts.get(c.id, 0)),
                    created_at=c.created_at,
                )
                for c in rows
            ],
            meta=_meta(page, page_size, total),
        )

    @staticmethod
    def create_collection(
        db: Session, payload: AdminCollectionCreateRequest, *, actor_id: UUID
    ) -> AdminCollectionResponse:
        slug = payload.slug.strip().lower()
        if db.scalar(select(Collection.id).where(Collection.slug == slug)) is not None:
            raise AppError(
                code="slug_exists",
                message=f"Collection slug '{slug}' already exists.",
                status_code=status.HTTP_409_CONFLICT,
            )
        col = Collection(
            name=payload.name.strip(),
            slug=slug,
            description=payload.description,
            is_featured=payload.is_featured,
            is_active=payload.is_active,
            sort_order=payload.sort_order,
        )
        db.add(col)
        db.flush()
        _log(db, actor_id, "collection.created", "collection", col.id, {"slug": slug})
        db.commit()
        db.refresh(col)
        return AdminCollectionResponse(
            id=col.id,
            name=col.name,
            slug=col.slug,
            description=col.description,
            is_featured=col.is_featured,
            is_active=col.is_active,
            sort_order=col.sort_order,
            product_count=0,
            created_at=col.created_at,
        )

    @staticmethod
    def update_collection(
        db: Session,
        collection_id: UUID,
        payload: AdminCollectionUpdateRequest,
        *,
        actor_id: UUID,
    ) -> AdminCollectionResponse:
        col = db.scalar(select(Collection).where(Collection.id == collection_id))
        if col is None:
            raise AppError(
                code="collection_not_found",
                message="Collection not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        changes: dict[str, Any] = {}
        for field in ("name", "description", "is_featured", "is_active", "sort_order"):
            val = getattr(payload, field)
            if val is not None:
                setattr(col, field, val)
                changes[field] = val
        _log(db, actor_id, "collection.updated", "collection", col.id, changes)
        db.commit()
        db.refresh(col)
        pc = int(
            db.scalar(
                select(func.count(ProductCollection.product_id)).where(
                    ProductCollection.collection_id == col.id
                )
            )
            or 0
        )
        return AdminCollectionResponse(
            id=col.id,
            name=col.name,
            slug=col.slug,
            description=col.description,
            is_featured=col.is_featured,
            is_active=col.is_active,
            sort_order=col.sort_order,
            product_count=pc,
            created_at=col.created_at,
        )

    @staticmethod
    def delete_collection(db: Session, collection_id: UUID, *, actor_id: UUID) -> None:
        col = db.scalar(select(Collection).where(Collection.id == collection_id))
        if col is None:
            raise AppError(
                code="collection_not_found",
                message="Collection not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        col.is_active = False
        _log(db, actor_id, "collection.archived", "collection", col.id, {"slug": col.slug})
        db.commit()

    # ---- 3. Inventory Management ----
    @staticmethod
    def list_inventory(
        db: Session,
        *,
        search: str | None = None,
        low_stock_only: bool = False,
        page: int = 1,
        page_size: int = 25,
    ) -> AdminInventoryListResponse:
        avail_expr = Inventory.quantity_on_hand - Inventory.quantity_reserved
        q = (
            select(Inventory, ProductVariant, Product, Color, Size)
            .join(ProductVariant, ProductVariant.id == Inventory.variant_id)
            .join(Product, Product.id == ProductVariant.product_id)
            .join(Color, Color.id == ProductVariant.color_id)
            .join(Size, Size.id == ProductVariant.size_id)
            .where(Product.deleted_at.is_(None))
        )
        if search:
            pat = f"%{search.strip()}%"
            q = q.where(or_(Product.name.ilike(pat), ProductVariant.sku.ilike(pat)))
        if low_stock_only:
            q = q.where(avail_expr <= Inventory.low_stock_threshold)

        total = int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
        rows = db.execute(
            q.order_by(avail_expr.asc(), Product.name.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return AdminInventoryListResponse(
            items=[
                AdminInventoryItem(
                    variant_id=v.id,
                    product_id=p.id,
                    product_name=p.name,
                    product_slug=p.slug,
                    sku=v.sku,
                    color_name=c.name,
                    size_code=s.code,
                    quantity_on_hand=inv.quantity_on_hand,
                    quantity_reserved=inv.quantity_reserved,
                    available=max(0, inv.quantity_on_hand - inv.quantity_reserved),
                    low_stock_threshold=inv.low_stock_threshold,
                    is_low_stock=(
                        inv.quantity_on_hand - inv.quantity_reserved <= inv.low_stock_threshold
                    ),
                    allow_backorder=inv.allow_backorder,
                    updated_at=inv.updated_at,
                )
                for inv, v, p, c, s in rows
            ],
            meta=_meta(page, page_size, total),
        )

    @staticmethod
    def adjust_inventory(
        db: Session,
        variant_id: UUID,
        payload: AdminInventoryAdjustRequest,
        *,
        actor_id: UUID,
    ) -> AdminInventoryItem:
        inv = db.scalar(
            select(Inventory).where(Inventory.variant_id == variant_id).with_for_update()
        )
        if inv is None:
            raise AppError(
                code="inventory_not_found",
                message="Inventory record not found for variant.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        new_on_hand = inv.quantity_on_hand + payload.quantity_delta
        if new_on_hand < inv.quantity_reserved:
            raise AppError(
                code="invalid_stock_adjustment",
                message=(
                    "Cannot reduce on-hand stock below reserved quantity "
                    f"({inv.quantity_reserved})."
                ),
                status_code=status.HTTP_409_CONFLICT,
            )
        before = inv.quantity_on_hand
        inv.quantity_on_hand = new_on_hand
        inv.version += 1
        if payload.low_stock_threshold is not None:
            inv.low_stock_threshold = payload.low_stock_threshold

        db.add(
            InventoryMovement(
                variant_id=variant_id,
                movement_type=payload.movement_type,
                quantity_delta=payload.quantity_delta,
                quantity_before=before,
                quantity_after=new_on_hand,
                reference_type="admin_adjustment",
                reason=payload.reason.strip(),
                performed_by=actor_id,
            )
        )
        _log(
            db,
            actor_id,
            "inventory.adjusted",
            "inventory",
            inv.id,
            {
                "variant_id": str(variant_id),
                "delta": payload.quantity_delta,
                "reason": payload.reason,
            },
        )
        db.commit()
        db.refresh(inv)
        row = db.execute(
            select(ProductVariant, Product, Color, Size)
            .join(Product, Product.id == ProductVariant.product_id)
            .join(Color, Color.id == ProductVariant.color_id)
            .join(Size, Size.id == ProductVariant.size_id)
            .where(ProductVariant.id == variant_id)
        ).one()
        v, p, c, s = row
        return AdminInventoryItem(
            variant_id=v.id,
            product_id=p.id,
            product_name=p.name,
            product_slug=p.slug,
            sku=v.sku,
            color_name=c.name,
            size_code=s.code,
            quantity_on_hand=inv.quantity_on_hand,
            quantity_reserved=inv.quantity_reserved,
            available=max(0, inv.quantity_on_hand - inv.quantity_reserved),
            low_stock_threshold=inv.low_stock_threshold,
            is_low_stock=(inv.quantity_on_hand - inv.quantity_reserved <= inv.low_stock_threshold),
            allow_backorder=inv.allow_backorder,
            updated_at=inv.updated_at,
        )

    @staticmethod
    def list_inventory_movements(
        db: Session, *, page: int = 1, page_size: int = 30
    ) -> AdminInventoryMovementListResponse:
        q = (
            select(InventoryMovement, ProductVariant.sku, Product.name)
            .join(ProductVariant, ProductVariant.id == InventoryMovement.variant_id)
            .join(Product, Product.id == ProductVariant.product_id)
        )
        total = int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
        rows = db.execute(
            q.order_by(InventoryMovement.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return AdminInventoryMovementListResponse(
            items=[
                AdminInventoryMovementItem(
                    id=m.id,
                    variant_id=m.variant_id,
                    sku=sku,
                    product_name=pname,
                    movement_type=m.movement_type,
                    quantity_delta=m.quantity_delta,
                    quantity_before=m.quantity_before,
                    quantity_after=m.quantity_after,
                    reason=m.reason,
                    created_at=m.created_at,
                )
                for m, sku, pname in rows
            ],
            meta=_meta(page, page_size, total),
        )

    # ---- 4. Orders ----
    @staticmethod
    def list_orders(
        db: Session,
        *,
        search: str | None = None,
        status_filter: str | None = None,
        payment_status: str | None = None,
        sort_by: str = "newest",
        page: int = 1,
        page_size: int = 20,
    ) -> AdminOrderListResponse:
        q = select(Order, User.email).outerjoin(User, User.id == Order.user_id)
        if search:
            pat = f"%{search.strip()}%"
            q = q.where(
                or_(
                    Order.order_number.ilike(pat),
                    Order.guest_email.ilike(pat),
                    User.email.ilike(pat),
                )
            )
        if status_filter:
            q = q.where(Order.status == status_filter.strip().lower())
        if payment_status:
            q = q.where(Order.payment_status == payment_status.strip().lower())

        total = int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
        order_col = {
            "oldest": Order.created_at.asc(),
            "total_desc": Order.total_minor.desc(),
            "total_asc": Order.total_minor.asc(),
        }.get(sort_by, Order.created_at.desc())

        rows = db.execute(
            q.order_by(order_col).offset((page - 1) * page_size).limit(page_size)
        ).all()
        oids = [o.id for o, _ in rows]
        item_counts = (
            dict(
                db.execute(
                    select(OrderItem.order_id, func.coalesce(func.sum(OrderItem.quantity), 0))
                    .where(OrderItem.order_id.in_(oids))
                    .group_by(OrderItem.order_id)
                ).all()
            )
            if oids
            else {}
        )
        return AdminOrderListResponse(
            items=[
                AdminOrderSummaryItem(
                    id=o.id,
                    order_number=o.order_number,
                    customer_email=u_email or o.guest_email or "Guest",
                    status=o.status,
                    payment_status=o.payment_status,
                    fulfillment_status=o.fulfillment_status,
                    subtotal_minor=o.subtotal_minor,
                    discount_minor=o.discount_minor,
                    shipping_minor=o.shipping_minor,
                    total_minor=o.total_minor,
                    currency=o.currency,
                    item_count=int(item_counts.get(o.id, 0)),
                    created_at=o.created_at,
                )
                for o, u_email in rows
            ],
            meta=_meta(page, page_size, total),
        )

    @staticmethod
    def get_order_detail(db: Session, order_id: UUID) -> OrderDetailResponse:
        order = OrderRepository.get_by_id(db, order_id)
        if order is None:
            raise AppError(
                code="order_not_found",
                message="Order not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return OrderRepository.build_order_detail(db, order)

    # ---- 5. Customers / Staff Users ----
    @staticmethod
    def list_customers(
        db: Session,
        *,
        search: str | None = None,
        role_slug: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> AdminCustomerListResponse:
        q = select(User)
        if search:
            pat = f"%{search.strip()}%"
            q = q.where(
                or_(
                    User.email.ilike(pat),
                    User.first_name.ilike(pat),
                    User.last_name.ilike(pat),
                )
            )
        if role_slug:
            q = (
                q.join(UserRole, UserRole.user_id == User.id)
                .join(Role, Role.id == UserRole.role_id)
                .where(Role.slug == role_slug.strip().lower())
            )
        total = int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
        users = list(
            db.scalars(
                q.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
            ).all()
        )
        uids = [u.id for u in users]
        order_stats = (
            {
                uid: (int(cnt), int(spent))
                for uid, cnt, spent in db.execute(
                    select(
                        Order.user_id,
                        func.count(Order.id),
                        func.coalesce(func.sum(Order.total_minor), 0),
                    )
                    .where(Order.user_id.in_(uids), Order.status.not_in(["cancelled"]))
                    .group_by(Order.user_id)
                ).all()
            }
            if uids
            else {}
        )
        role_map: dict[UUID, list[str]] = {}
        if uids:
            for uid, rslug in db.execute(
                select(UserRole.user_id, Role.slug)
                .join(Role, Role.id == UserRole.role_id)
                .where(UserRole.user_id.in_(uids))
            ).all():
                role_map.setdefault(uid, []).append(rslug)

        return AdminCustomerListResponse(
            items=[
                AdminCustomerItem(
                    id=u.id,
                    email=u.email,
                    first_name=u.first_name,
                    last_name=u.last_name,
                    phone=u.phone,
                    is_active=u.is_active,
                    is_email_verified=u.is_email_verified,
                    order_count=order_stats.get(u.id, (0, 0))[0],
                    total_spent_minor=order_stats.get(u.id, (0, 0))[1],
                    roles=sorted(role_map.get(u.id, [])),
                    created_at=u.created_at,
                )
                for u in users
            ],
            meta=_meta(page, page_size, total),
        )

    # ---- 6. Coupons CRUD ----
    @staticmethod
    def list_coupons(
        db: Session, *, search: str | None = None, page: int = 1, page_size: int = 20
    ) -> AdminCouponListResponse:
        q = select(Coupon)
        if search:
            pat = f"%{search.strip()}%"
            q = q.where(or_(Coupon.code.ilike(pat), Coupon.title.ilike(pat)))
        total = int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
        rows = list(
            db.scalars(
                q.order_by(Coupon.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
            ).all()
        )
        return AdminCouponListResponse(
            items=[
                AdminCouponItem(
                    id=c.id,
                    code=c.code,
                    title=c.title,
                    description=c.description,
                    discount_type=c.discount_type,
                    discount_value=c.discount_value,
                    min_order_amount_minor=c.min_order_amount_minor,
                    max_discount_amount_minor=c.max_discount_amount_minor,
                    usage_limit_total=c.usage_limit_total,
                    usage_limit_per_user=c.usage_limit_per_user,
                    used_count=c.used_count,
                    starts_at=c.starts_at,
                    ends_at=c.ends_at,
                    is_active=c.is_active,
                    created_at=c.created_at,
                )
                for c in rows
            ],
            meta=_meta(page, page_size, total),
        )

    @staticmethod
    def create_coupon(
        db: Session, payload: AdminCouponCreateRequest, *, actor_id: UUID
    ) -> AdminCouponItem:
        code = payload.code.strip().upper()
        if db.scalar(select(Coupon.id).where(Coupon.code == code)) is not None:
            raise AppError(
                code="coupon_exists",
                message=f"Coupon code '{code}' already exists.",
                status_code=status.HTTP_409_CONFLICT,
            )
        if payload.discount_type == "percentage" and payload.discount_value > 10000:
            raise AppError(
                code="invalid_discount",
                message="Percentage discount basis points cannot exceed 10000 (100%).",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        c = Coupon(
            code=code,
            title=payload.title.strip(),
            description=payload.description,
            discount_type=payload.discount_type,
            discount_value=payload.discount_value,
            min_order_amount_minor=payload.min_order_amount_minor,
            max_discount_amount_minor=payload.max_discount_amount_minor,
            usage_limit_total=payload.usage_limit_total,
            usage_limit_per_user=payload.usage_limit_per_user,
            is_active=payload.is_active,
        )
        db.add(c)
        db.flush()
        _log(db, actor_id, "coupon.created", "coupon", c.id, {"code": code})
        db.commit()
        db.refresh(c)
        return AdminCouponItem(
            id=c.id,
            code=c.code,
            title=c.title,
            description=c.description,
            discount_type=c.discount_type,
            discount_value=c.discount_value,
            min_order_amount_minor=c.min_order_amount_minor,
            max_discount_amount_minor=c.max_discount_amount_minor,
            usage_limit_total=c.usage_limit_total,
            usage_limit_per_user=c.usage_limit_per_user,
            used_count=c.used_count,
            starts_at=c.starts_at,
            ends_at=c.ends_at,
            is_active=c.is_active,
            created_at=c.created_at,
        )

    @staticmethod
    def update_coupon(
        db: Session, coupon_id: UUID, payload: AdminCouponUpdateRequest, *, actor_id: UUID
    ) -> AdminCouponItem:
        c = db.scalar(select(Coupon).where(Coupon.id == coupon_id))
        if c is None:
            raise AppError(
                code="coupon_not_found",
                message="Coupon not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        changes: dict[str, Any] = {}
        for f in (
            "title",
            "description",
            "discount_value",
            "min_order_amount_minor",
            "max_discount_amount_minor",
            "usage_limit_total",
            "is_active",
        ):
            val = getattr(payload, f)
            if val is not None:
                setattr(c, f, val)
                changes[f] = val
        _log(db, actor_id, "coupon.updated", "coupon", c.id, changes)
        db.commit()
        db.refresh(c)
        return AdminCouponItem(
            id=c.id,
            code=c.code,
            title=c.title,
            description=c.description,
            discount_type=c.discount_type,
            discount_value=c.discount_value,
            min_order_amount_minor=c.min_order_amount_minor,
            max_discount_amount_minor=c.max_discount_amount_minor,
            usage_limit_total=c.usage_limit_total,
            usage_limit_per_user=c.usage_limit_per_user,
            used_count=c.used_count,
            starts_at=c.starts_at,
            ends_at=c.ends_at,
            is_active=c.is_active,
            created_at=c.created_at,
        )

    @staticmethod
    def delete_coupon(db: Session, coupon_id: UUID, *, actor_id: UUID) -> None:
        c = db.scalar(select(Coupon).where(Coupon.id == coupon_id))
        if c is None:
            raise AppError(
                code="coupon_not_found",
                message="Coupon not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        c.is_active = False
        _log(db, actor_id, "coupon.deactivated", "coupon", c.id, {"code": c.code})
        db.commit()

    # ---- 7. Banners ----
    @staticmethod
    def list_banners(db: Session, *, page: int = 1, page_size: int = 20) -> AdminBannerListResponse:
        q = select(Banner)
        total = int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
        rows = list(
            db.scalars(
                q.order_by(Banner.placement.asc(), Banner.sort_order.asc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return AdminBannerListResponse(
            items=[
                AdminBannerItem(
                    id=b.id,
                    title=b.title,
                    subtitle=b.subtitle,
                    cta_label=b.cta_label,
                    cta_url=b.cta_url,
                    placement=b.placement,
                    sort_order=b.sort_order,
                    is_active=b.is_active,
                    created_at=b.created_at,
                )
                for b in rows
            ],
            meta=_meta(page, page_size, total),
        )

    @staticmethod
    def create_banner(
        db: Session, payload: AdminBannerCreateRequest, *, actor_id: UUID
    ) -> AdminBannerItem:
        b = Banner(
            title=payload.title.strip(),
            subtitle=payload.subtitle,
            cta_label=payload.cta_label,
            cta_url=payload.cta_url,
            placement=payload.placement,
            sort_order=payload.sort_order,
            is_active=payload.is_active,
        )
        db.add(b)
        db.flush()
        _log(db, actor_id, "banner.created", "banner", b.id, {"title": b.title})
        db.commit()
        db.refresh(b)
        return AdminBannerItem(
            id=b.id,
            title=b.title,
            subtitle=b.subtitle,
            cta_label=b.cta_label,
            cta_url=b.cta_url,
            placement=b.placement,
            sort_order=b.sort_order,
            is_active=b.is_active,
            created_at=b.created_at,
        )

    @staticmethod
    def delete_banner(db: Session, banner_id: UUID, *, actor_id: UUID) -> None:
        b = db.scalar(select(Banner).where(Banner.id == banner_id))
        if b is None:
            raise AppError(
                code="banner_not_found",
                message="Banner not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        db.delete(b)
        _log(db, actor_id, "banner.deleted", "banner", banner_id, {"title": b.title})
        db.commit()

    # ---- 8. Reviews Listing ----
    @staticmethod
    def list_reviews(
        db: Session,
        *,
        status_filter: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> AdminReviewListResponse:
        q = (
            select(Review, Product.name, Product.slug, User.email)
            .join(Product, Product.id == Review.product_id)
            .join(User, User.id == Review.user_id)
        )
        if status_filter:
            q = q.where(Review.status == status_filter.strip().lower())
        total = int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
        rows = db.execute(
            q.order_by(Review.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        ).all()
        return AdminReviewListResponse(
            items=[
                AdminReviewItem(
                    id=r.id,
                    product_id=r.product_id,
                    product_name=pname,
                    product_slug=pslug,
                    user_email=uemail,
                    rating=r.rating,
                    title=r.title,
                    body=r.body,
                    is_verified_purchase=r.is_verified_purchase,
                    status=r.status,
                    created_at=r.created_at,
                )
                for r, pname, pslug, uemail in rows
            ],
            meta=_meta(page, page_size, total),
        )

    # ---- 9. Returns Management ----
    @staticmethod
    def list_returns(
        db: Session,
        *,
        status_filter: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> AdminReturnListResponse:
        q = (
            select(ReturnRequest, Order.order_number, User.email)
            .join(Order, Order.id == ReturnRequest.order_id)
            .outerjoin(User, User.id == ReturnRequest.user_id)
        )
        if status_filter:
            q = q.where(ReturnRequest.status == status_filter.strip().lower())
        total = int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
        rows = db.execute(
            q.order_by(ReturnRequest.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return AdminReturnListResponse(
            items=[
                AdminReturnItem(
                    id=r.id,
                    return_number=r.return_number,
                    order_id=r.order_id,
                    order_number=onum,
                    customer_email=uemail,
                    request_type=r.request_type,
                    exchange_variant_id=r.exchange_variant_id,
                    status=r.status,
                    inspection_status=r.inspection_status,
                    reason=r.reason,
                    customer_notes=r.customer_notes,
                    admin_notes=r.admin_notes,
                    supporting_image_urls=list(r.supporting_image_urls or []),
                    requested_at=r.requested_at,
                    received_at=r.received_at,
                    resolved_at=r.resolved_at,
                    created_at=r.created_at,
                )
                for r, onum, uemail in rows
            ],
            meta=_meta(page, page_size, total),
        )

    @staticmethod
    def update_return(
        db: Session,
        return_id: UUID,
        payload: AdminReturnUpdateRequest,
        *,
        actor_id: UUID,
        settings: Settings | None = None,
    ) -> AdminReturnItem:
        ret = db.scalar(
            select(ReturnRequest).where(ReturnRequest.id == return_id).with_for_update()
        )
        if ret is None:
            raise AppError(
                code="return_not_found",
                message="Return request not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        prev = ret.status
        ret.status = payload.status
        if payload.inspection_status is not None:
            ret.inspection_status = payload.inspection_status
        if payload.admin_notes is not None:
            ret.admin_notes = payload.admin_notes
        if payload.status == "received" and ret.received_at is None:
            ret.received_at = datetime.now(UTC)
        if payload.status in {"rejected", "refunded", "closed"}:
            ret.resolved_at = datetime.now(UTC)

        # Optional restock of returned items upon receipt & passing inspection
        if payload.restock_items and ret.status == "received":
            r_items = list(
                db.execute(
                    select(ReturnItem, OrderItem)
                    .join(OrderItem, OrderItem.id == ReturnItem.order_item_id)
                    .where(ReturnItem.return_id == ret.id, ReturnItem.restock_approved.is_(False))
                ).all()
            )
            for ri, oi in r_items:
                if oi.variant_id is None:
                    continue
                inv = db.scalar(
                    select(Inventory).where(Inventory.variant_id == oi.variant_id).with_for_update()
                )
                if inv is not None:
                    before = inv.quantity_on_hand
                    inv.quantity_on_hand += ri.quantity
                    inv.version += 1
                    db.add(
                        InventoryMovement(
                            variant_id=oi.variant_id,
                            movement_type="return",
                            quantity_delta=ri.quantity,
                            quantity_before=before,
                            quantity_after=inv.quantity_on_hand,
                            reference_type="return",
                            reference_id=ret.id,
                            reason=f"Restocked from return #{ret.return_number}",
                            performed_by=actor_id,
                        )
                    )
                ri.restock_approved = True

        order = db.scalar(select(Order).where(Order.id == ret.order_id))
        email = db.scalar(select(User.email).where(User.id == ret.user_id)) if ret.user_id else None
        if ret.user_id is not None and order is not None:
            db.add(
                Notification(
                    user_id=ret.user_id,
                    channel="in_app",
                    notification_type="return_status_updated",
                    title=(
                        f"{ret.request_type.title()} #{ret.return_number} — "
                        f"{payload.status.replace('_', ' ').title()}"
                    ),
                    message=(
                        payload.admin_notes
                        or (
                            f"Your {ret.request_type} request for order #{order.order_number} "
                            f"is now {payload.status}."
                        )
                    ),
                    action_url="/account/returns",
                    is_read=False,
                )
            )
        if settings and email and order is not None:
            EmailService(settings).send_return_status_email(
                to_email=email,
                return_number=ret.return_number,
                order_number=order.order_number,
                status=payload.status,
                note=payload.admin_notes,
            )
        _log(
            db,
            actor_id,
            "return.updated",
            "return",
            ret.id,
            {
                "from": prev,
                "to": payload.status,
                "inspection_status": ret.inspection_status,
                "restock_items": payload.restock_items,
            },
        )
        db.commit()
        db.refresh(ret)
        return AdminReturnItem(
            id=ret.id,
            return_number=ret.return_number,
            order_id=ret.order_id,
            order_number=order.order_number if order else "",
            customer_email=email,
            request_type=ret.request_type,
            exchange_variant_id=ret.exchange_variant_id,
            status=ret.status,
            inspection_status=ret.inspection_status,
            reason=ret.reason,
            customer_notes=ret.customer_notes,
            admin_notes=ret.admin_notes,
            supporting_image_urls=list(ret.supporting_image_urls or []),
            requested_at=ret.requested_at,
            received_at=ret.received_at,
            resolved_at=ret.resolved_at,
            created_at=ret.created_at,
        )

    @staticmethod
    def update_return_policy(
        db: Session, payload: AdminReturnPolicyUpdateRequest, *, actor_id: UUID
    ) -> dict[str, Any]:
        setting = db.scalar(select(SiteSetting).where(SiteSetting.setting_key == "returns.policy"))
        new_val = payload.model_dump()
        if setting is None:
            setting = SiteSetting(
                setting_key="returns.policy",
                value_json=new_val,
                group_name="returns",
                description="Configurable return and exchange eligibility policy.",
                is_public=True,
                updated_by=actor_id,
            )
            db.add(setting)
        else:
            setting.value_json = new_val
            setting.updated_by = actor_id
        _log(db, actor_id, "returns.policy_updated", "site_setting", None, new_val)
        db.commit()
        return new_val

    # ---- 10. Refunds ----
    @staticmethod
    def list_refunds(db: Session, *, page: int = 1, page_size: int = 20) -> AdminRefundListResponse:
        q = select(Refund, Order.order_number).join(Order, Order.id == Refund.order_id)
        total = int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
        rows = db.execute(
            q.order_by(Refund.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        ).all()
        return AdminRefundListResponse(
            items=[
                AdminRefundItem(
                    id=rf.id,
                    order_id=rf.order_id,
                    order_number=onum,
                    provider=rf.provider,
                    provider_refund_id=rf.provider_refund_id,
                    currency=rf.currency,
                    amount_minor=rf.amount_minor,
                    status=rf.status,
                    reason=rf.reason,
                    refunded_at=rf.refunded_at,
                    created_at=rf.created_at,
                )
                for rf, onum in rows
            ],
            meta=_meta(page, page_size, total),
        )

    # ---- 11. Contact Messages ----
    @staticmethod
    def list_contact_messages(
        db: Session,
        *,
        status_filter: str | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> AdminContactMessageListResponse:
        q = select(ContactMessage)
        if status_filter:
            q = q.where(ContactMessage.status == status_filter.strip().lower())
        if search:
            pat = f"%{search.strip()}%"
            q = q.where(
                or_(
                    ContactMessage.email.ilike(pat),
                    ContactMessage.subject.ilike(pat),
                    ContactMessage.name.ilike(pat),
                )
            )
        total = int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
        rows = list(
            db.scalars(
                q.order_by(ContactMessage.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return AdminContactMessageListResponse(
            items=[
                AdminContactMessageItem(
                    id=m.id,
                    name=m.name,
                    email=m.email,
                    phone=m.phone,
                    subject=m.subject,
                    message=m.message,
                    status=m.status,
                    admin_notes=m.admin_notes,
                    resolved_at=m.resolved_at,
                    created_at=m.created_at,
                )
                for m in rows
            ],
            meta=_meta(page, page_size, total),
        )

    @staticmethod
    def update_contact_message(
        db: Session,
        message_id: UUID,
        payload: AdminContactMessageUpdateRequest,
        *,
        actor_id: UUID,
        settings: Settings | None = None,
    ) -> AdminContactMessageItem:
        m = db.scalar(select(ContactMessage).where(ContactMessage.id == message_id))
        if m is None:
            raise AppError(
                code="message_not_found",
                message="Contact message not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        m.status = payload.status
        m.assigned_to = actor_id
        if payload.admin_notes is not None:
            m.admin_notes = payload.admin_notes
        if payload.status == "resolved":
            m.resolved_at = datetime.now(UTC)
        if settings:
            EmailService(settings).send_support_update_email(
                to_email=m.email,
                subject=m.subject,
                status=payload.status,
                note=payload.admin_notes,
            )
        _log(db, actor_id, "contact.updated", "contact_message", m.id, {"status": payload.status})
        db.commit()
        db.refresh(m)
        return AdminContactMessageItem(
            id=m.id,
            name=m.name,
            email=m.email,
            phone=m.phone,
            subject=m.subject,
            message=m.message,
            status=m.status,
            admin_notes=m.admin_notes,
            resolved_at=m.resolved_at,
            created_at=m.created_at,
        )

    # ---- 12. Newsletter ----
    @staticmethod
    def list_newsletter(
        db: Session, *, search: str | None = None, page: int = 1, page_size: int = 30
    ) -> AdminNewsletterListResponse:
        q = select(NewsletterSubscriber)
        if search:
            q = q.where(NewsletterSubscriber.email.ilike(f"%{search.strip()}%"))
        total = int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
        rows = list(
            db.scalars(
                q.order_by(NewsletterSubscriber.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return AdminNewsletterListResponse(
            items=[
                AdminNewsletterItem(
                    id=n.id,
                    email=n.email,
                    source=n.source,
                    is_active=n.is_active,
                    subscribed_at=n.subscribed_at,
                    unsubscribed_at=n.unsubscribed_at,
                )
                for n in rows
            ],
            meta=_meta(page, page_size, total),
        )

    @staticmethod
    def update_newsletter(
        db: Session,
        sub_id: UUID,
        payload: AdminNewsletterUpdateRequest,
        *,
        actor_id: UUID,
    ) -> AdminNewsletterItem:
        n = db.scalar(select(NewsletterSubscriber).where(NewsletterSubscriber.id == sub_id))
        if n is None:
            raise AppError(
                code="subscriber_not_found",
                message="Subscriber not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        n.is_active = payload.is_active
        n.unsubscribed_at = None if payload.is_active else datetime.now(UTC)
        _log(
            db,
            actor_id,
            "newsletter.updated",
            "newsletter",
            n.id,
            {"is_active": payload.is_active},
        )
        db.commit()
        db.refresh(n)
        return AdminNewsletterItem(
            id=n.id,
            email=n.email,
            source=n.source,
            is_active=n.is_active,
            subscribed_at=n.subscribed_at,
            unsubscribed_at=n.unsubscribed_at,
        )

    # ---- 13. Site Settings ----
    @staticmethod
    def list_settings(db: Session) -> list[AdminSiteSettingItem]:
        rows = list(
            db.scalars(
                select(SiteSetting).order_by(
                    SiteSetting.group_name.asc(), SiteSetting.setting_key.asc()
                )
            ).all()
        )
        return [
            AdminSiteSettingItem(
                id=s.id,
                setting_key=s.setting_key,
                value_json=dict(s.value_json or {}),
                group_name=s.group_name,
                description=s.description,
                is_public=s.is_public,
                updated_at=s.updated_at,
            )
            for s in rows
        ]

    # ---- 14. Activity Logs ----
    @staticmethod
    def list_activity_logs(
        db: Session,
        *,
        action: str | None = None,
        entity_type: str | None = None,
        page: int = 1,
        page_size: int = 30,
    ) -> AdminActivityLogListResponse:
        q = select(AdminActivityLog, User.email).outerjoin(
            User, User.id == AdminActivityLog.actor_user_id
        )
        if action:
            q = q.where(AdminActivityLog.action.ilike(f"%{action.strip()}%"))
        if entity_type:
            q = q.where(AdminActivityLog.entity_type == entity_type.strip().lower())
        total = int(db.scalar(select(func.count()).select_from(q.subquery())) or 0)
        rows = db.execute(
            q.order_by(AdminActivityLog.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return AdminActivityLogListResponse(
            items=[
                AdminActivityLogItem(
                    id=log.id,
                    actor_email=uemail,
                    action=log.action,
                    entity_type=log.entity_type,
                    entity_id=log.entity_id,
                    changes_json=dict(log.changes_json or {}),
                    created_at=log.created_at,
                )
                for log, uemail in rows
            ],
            meta=_meta(page, page_size, total),
        )

    # ---- 15. Roles & Staff Assignment ----
    @staticmethod
    def list_roles(db: Session) -> list[AdminRoleItem]:
        roles = list(db.scalars(select(Role).order_by(Role.name.asc())).all())
        rp_rows = db.execute(
            select(RolePermission.role_id, Permission.code).join(
                Permission, Permission.id == RolePermission.permission_id
            )
        ).all()
        perm_map: dict[UUID, list[str]] = {}
        for rid, code in rp_rows:
            perm_map.setdefault(rid, []).append(code)
        return [
            AdminRoleItem(
                id=r.id,
                name=r.name,
                slug=r.slug,
                description=r.description,
                is_system=r.is_system,
                permissions=sorted(perm_map.get(r.id, [])),
            )
            for r in roles
        ]

    @staticmethod
    def update_user_roles(
        db: Session,
        target_user_id: UUID,
        payload: AdminStaffUserUpdateRolesRequest,
        *,
        actor_id: UUID,
    ) -> list[str]:
        target = db.scalar(select(User).where(User.id == target_user_id))
        if target is None:
            raise AppError(
                code="user_not_found",
                message="User not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        slugs = sorted({s.strip().lower() for s in payload.role_slugs if s.strip()})
        roles = list(db.scalars(select(Role).where(Role.slug.in_(slugs))).all())
        found_slugs = {r.slug for r in roles}
        missing = set(slugs) - found_slugs
        if missing:
            raise AppError(
                code="invalid_role",
                message=f"Unknown role slug(s): {', '.join(sorted(missing))}",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        db.query(UserRole).filter(UserRole.user_id == target_user_id).delete()
        for r in roles:
            db.add(UserRole(user_id=target_user_id, role_id=r.id))
        _log(
            db,
            actor_id,
            "user.roles_updated",
            "user",
            target_user_id,
            {"email": target.email, "roles": slugs},
        )
        db.commit()
        return slugs
