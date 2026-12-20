from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Order(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending_payment', 'confirmed', 'processing', 'shipped', "
            "'delivered', 'cancelled', 'refunded', 'partially_refunded')",
            name="orders_status_valid",
        ),
        CheckConstraint(
            "payment_status IN ('pending', 'authorized', 'paid', 'failed', "
            "'refunded', 'partially_refunded')",
            name="orders_payment_status_valid",
        ),
        CheckConstraint(
            "fulfillment_status IN ('unfulfilled', 'processing', 'shipped', "
            "'delivered', 'returned', 'cancelled')",
            name="orders_fulfillment_status_valid",
        ),
        CheckConstraint("subtotal_minor >= 0", name="orders_subtotal_non_negative"),
        CheckConstraint("discount_minor >= 0", name="orders_discount_non_negative"),
        CheckConstraint("shipping_minor >= 0", name="orders_shipping_non_negative"),
        CheckConstraint("tax_minor >= 0", name="orders_tax_non_negative"),
        CheckConstraint("total_minor >= 0", name="orders_total_non_negative"),
        CheckConstraint(
            "user_id IS NOT NULL OR guest_email IS NOT NULL", name="orders_buyer_present"
        ),
        Index("ix_orders_user_created", "user_id", "created_at"),
        Index("ix_orders_status_created", "status", "created_at"),
        Index("ix_orders_payment_status", "payment_status"),
    )

    order_number: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    guest_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="INR", server_default="INR"
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending_payment", server_default="pending_payment"
    )
    payment_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending", server_default="pending"
    )
    fulfillment_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="unfulfilled", server_default="unfulfilled"
    )
    subtotal_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    discount_minor: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    shipping_minor: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    tax_minor: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    total_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    coupon_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("coupons.id", ondelete="SET NULL"),
        nullable=True,
    )
    coupon_code_snapshot: Mapped[str | None] = mapped_column(String(50), nullable=True)
    shipping_address_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    billing_address_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    customer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    internal_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    placed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True)

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    status_history: Mapped[list["OrderStatusHistory"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    payments: Mapped[list["Payment"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    shipments: Mapped[list["Shipment"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class OrderItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="order_items_quantity_positive"),
        CheckConstraint("unit_price_minor >= 0", name="order_items_unit_price_non_negative"),
        CheckConstraint("discount_minor >= 0", name="order_items_discount_non_negative"),
        CheckConstraint("tax_minor >= 0", name="order_items_tax_non_negative"),
        CheckConstraint("line_total_minor >= 0", name="order_items_line_total_non_negative"),
        Index("ix_order_items_order_id", "order_id"),
        Index("ix_order_items_variant_id", "variant_id"),
    )

    order_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
    )
    variant_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("product_variants.id", ondelete="SET NULL"),
        nullable=True,
    )
    sku_snapshot: Mapped[str] = mapped_column(String(80), nullable=False)
    product_name_snapshot: Mapped[str] = mapped_column(String(180), nullable=False)
    color_snapshot: Mapped[str | None] = mapped_column(String(60), nullable=True)
    size_snapshot: Mapped[str | None] = mapped_column(String(20), nullable=True)
    image_url_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    discount_minor: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    tax_minor: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    line_total_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")


class OrderStatusHistory(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "order_status_history"
    __table_args__ = (Index("ix_order_status_history_order_created", "order_id", "created_at"),)

    order_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
    )
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    order: Mapped["Order"] = relationship(back_populates="status_history")


class Payment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(
            "provider IN ('stripe', 'cod', 'manual')",
            name="payments_provider_valid",
        ),
        CheckConstraint("amount_minor >= 0", name="payments_amount_non_negative"),
        CheckConstraint(
            "status IN ('pending', 'requires_action', 'succeeded', 'failed', "
            "'cancelled', 'refunded', 'partially_refunded')",
            name="payments_status_valid",
        ),
        Index("ix_payments_order_id", "order_id"),
        Index("ix_payments_status", "status"),
    )

    order_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    provider_payment_intent_id: Mapped[str | None] = mapped_column(
        String(120), nullable=True, unique=True
    )
    provider_charge_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="INR", server_default="INR"
    )
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending", server_default="pending"
    )
    payment_method_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    failure_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    failure_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    order: Mapped["Order"] = relationship(back_populates="payments")
    events: Mapped[list["PaymentEvent"]] = relationship(back_populates="payment")


class PaymentEvent(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "payment_events"
    __table_args__ = (
        UniqueConstraint("provider", "external_event_id", name="payment_events_provider_event"),
        CheckConstraint(
            "processing_status IN ('received', 'processed', 'ignored', 'failed')",
            name="payment_events_status_valid",
        ),
        Index("ix_payment_events_payment_id", "payment_id"),
        Index("ix_payment_events_type", "event_type"),
    )

    payment_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("payments.id", ondelete="SET NULL"),
        nullable=True,
    )
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    external_event_id: Mapped[str] = mapped_column(String(150), nullable=False)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False)
    signature_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    processing_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="received", server_default="received"
    )
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    payment: Mapped["Payment | None"] = relationship(back_populates="events")


class Shipment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "shipments"
    __table_args__ = (
        CheckConstraint("provider IN ('shiprocket', 'manual')", name="shipments_provider_valid"),
        CheckConstraint("shipping_cost_minor >= 0", name="shipments_cost_non_negative"),
        CheckConstraint(
            "weight_grams IS NULL OR weight_grams >= 0",
            name="shipments_weight_non_negative",
        ),
        CheckConstraint(
            "status IN ('pending', 'label_generated', 'ready_to_ship', 'picked_up', "
            "'in_transit', 'out_for_delivery', 'delivered', 'rto', 'cancelled')",
            name="shipments_status_valid",
        ),
        Index("ix_shipments_order_id", "order_id"),
        Index("ix_shipments_status", "status"),
    )

    order_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(
        String(30), nullable=False, default="shiprocket", server_default="shiprocket"
    )
    shiprocket_order_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    shiprocket_shipment_id: Mapped[str | None] = mapped_column(
        String(80), nullable=True, index=True
    )
    awb_code: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=True)
    courier_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    courier_company_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    tracking_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    label_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    manifest_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    shipping_cost_minor: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    weight_grams: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="pending", server_default="pending"
    )
    estimated_delivery_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )

    order: Mapped["Order"] = relationship(back_populates="shipments")
    items: Mapped[list["ShipmentItem"]] = relationship(
        back_populates="shipment", cascade="all, delete-orphan"
    )
    tracking_events: Mapped[list["ShipmentTrackingEvent"]] = relationship(
        back_populates="shipment", cascade="all, delete-orphan"
    )


class ShipmentItem(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "shipment_items"
    __table_args__ = (
        UniqueConstraint("shipment_id", "order_item_id", name="shipment_items_unique"),
        CheckConstraint("quantity > 0", name="shipment_items_quantity_positive"),
        Index("ix_shipment_items_order_item_id", "order_item_id"),
    )

    shipment_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="CASCADE"),
        nullable=False,
    )
    order_item_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("order_items.id", ondelete="CASCADE"),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    shipment: Mapped["Shipment"] = relationship(back_populates="items")


class ShipmentTrackingEvent(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "shipment_tracking_events"
    __table_args__ = (
        UniqueConstraint(
            "shipment_id", "external_event_id", name="shipment_tracking_events_unique"
        ),
        Index("ix_shipment_tracking_shipment_time", "shipment_id", "event_timestamp"),
    )

    shipment_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="CASCADE"),
        nullable=False,
    )
    external_event_id: Mapped[str | None] = mapped_column(String(150), nullable=True)
    status_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status_label: Mapped[str] = mapped_column(String(120), nullable=False)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    raw_payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )

    shipment: Mapped["Shipment"] = relationship(back_populates="tracking_events")


class ShipmentWebhookEvent(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "shipment_webhook_events"
    __table_args__ = (
        UniqueConstraint(
            "provider",
            "external_event_id",
            name="shipment_webhook_events_provider_event",
        ),
        CheckConstraint(
            "processing_status IN ('received', 'processed', 'ignored', 'failed')",
            name="shipment_webhook_events_status_valid",
        ),
        Index("ix_shipment_webhook_events_shipment_id", "shipment_id"),
        Index("ix_shipment_webhook_events_awb", "awb_code"),
        Index("ix_shipment_webhook_events_type", "event_type"),
    )

    shipment_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="SET NULL"),
        nullable=True,
    )
    provider: Mapped[str] = mapped_column(
        String(30), nullable=False, default="shiprocket", server_default="shiprocket"
    )
    external_event_id: Mapped[str] = mapped_column(String(150), nullable=False)
    awb_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False)
    signature_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    processing_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="received", server_default="received"
    )
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ReturnRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "returns"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested', 'approved', 'rejected', 'pickup_scheduled', "
            "'received', 'refunded', 'closed')",
            name="returns_status_valid",
        ),
        CheckConstraint(
            "request_type IN ('return', 'exchange')",
            name="returns_request_type_valid",
        ),
        CheckConstraint(
            "inspection_status IN ('pending', 'passed', 'failed', 'partial')",
            name="returns_inspection_status_valid",
        ),
        Index("ix_returns_order_id", "order_id"),
        Index("ix_returns_user_id", "user_id"),
        Index("ix_returns_status", "status"),
    )

    return_number: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    order_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    request_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="return", server_default="return"
    )
    exchange_variant_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("product_variants.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="requested", server_default="requested"
    )
    inspection_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", server_default="pending"
    )
    reason: Mapped[str] = mapped_column(String(180), nullable=False)
    customer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    admin_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    supporting_image_urls: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
