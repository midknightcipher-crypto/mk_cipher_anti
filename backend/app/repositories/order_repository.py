"""Data access layer for orders, immutable snapshots, status history, and payments."""

from math import ceil
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.orders import Order, OrderItem, OrderStatusHistory, Payment
from app.schemas.order import (
    OrderDetailResponse,
    OrderItemResponse,
    OrderListResponse,
    OrderStatusEventResponse,
    OrderSummaryResponse,
    PaymentSummaryResponse,
)
from app.schemas.storefront import PaginationMeta

CANCELLABLE_STATUSES = {"pending_payment", "confirmed", "processing"}


class OrderRepository:
    @staticmethod
    def get_by_id(db: Session, order_id: UUID) -> Order | None:
        return db.scalar(select(Order).where(Order.id == order_id))

    @staticmethod
    def get_by_number(db: Session, order_number: str) -> Order | None:
        return db.scalar(select(Order).where(Order.order_number == order_number.strip().upper()))

    @staticmethod
    def get_by_idempotency_key(db: Session, key: str) -> Order | None:
        return db.scalar(select(Order).where(Order.idempotency_key == key))

    @staticmethod
    def build_order_detail(
        db: Session,
        order: Order,
        *,
        guest_access_token: str | None = None,
    ) -> OrderDetailResponse:
        items = list(
            db.scalars(
                select(OrderItem)
                .where(OrderItem.order_id == order.id)
                .order_by(OrderItem.created_at.asc())
            ).all()
        )
        history = list(
            db.scalars(
                select(OrderStatusHistory)
                .where(OrderStatusHistory.order_id == order.id)
                .order_by(OrderStatusHistory.created_at.asc())
            ).all()
        )
        payments = list(
            db.scalars(
                select(Payment)
                .where(Payment.order_id == order.id)
                .order_by(Payment.created_at.desc())
            ).all()
        )

        return OrderDetailResponse(
            id=order.id,
            order_number=order.order_number,
            user_id=order.user_id,
            guest_email=order.guest_email,
            currency=order.currency,
            status=order.status,
            payment_status=order.payment_status,
            fulfillment_status=order.fulfillment_status,
            subtotal_minor=order.subtotal_minor,
            discount_minor=order.discount_minor,
            shipping_minor=order.shipping_minor,
            tax_minor=order.tax_minor,
            total_minor=order.total_minor,
            coupon_code_snapshot=order.coupon_code_snapshot,
            shipping_address_snapshot=dict(order.shipping_address_snapshot or {}),
            billing_address_snapshot=dict(order.billing_address_snapshot or {}),
            customer_notes=order.customer_notes,
            can_cancel=order.status in CANCELLABLE_STATUSES,
            placed_at=order.placed_at,
            paid_at=order.paid_at,
            cancelled_at=order.cancelled_at,
            created_at=order.created_at,
            items=[
                OrderItemResponse(
                    id=i.id,
                    product_id=i.product_id,
                    variant_id=i.variant_id,
                    sku_snapshot=i.sku_snapshot,
                    product_name_snapshot=i.product_name_snapshot,
                    color_snapshot=i.color_snapshot,
                    size_snapshot=i.size_snapshot,
                    image_url_snapshot=i.image_url_snapshot,
                    quantity=i.quantity,
                    unit_price_minor=i.unit_price_minor,
                    discount_minor=i.discount_minor,
                    tax_minor=i.tax_minor,
                    line_total_minor=i.line_total_minor,
                )
                for i in items
            ],
            status_history=[
                OrderStatusEventResponse(
                    id=h.id,
                    from_status=h.from_status,
                    to_status=h.to_status,
                    note=h.note,
                    created_at=h.created_at,
                )
                for h in history
            ],
            payments=[
                PaymentSummaryResponse(
                    id=p.id,
                    provider=p.provider,
                    provider_payment_intent_id=p.provider_payment_intent_id,
                    provider_charge_id=p.provider_charge_id,
                    status=p.status,
                    currency=p.currency,
                    amount_minor=p.amount_minor,
                    payment_method_type=p.payment_method_type,
                    failure_code=p.failure_code,
                    failure_message=p.failure_message,
                    paid_at=p.paid_at,
                    created_at=p.created_at,
                )
                for p in payments
            ],
            guest_access_token=guest_access_token,
        )

    @staticmethod
    def list_orders_for_user(
        db: Session,
        user_id: UUID,
        *,
        page: int = 1,
        page_size: int = 10,
    ) -> OrderListResponse:
        base = select(Order).where(Order.user_id == user_id)
        total_items = int(db.scalar(select(func.count()).select_from(base.subquery())) or 0)
        total_pages = ceil(total_items / page_size) if total_items > 0 else 0

        orders = list(
            db.scalars(
                base.order_by(Order.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        if not orders:
            return OrderListResponse(
                items=[],
                meta=PaginationMeta(
                    page=page, page_size=page_size, total_items=total_items, total_pages=total_pages
                ),
            )

        order_ids = [o.id for o in orders]
        item_rows = db.execute(
            select(
                OrderItem.order_id,
                func.coalesce(func.sum(OrderItem.quantity), 0),
                func.max(OrderItem.image_url_snapshot),
            )
            .where(OrderItem.order_id.in_(order_ids))
            .group_by(OrderItem.order_id)
        ).all()
        item_stats = {oid: (int(qty), img) for oid, qty, img in item_rows}

        pay_rows = db.execute(
            select(Payment.order_id, Payment.provider)
            .where(Payment.order_id.in_(order_ids))
            .order_by(Payment.created_at.desc())
        ).all()
        pay_methods: dict[UUID, str] = {}
        for oid, provider in pay_rows:
            pay_methods.setdefault(oid, provider)

        return OrderListResponse(
            items=[
                OrderSummaryResponse(
                    id=o.id,
                    order_number=o.order_number,
                    currency=o.currency,
                    status=o.status,
                    payment_status=o.payment_status,
                    fulfillment_status=o.fulfillment_status,
                    item_count=item_stats.get(o.id, (0, None))[0],
                    subtotal_minor=o.subtotal_minor,
                    discount_minor=o.discount_minor,
                    shipping_minor=o.shipping_minor,
                    tax_minor=o.tax_minor,
                    total_minor=o.total_minor,
                    coupon_code_snapshot=o.coupon_code_snapshot,
                    payment_method=pay_methods.get(o.id),
                    primary_image_url=item_stats.get(o.id, (0, None))[1],
                    placed_at=o.placed_at,
                    created_at=o.created_at,
                )
                for o in orders
            ],
            meta=PaginationMeta(
                page=page, page_size=page_size, total_items=total_items, total_pages=total_pages
            ),
        )
