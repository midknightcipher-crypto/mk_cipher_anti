"""Customer account dashboard, reviews, returns, and notification services."""

import secrets
from datetime import UTC, datetime, timedelta
from math import ceil
from uuid import UUID

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.auth import Address, User
from app.models.catalog import Color, Inventory, Product, ProductImage, ProductVariant, Size
from app.models.content_ops import ContactMessage, Notification, SiteSetting
from app.models.media import MediaAsset
from app.models.orders import Order, OrderItem, ReturnRequest
from app.models.returns_reviews import ReturnItem, Review
from app.models.shopping import RecentlyViewedProduct, Wishlist, WishlistItem
from app.schemas.account import (
    AccountSummaryResponse,
    CreateReturnRequestInput,
    CustomerReviewItem,
    CustomerReviewListResponse,
    EligibleOrderItem,
    EligibleReturnOrderResponse,
    ExchangeVariantOption,
    NotificationItem,
    NotificationListResponse,
    NotificationReadAllResponse,
    ReturnItemSummary,
    ReturnPolicyResponse,
    ReturnRequestListResponse,
    ReturnRequestResponse,
)
from app.schemas.storefront import PaginationMeta


class AccountService:
    @staticmethod
    def get_summary(db: Session, user_id: UUID) -> AccountSummaryResponse:
        order_count = int(
            db.scalar(select(func.count(Order.id)).where(Order.user_id == user_id)) or 0
        )
        active_orders = int(
            db.scalar(
                select(func.count(Order.id)).where(
                    Order.user_id == user_id,
                    Order.status.in_(["pending_payment", "confirmed", "processing", "shipped"]),
                )
            )
            or 0
        )
        wl_id = db.scalar(select(Wishlist.id).where(Wishlist.user_id == user_id))
        wishlist_count = (
            int(
                db.scalar(
                    select(func.count(WishlistItem.id)).where(WishlistItem.wishlist_id == wl_id)
                )
                or 0
            )
            if wl_id
            else 0
        )
        address_count = int(
            db.scalar(select(func.count(Address.id)).where(Address.user_id == user_id)) or 0
        )
        review_count = int(
            db.scalar(select(func.count(Review.id)).where(Review.user_id == user_id)) or 0
        )
        return_count = int(
            db.scalar(select(func.count(ReturnRequest.id)).where(ReturnRequest.user_id == user_id))
            or 0
        )
        unread_notifications = int(
            db.scalar(
                select(func.count(Notification.id)).where(
                    Notification.user_id == user_id, Notification.is_read.is_(False)
                )
            )
            or 0
        )
        recently_viewed = int(
            db.scalar(
                select(func.count(RecentlyViewedProduct.id)).where(
                    RecentlyViewedProduct.user_id == user_id
                )
            )
            or 0
        )
        return AccountSummaryResponse(
            order_count=order_count,
            active_orders_count=active_orders,
            wishlist_count=wishlist_count,
            address_count=address_count,
            review_count=review_count,
            return_count=return_count,
            unread_notifications_count=unread_notifications,
            recently_viewed_count=recently_viewed,
        )

    @staticmethod
    def list_my_reviews(
        db: Session, user_id: UUID, *, page: int = 1, page_size: int = 12
    ) -> CustomerReviewListResponse:
        query = (
            select(Review, Product.name, Product.slug)
            .join(Product, Product.id == Review.product_id)
            .where(Review.user_id == user_id)
        )
        total_items = int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)
        total_pages = ceil(total_items / page_size) if total_items > 0 else 0

        rows = db.execute(
            query.order_by(Review.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        ).all()

        prod_ids = list({r.product_id for r, _, _ in rows})
        img_map: dict[UUID, str] = {}
        if prod_ids:
            img_rows = db.execute(
                select(ProductImage.product_id, MediaAsset.secure_url)
                .join(MediaAsset, MediaAsset.id == ProductImage.media_asset_id)
                .where(ProductImage.product_id.in_(prod_ids))
                .order_by(
                    ProductImage.product_id,
                    ProductImage.is_primary.desc(),
                    ProductImage.sort_order.asc(),
                )
            ).all()
            for pid, url in img_rows:
                img_map.setdefault(pid, url)

        return CustomerReviewListResponse(
            items=[
                CustomerReviewItem(
                    id=rev.id,
                    product_id=rev.product_id,
                    product_name=pname,
                    product_slug=pslug,
                    product_image_url=img_map.get(rev.product_id),
                    rating=rev.rating,
                    title=rev.title,
                    body=rev.body,
                    is_verified_purchase=rev.is_verified_purchase,
                    status=rev.status,
                    created_at=rev.created_at,
                )
                for rev, pname, pslug in rows
            ],
            meta=PaginationMeta(
                page=page, page_size=page_size, total_items=total_items, total_pages=total_pages
            ),
        )

    @staticmethod
    def delete_my_review(db: Session, user_id: UUID, review_id: UUID) -> None:
        review = db.scalar(select(Review).where(Review.id == review_id))
        if review is None:
            raise AppError(
                code="review_not_found",
                message="Review not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if review.user_id != user_id:
            raise AppError(
                code="forbidden",
                message="You can only delete your own reviews.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        db.delete(review)
        db.commit()

    @staticmethod
    def get_return_policy(db: Session) -> ReturnPolicyResponse:
        setting = db.scalar(select(SiteSetting).where(SiteSetting.setting_key == "returns.policy"))
        raw = setting.value_json if setting and isinstance(setting.value_json, dict) else {}
        return ReturnPolicyResponse(
            return_window_days=int(raw.get("return_window_days", 14)),
            exchange_enabled=bool(raw.get("exchange_enabled", True)),
            require_delivered=bool(raw.get("require_delivered", True)),
            require_images_for_damaged=bool(raw.get("require_images_for_damaged", False)),
            max_supporting_images=int(raw.get("max_supporting_images", 4)),
            allowed_reasons=list(
                raw.get(
                    "allowed_reasons",
                    [
                        "Size too small",
                        "Size too large",
                        "Fit not as expected",
                        "Damaged or defective",
                        "Wrong item received",
                        "Changed mind",
                    ],
                )
            ),
        )

    @staticmethod
    def list_eligible_return_orders(
        db: Session, user_id: UUID
    ) -> list[EligibleReturnOrderResponse]:
        policy = AccountService.get_return_policy(db)
        now = datetime.now(UTC)
        q = select(Order).where(Order.user_id == user_id)
        if policy.require_delivered:
            q = q.where(Order.status == "delivered")
        else:
            q = q.where(Order.status.in_(["delivered", "shipped"]))
        orders = list(db.scalars(q.order_by(Order.created_at.desc()).limit(30)).all())
        if not orders:
            return []

        active_ret_order_ids = set(
            db.scalars(
                select(ReturnRequest.order_id).where(
                    ReturnRequest.order_id.in_([o.id for o in orders]),
                    ReturnRequest.status.in_(
                        ["requested", "approved", "pickup_scheduled", "received"]
                    ),
                )
            ).all()
        )
        results: list[EligibleReturnOrderResponse] = []
        for o in orders:
            if o.id in active_ret_order_ids:
                continue
            ref_dt = o.updated_at or o.placed_at or o.created_at
            eligible_until = (
                ref_dt + timedelta(days=policy.return_window_days)
                if policy.return_window_days > 0
                else None
            )
            if eligible_until and now > eligible_until:
                continue
            ois = list(db.scalars(select(OrderItem).where(OrderItem.order_id == o.id)).all())
            prod_ids = list({i.product_id for i in ois if i.product_id})
            exch_map: dict[UUID, list[ExchangeVariantOption]] = {}
            if policy.exchange_enabled and prod_ids:
                vrows = db.execute(
                    select(ProductVariant, Color, Size, Inventory)
                    .join(Color, Color.id == ProductVariant.color_id)
                    .join(Size, Size.id == ProductVariant.size_id)
                    .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
                    .where(
                        ProductVariant.product_id.in_(prod_ids),
                        ProductVariant.is_active.is_(True),
                    )
                ).all()
                for v, c, s, inv in vrows:
                    avail = max(0, inv.quantity_on_hand - inv.quantity_reserved) if inv else 0
                    if avail > 0:
                        exch_map.setdefault(v.product_id, []).append(
                            ExchangeVariantOption(
                                variant_id=v.id,
                                sku=v.sku,
                                color_name=c.name,
                                size_code=s.code,
                                available=avail,
                            )
                        )
            results.append(
                EligibleReturnOrderResponse(
                    order_id=o.id,
                    order_number=o.order_number,
                    status=o.status,
                    delivered_at=ref_dt,
                    eligible_until=eligible_until,
                    items=[
                        EligibleOrderItem(
                            order_item_id=oi.id,
                            product_id=oi.product_id,
                            variant_id=oi.variant_id,
                            product_name=oi.product_name_snapshot,
                            sku=oi.sku_snapshot,
                            color_name=oi.color_snapshot,
                            size_code=oi.size_snapshot,
                            quantity=oi.quantity,
                            image_url=oi.image_url_snapshot,
                            exchange_options=exch_map.get(oi.product_id, [])
                            if oi.product_id
                            else [],
                        )
                        for oi in ois
                    ],
                )
            )
        return results

    @staticmethod
    def list_my_support_messages(db: Session, user_id: UUID) -> list[dict[str, object]]:
        email = db.scalar(select(User.email).where(User.id == user_id))
        if not email:
            return []
        rows = list(
            db.scalars(
                select(ContactMessage)
                .where(func.lower(ContactMessage.email) == email.lower())
                .order_by(ContactMessage.created_at.desc())
                .limit(30)
            ).all()
        )
        return [
            {
                "id": str(m.id),
                "subject": m.subject,
                "message": m.message,
                "status": m.status,
                "admin_notes": m.admin_notes,
                "resolved_at": m.resolved_at.isoformat() if m.resolved_at else None,
                "created_at": m.created_at.isoformat(),
            }
            for m in rows
        ]

    @staticmethod
    def _build_return_response(
        db: Session, ret: ReturnRequest, order_number: str
    ) -> ReturnRequestResponse:
        rows = db.execute(
            select(ReturnItem, OrderItem.product_name_snapshot, OrderItem.sku_snapshot)
            .join(OrderItem, OrderItem.id == ReturnItem.order_item_id)
            .where(ReturnItem.return_id == ret.id)
        ).all()
        return ReturnRequestResponse(
            id=ret.id,
            return_number=ret.return_number,
            order_id=ret.order_id,
            order_number=order_number,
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
            items=[
                ReturnItemSummary(
                    id=ri.id,
                    order_item_id=ri.order_item_id,
                    product_name_snapshot=pname,
                    sku_snapshot=sku,
                    quantity=ri.quantity,
                    condition_notes=ri.condition_notes,
                    restock_approved=ri.restock_approved,
                )
                for ri, pname, sku in rows
            ],
        )

    @staticmethod
    def list_my_returns(
        db: Session, user_id: UUID, *, page: int = 1, page_size: int = 10
    ) -> ReturnRequestListResponse:
        query = (
            select(ReturnRequest, Order.order_number)
            .join(Order, Order.id == ReturnRequest.order_id)
            .where(ReturnRequest.user_id == user_id)
        )
        total_items = int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)
        total_pages = ceil(total_items / page_size) if total_items > 0 else 0
        rows = db.execute(
            query.order_by(ReturnRequest.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return ReturnRequestListResponse(
            items=[AccountService._build_return_response(db, ret, onum) for ret, onum in rows],
            meta=PaginationMeta(
                page=page, page_size=page_size, total_items=total_items, total_pages=total_pages
            ),
        )

    @staticmethod
    def create_return_request(
        db: Session, user_id: UUID, payload: CreateReturnRequestInput
    ) -> ReturnRequestResponse:
        policy = AccountService.get_return_policy(db)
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
        if order.user_id != user_id:
            raise AppError(
                code="forbidden",
                message="You can only request returns for your own orders.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if policy.require_delivered and order.status != "delivered":
            raise AppError(
                code="return_not_eligible",
                message="Return requests can only be submitted for delivered orders.",
                status_code=status.HTTP_409_CONFLICT,
            )
        if policy.return_window_days > 0:
            ref_dt = order.updated_at or order.placed_at or order.created_at
            if datetime.now(UTC) > ref_dt + timedelta(days=policy.return_window_days):
                raise AppError(
                    code="return_window_expired",
                    message=(
                        f"The {policy.return_window_days}-day return window for this order "
                        "has expired."
                    ),
                    status_code=status.HTTP_409_CONFLICT,
                )
        if payload.request_type == "exchange":
            if not policy.exchange_enabled:
                raise AppError(
                    code="exchange_disabled",
                    message="Exchanges are currently disabled by store policy.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            if payload.exchange_variant_id is None:
                raise AppError(
                    code="exchange_variant_required",
                    message="Please select a replacement size/color variant for exchange.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            ev = db.scalar(
                select(ProductVariant).where(
                    ProductVariant.id == payload.exchange_variant_id,
                    ProductVariant.is_active.is_(True),
                )
            )
            if ev is None:
                raise AppError(
                    code="exchange_variant_invalid",
                    message="Selected replacement variant is unavailable.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        if len(payload.supporting_image_urls) > policy.max_supporting_images:
            raise AppError(
                code="too_many_images",
                message=f"At most {policy.max_supporting_images} supporting images allowed.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if (
            policy.require_images_for_damaged
            and "damaged" in payload.reason.lower()
            and not payload.supporting_image_urls
        ):
            raise AppError(
                code="supporting_image_required",
                message="Please upload a supporting photo for damaged item requests.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        existing_active = db.scalar(
            select(ReturnRequest.id).where(
                ReturnRequest.order_id == order.id,
                ReturnRequest.status.in_(["requested", "approved", "pickup_scheduled", "received"]),
            )
        )
        if existing_active is not None:
            raise AppError(
                code="return_already_exists",
                message=f"An active return request already exists for order #{order.order_number}.",
                status_code=status.HTTP_409_CONFLICT,
            )

        order_items = {
            oi.id: oi
            for oi in db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
        }
        if not order_items:
            raise AppError(
                code="order_empty",
                message="This order has no items eligible for return.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        now = datetime.now(UTC)
        prefix = "EXC" if payload.request_type == "exchange" else "RET"
        ret_number = f"{prefix}-{now.strftime('%y%m%d')}-{secrets.token_hex(3).upper()}"
        ret = ReturnRequest(
            return_number=ret_number,
            order_id=order.id,
            user_id=user_id,
            request_type=payload.request_type,
            exchange_variant_id=payload.exchange_variant_id,
            status="requested",
            inspection_status="pending",
            reason=payload.reason.strip(),
            customer_notes=payload.customer_notes.strip() if payload.customer_notes else None,
            supporting_image_urls=list(payload.supporting_image_urls),
            requested_at=now,
        )
        db.add(ret)
        db.flush()

        # Attach specified items (validated strictly against this order) or all order items
        if payload.items:
            for item_in in payload.items:
                oi = order_items.get(item_in.order_item_id)
                if oi is None:
                    raise AppError(
                        code="invalid_order_item",
                        message="Selected item does not belong to this order.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
                if item_in.quantity > oi.quantity:
                    raise AppError(
                        code="invalid_return_quantity",
                        message=(
                            f"Cannot return more than {oi.quantity} unit(s) of {oi.sku_snapshot}."
                        ),
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
                db.add(
                    ReturnItem(
                        return_id=ret.id,
                        order_item_id=oi.id,
                        quantity=item_in.quantity,
                        condition_notes=item_in.condition_notes,
                    )
                )
        else:
            for oi in order_items.values():
                db.add(
                    ReturnItem(
                        return_id=ret.id,
                        order_item_id=oi.id,
                        quantity=oi.quantity,
                    )
                )

        db.add(
            Notification(
                user_id=user_id,
                channel="in_app",
                notification_type="return_requested",
                title=f"Return Requested — #{ret_number}",
                message=(
                    f"Your return request for order #{order.order_number} has been submitted "
                    "and is pending review."
                ),
                action_url="/account/returns",
                is_read=False,
            )
        )
        db.commit()
        db.refresh(ret)
        return AccountService._build_return_response(db, ret, order.order_number)

    @staticmethod
    def list_notifications(
        db: Session,
        user_id: UUID,
        *,
        unread_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> NotificationListResponse:
        base = select(Notification).where(Notification.user_id == user_id)
        if unread_only:
            base = base.where(Notification.is_read.is_(False))
        total_items = int(db.scalar(select(func.count()).select_from(base.subquery())) or 0)
        total_pages = ceil(total_items / page_size) if total_items > 0 else 0
        unread_count = int(
            db.scalar(
                select(func.count(Notification.id)).where(
                    Notification.user_id == user_id, Notification.is_read.is_(False)
                )
            )
            or 0
        )
        rows = list(
            db.scalars(
                base.order_by(Notification.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return NotificationListResponse(
            items=[
                NotificationItem(
                    id=n.id,
                    channel=n.channel,
                    notification_type=n.notification_type,
                    title=n.title,
                    message=n.message,
                    action_url=n.action_url,
                    is_read=n.is_read,
                    read_at=n.read_at,
                    created_at=n.created_at,
                )
                for n in rows
            ],
            unread_count=unread_count,
            meta=PaginationMeta(
                page=page, page_size=page_size, total_items=total_items, total_pages=total_pages
            ),
        )

    @staticmethod
    def set_notification_read(
        db: Session, user_id: UUID, notification_id: UUID, *, is_read: bool
    ) -> NotificationItem:
        notif = db.scalar(select(Notification).where(Notification.id == notification_id))
        if notif is None:
            raise AppError(
                code="notification_not_found",
                message="Notification not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if notif.user_id != user_id:
            raise AppError(
                code="forbidden",
                message="You can only update your own notifications.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        notif.is_read = is_read
        notif.read_at = datetime.now(UTC) if is_read else None
        db.commit()
        db.refresh(notif)
        return NotificationItem(
            id=notif.id,
            channel=notif.channel,
            notification_type=notif.notification_type,
            title=notif.title,
            message=notif.message,
            action_url=notif.action_url,
            is_read=notif.is_read,
            read_at=notif.read_at,
            created_at=notif.created_at,
        )

    @staticmethod
    def mark_all_notifications_read(db: Session, user_id: UUID) -> NotificationReadAllResponse:
        rows = list(
            db.scalars(
                select(Notification).where(
                    Notification.user_id == user_id, Notification.is_read.is_(False)
                )
            ).all()
        )
        now = datetime.now(UTC)
        for n in rows:
            n.is_read = True
            n.read_at = now
        db.commit()
        return NotificationReadAllResponse(updated_count=len(rows), unread_count=0)
