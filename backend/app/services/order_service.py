"""Transactional checkout, stock reservation, serviceability, and order state management."""

import hashlib
import hmac
import re
import secrets
import string
from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.security import resolve_jwt_secret
from app.models.auth import Address, User
from app.models.catalog import Color, Inventory, Product, ProductImage, ProductVariant, Size
from app.models.content_ops import AdminActivityLog, SiteSetting
from app.models.coupons import Coupon, CouponUsage
from app.models.inventory import InventoryMovement
from app.models.media import MediaAsset
from app.models.orders import Order, OrderItem, OrderStatusHistory, Payment
from app.models.shopping import Cart, CartItem
from app.repositories.address_repository import AddressRepository
from app.repositories.cart_repository import CartRepository, evaluate_coupon, get_shipping_config
from app.repositories.order_repository import CANCELLABLE_STATUSES, OrderRepository
from app.schemas.order import (
    AdminOrderStatusUpdateRequest,
    CancelOrderRequest,
    CheckoutAddressInput,
    CheckoutConfigResponse,
    OrderDetailResponse,
    OrderListResponse,
    PaymentFailureRequest,
    PlaceOrderRequest,
    ServiceabilityResponse,
)

PINCODE_REGEX = re.compile(r"^\d{6}$")

# Strict finite-state transition matrix for orders
ALLOWED_ORDER_TRANSITIONS: dict[str, set[str]] = {
    "pending_payment": {"confirmed", "cancelled"},
    "confirmed": {"processing", "cancelled"},
    "processing": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": {"refunded", "partially_refunded"},
    "cancelled": set(),
    "refunded": set(),
    "partially_refunded": {"refunded"},
}

ORDER_TO_FULFILLMENT = {
    "pending_payment": "unfulfilled",
    "confirmed": "unfulfilled",
    "processing": "processing",
    "shipped": "shipped",
    "delivered": "delivered",
    "cancelled": "cancelled",
    "refunded": "returned",
    "partially_refunded": "delivered",
}


def generate_guest_order_token(order_number: str, guest_email: str, settings: Settings) -> str:
    secret = resolve_jwt_secret(settings).encode()
    msg = f"{order_number.upper()}:{guest_email.strip().lower()}".encode()
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def verify_guest_order_token(order: Order, provided_token: str | None, settings: Settings) -> bool:
    if not provided_token or not order.guest_email:
        return False
    expected = generate_guest_order_token(order.order_number, order.guest_email, settings)
    return hmac.compare_digest(expected, provided_token.strip())


def _generate_order_number(db: Session) -> str:
    alphabet = string.ascii_uppercase + string.digits
    date_part = datetime.now(UTC).strftime("%Y%m%d")
    for _ in range(10):
        suffix = "".join(secrets.choice(alphabet) for _ in range(6))
        candidate = f"MC-{date_part}-{suffix}"
        if db.scalar(select(Order.id).where(Order.order_number == candidate)) is None:
            return candidate
    raise AppError(
        code="order_number_collision",
        message="Could not allocate a unique order number. Please retry.",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


def _address_model_to_snapshot(addr: Address) -> dict[str, str | None]:
    return {
        "label": addr.label,
        "recipient_name": addr.recipient_name,
        "phone": addr.phone,
        "line1": addr.line1,
        "line2": addr.line2,
        "landmark": addr.landmark,
        "city": addr.city,
        "state": addr.state,
        "postal_code": addr.postal_code,
        "country_code": addr.country_code,
    }


def _address_input_to_snapshot(addr: CheckoutAddressInput) -> dict[str, str | None]:
    return {
        "label": None,
        "recipient_name": addr.recipient_name.strip(),
        "phone": addr.phone.strip(),
        "line1": addr.line1.strip(),
        "line2": addr.line2.strip() if addr.line2 else None,
        "landmark": addr.landmark.strip() if addr.landmark else None,
        "city": addr.city.strip(),
        "state": addr.state.strip(),
        "postal_code": addr.postal_code.strip(),
        "country_code": addr.country_code.upper(),
    }


def _get_checkout_settings_dict(db: Session) -> dict:
    setting = db.scalar(select(SiteSetting).where(SiteSetting.setting_key == "checkout.settings"))
    if setting and isinstance(setting.value_json, dict):
        return setting.value_json
    return {
        "guest_checkout_enabled": True,
        "cod_enabled": True,
        "stripe_enabled": True,
        "cod_max_amount_minor": 2000000,
    }


class OrderService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def get_checkout_config(self, db: Session) -> CheckoutConfigResponse:
        cfg = _get_checkout_settings_dict(db)
        threshold, standard = get_shipping_config(db)
        return CheckoutConfigResponse(
            guest_checkout_enabled=bool(cfg.get("guest_checkout_enabled", True)),
            cod_enabled=bool(cfg.get("cod_enabled", True)),
            stripe_enabled=bool(cfg.get("stripe_enabled", True)),
            cod_max_amount_minor=int(cfg.get("cod_max_amount_minor", 2000000)),
            free_shipping_threshold_minor=threshold,
            standard_shipping_minor=standard,
            currency=self._settings.default_currency,
        )

    def check_serviceability(
        self,
        db: Session,
        *,
        postal_code: str,
        user_id: UUID | None,
        guest_token: str | None,
    ) -> ServiceabilityResponse:
        pin = postal_code.strip()
        if not PINCODE_REGEX.match(pin) or pin.startswith("0"):
            return ServiceabilityResponse(
                postal_code=pin,
                serviceable=False,
                cod_available=False,
                message="Please enter a valid 6-digit Indian pincode.",
            )

        # Deterministic metro/tier delivery window (Shiprocket replaces this when keys are set)
        metro_prefixes = {"11", "40", "56", "60", "50", "70", "41", "38", "30"}
        is_metro = pin[:2] in metro_prefixes
        eta_min, eta_max = (2, 4) if is_metro else (4, 7)

        cart = CartRepository.get_active_cart(db, user_id=user_id, guest_token=guest_token)
        cart_resp = CartRepository.build_cart_response(
            db, cart, default_currency=self._settings.default_currency
        )
        cfg = self.get_checkout_config(db)
        cod_ok = cfg.cod_enabled and cart_resp.total_minor <= cfg.cod_max_amount_minor

        return ServiceabilityResponse(
            postal_code=pin,
            serviceable=True,
            cod_available=cod_ok,
            estimated_days_min=eta_min,
            estimated_days_max=eta_max,
            shipping_minor=cart_resp.shipping_minor,
            free_shipping_applied=(cart_resp.shipping_minor == 0),
            message=(
                f"Deliverable to {pin} in {eta_min}–{eta_max} business days."
                if cod_ok
                else (
                    f"Deliverable to {pin} in {eta_min}–{eta_max} business days "
                    "(online payment only)."
                )
            ),
            source="standard_rules",
        )

    def place_order(
        self,
        db: Session,
        *,
        payload: PlaceOrderRequest,
        user: User | None,
        guest_token: str | None,
        header_idempotency_key: str | None = None,
    ) -> OrderDetailResponse:
        checkout_cfg = self.get_checkout_config(db)
        if user is None and not checkout_cfg.guest_checkout_enabled:
            raise AppError(
                code="guest_checkout_disabled",
                message="Please sign in or create an account to complete checkout.",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        if payload.payment_method == "cod" and not checkout_cfg.cod_enabled:
            raise AppError(
                code="cod_disabled",
                message="Cash on Delivery is currently unavailable.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if payload.payment_method == "stripe" and not checkout_cfg.stripe_enabled:
            raise AppError(
                code="stripe_disabled",
                message="Online card payment is currently unavailable.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        idem_key = (header_idempotency_key or payload.idempotency_key or "").strip() or None
        if idem_key:
            existing_order = OrderRepository.get_by_idempotency_key(db, idem_key)
            if existing_order is not None:
                # Verify ownership before returning idempotent replay
                owns = (user is not None and existing_order.user_id == user.id) or (
                    user is None and existing_order.guest_email == payload.contact_email.lower()
                )
                if not owns:
                    raise AppError(
                        code="idempotency_conflict",
                        message="Idempotency key already used by another order.",
                        status_code=status.HTTP_409_CONFLICT,
                    )
                gtok = (
                    generate_guest_order_token(
                        existing_order.order_number,
                        existing_order.guest_email,
                        self._settings,
                    )
                    if user is None and existing_order.guest_email
                    else None
                )
                return OrderRepository.build_order_detail(
                    db, existing_order, guest_access_token=gtok
                )

        # Resolve shipping address snapshot
        shipping_snapshot: dict[str, str | None]
        if payload.shipping_address_id is not None:
            if user is None:
                raise AppError(
                    code="unauthorized",
                    message="Sign in to use a saved address.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )
            saved_ship = AddressRepository.get_for_user(db, user.id, payload.shipping_address_id)
            if saved_ship is None:
                raise AppError(
                    code="address_not_found",
                    message="Selected shipping address was not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            shipping_snapshot = _address_model_to_snapshot(saved_ship)
        elif payload.shipping_address is not None:
            shipping_snapshot = _address_input_to_snapshot(payload.shipping_address)
        else:
            raise AppError(
                code="shipping_address_required",
                message="Please provide a shipping address.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Check pincode serviceability
        pin = str(shipping_snapshot.get("postal_code") or "").strip()
        if not PINCODE_REGEX.match(pin) or pin.startswith("0"):
            raise AppError(
                code="pincode_not_serviceable",
                message=(
                    f"Pincode '{pin}' is not currently serviceable. "
                    "Enter a valid 6-digit Indian pincode."
                ),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Resolve billing address snapshot
        if payload.use_shipping_as_billing:
            billing_snapshot = dict(shipping_snapshot)
        elif payload.billing_address_id is not None:
            if user is None:
                raise AppError(
                    code="unauthorized",
                    message="Sign in to use a saved billing address.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )
            saved_bill = AddressRepository.get_for_user(db, user.id, payload.billing_address_id)
            if saved_bill is None:
                raise AppError(
                    code="address_not_found",
                    message="Selected billing address was not found.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            billing_snapshot = _address_model_to_snapshot(saved_bill)
        elif payload.billing_address is not None:
            billing_snapshot = _address_input_to_snapshot(payload.billing_address)
        else:
            raise AppError(
                code="billing_address_required",
                message="Please provide a billing address or select same as shipping.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Lock active cart row
        if user is not None:
            cart = db.scalar(
                select(Cart)
                .where(Cart.user_id == user.id, Cart.status == "active")
                .with_for_update()
            )
        elif guest_token:
            cart = db.scalar(
                select(Cart)
                .where(Cart.guest_token == guest_token, Cart.status == "active")
                .with_for_update()
            )
        else:
            cart = None

        if cart is None:
            raise AppError(
                code="cart_empty",
                message="Your shopping bag is empty.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        cart_items = list(
            db.scalars(
                select(CartItem)
                .where(CartItem.cart_id == cart.id)
                .order_by(CartItem.variant_id.asc())
            ).all()
        )
        if not cart_items:
            raise AppError(
                code="cart_empty",
                message="Your shopping bag is empty.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Lock inventory rows in deterministic variant_id order to prevent deadlocks
        variant_ids = sorted({ci.variant_id for ci in cart_items})
        inv_rows = {
            inv.variant_id: inv
            for inv in db.scalars(
                select(Inventory)
                .where(Inventory.variant_id.in_(variant_ids))
                .order_by(Inventory.variant_id.asc())
                .with_for_update()
            ).all()
        }

        meta_rows = db.execute(
            select(ProductVariant, Product, Size, Color)
            .join(Product, Product.id == ProductVariant.product_id)
            .join(Size, Size.id == ProductVariant.size_id)
            .join(Color, Color.id == ProductVariant.color_id)
            .where(ProductVariant.id.in_(variant_ids))
        ).all()
        meta_map = {v.id: (v, p, s, c) for v, p, s, c in meta_rows}

        product_ids = list({p.id for _, p, _, _ in meta_rows})
        img_rows = db.execute(
            select(ProductImage.product_id, MediaAsset.secure_url)
            .join(MediaAsset, MediaAsset.id == ProductImage.media_asset_id)
            .where(ProductImage.product_id.in_(product_ids))
            .order_by(
                ProductImage.product_id,
                ProductImage.is_primary.desc(),
                ProductImage.sort_order.asc(),
            )
        ).all()
        img_map: dict[UUID, str] = {}
        for pid, url in img_rows:
            img_map.setdefault(pid, url)

        # Validate every line item against live DB state and compute authoritative subtotal
        subtotal_minor = 0
        line_calcs: list[tuple[CartItem, ProductVariant, Product, Size, Color, Inventory, int]] = []
        for ci in cart_items:
            meta = meta_map.get(ci.variant_id)
            if meta is None:
                raise AppError(
                    code="variant_not_found",
                    message="One of the items in your bag is no longer available.",
                    status_code=status.HTTP_409_CONFLICT,
                )
            variant, product, size, color = meta
            if (
                product.status != "active"
                or product.deleted_at is not None
                or not variant.is_active
            ):
                raise AppError(
                    code="product_unavailable",
                    message=f"{product.name} ({color.name} / {size.code}) is no longer available.",
                    status_code=status.HTTP_409_CONFLICT,
                )
            inv = inv_rows.get(ci.variant_id)
            if inv is None:
                raise AppError(
                    code="out_of_stock",
                    message=f"{product.name} ({size.code}) is currently out of stock.",
                    status_code=status.HTTP_409_CONFLICT,
                )
            avail = max(0, inv.quantity_on_hand - inv.quantity_reserved)
            if not inv.allow_backorder and ci.quantity > avail:
                raise AppError(
                    code="insufficient_stock",
                    message=(
                        f"Only {avail} unit(s) of {product.name} ({color.name} / {size.code}) "
                        "remaining in stock."
                    ),
                    status_code=status.HTTP_409_CONFLICT,
                )
            unit_price = (
                variant.price_override_minor
                if variant.price_override_minor is not None
                else product.base_price_minor
            )
            subtotal_minor += unit_price * ci.quantity
            line_calcs.append((ci, variant, product, size, color, inv, unit_price))

        # Revalidate coupon strictly inside transaction with row lock
        applied_coupon: Coupon | None = None
        discount_minor = 0
        coupon_free_ship = False
        if cart.applied_coupon_id is not None:
            coupon = db.scalar(
                select(Coupon).where(Coupon.id == cart.applied_coupon_id).with_for_update()
            )
            valid, err_msg, calc_discount, grants_free_ship = evaluate_coupon(
                db,
                coupon=coupon,
                subtotal_minor=subtotal_minor,
                user_id=user.id if user else None,
            )
            if not valid or coupon is None:
                raise AppError(
                    code="invalid_coupon",
                    message=err_msg or "Your applied coupon is no longer valid.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            applied_coupon = coupon
            discount_minor = calc_discount
            coupon_free_ship = grants_free_ship

        threshold_minor, standard_shipping_minor = get_shipping_config(db)
        taxable_subtotal = max(0, subtotal_minor - discount_minor)
        shipping_minor = (
            0
            if (coupon_free_ship or taxable_subtotal >= threshold_minor)
            else standard_shipping_minor
        )
        total_minor = taxable_subtotal + shipping_minor

        if payload.payment_method == "cod" and total_minor > checkout_cfg.cod_max_amount_minor:
            raise AppError(
                code="cod_limit_exceeded",
                message=(
                    f"Cash on Delivery is available up to "
                    f"₹{checkout_cfg.cod_max_amount_minor // 100:,}. Choose online payment."
                ),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        # Compute inclusive GST portion (tax_minor is informational; prices are tax-inclusive)
        total_tax_minor = 0
        order_number = _generate_order_number(db)
        now = datetime.now(UTC)

        # Honest payment status: NEVER mark an order paid at creation!
        initial_order_status = (
            "pending_payment" if payload.payment_method == "stripe" else "confirmed"
        )
        order = Order(
            order_number=order_number,
            user_id=user.id if user else None,
            guest_email=payload.contact_email.lower() if user is None else None,
            currency=cart.currency or self._settings.default_currency,
            status=initial_order_status,
            payment_status="pending",
            fulfillment_status="unfulfilled",
            subtotal_minor=subtotal_minor,
            discount_minor=discount_minor,
            shipping_minor=shipping_minor,
            tax_minor=0,
            total_minor=total_minor,
            coupon_id=applied_coupon.id if applied_coupon else None,
            coupon_code_snapshot=applied_coupon.code if applied_coupon else None,
            shipping_address_snapshot=shipping_snapshot,
            billing_address_snapshot=billing_snapshot,
            customer_notes=payload.customer_notes,
            placed_at=now,
            paid_at=None,
            idempotency_key=idem_key,
        )
        db.add(order)
        db.flush()

        # Reserve stock atomically & insert immutable order item snapshots
        remaining_discount = discount_minor
        for idx, (ci, variant, product, size, color, inv, unit_price) in enumerate(line_calcs):
            line_sub = unit_price * ci.quantity
            if subtotal_minor > 0 and discount_minor > 0:
                if idx == len(line_calcs) - 1:
                    line_disc = min(remaining_discount, line_sub)
                else:
                    line_disc = min(
                        remaining_discount,
                        (discount_minor * line_sub) // subtotal_minor,
                    )
                remaining_discount -= line_disc
            else:
                line_disc = 0

            line_net = max(0, line_sub - line_disc)
            rate_bps = product.tax_rate_bps or 0
            # Extract included GST portion: net * rate / (10000 + rate)
            line_tax = (line_net * rate_bps) // (10000 + rate_bps) if rate_bps > 0 else 0
            total_tax_minor += line_tax

            db.add(
                OrderItem(
                    order_id=order.id,
                    product_id=product.id,
                    variant_id=variant.id,
                    sku_snapshot=variant.sku,
                    product_name_snapshot=product.name,
                    color_snapshot=color.name,
                    size_snapshot=size.code,
                    image_url_snapshot=img_map.get(product.id),
                    quantity=ci.quantity,
                    unit_price_minor=unit_price,
                    discount_minor=line_disc,
                    tax_minor=line_tax,
                    line_total_minor=line_net,
                )
            )

            reserved_before = inv.quantity_reserved
            inv.quantity_reserved += ci.quantity
            inv.version += 1
            db.add(
                InventoryMovement(
                    variant_id=variant.id,
                    movement_type="reservation",
                    quantity_delta=ci.quantity,
                    quantity_before=inv.quantity_on_hand - reserved_before,
                    quantity_after=max(0, inv.quantity_on_hand - inv.quantity_reserved),
                    reference_type="order",
                    reference_id=order.id,
                    reason=f"Reserved for order {order_number}",
                    performed_by=user.id if user else None,
                )
            )

        order.tax_minor = total_tax_minor

        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=None,
                to_status=initial_order_status,
                note=(
                    "Order placed — awaiting Stripe payment confirmation."
                    if payload.payment_method == "stripe"
                    else "Order confirmed — Cash on Delivery (payment pending delivery)."
                ),
                changed_by=user.id if user else None,
            )
        )

        db.add(
            Payment(
                order_id=order.id,
                provider=payload.payment_method,
                currency=order.currency,
                amount_minor=order.total_minor,
                status="pending",
                payment_method_type=payload.payment_method,
                idempotency_key=f"pay:{idem_key}" if idem_key else None,
            )
        )

        if applied_coupon is not None:
            applied_coupon.used_count += 1
            db.add(
                CouponUsage(
                    coupon_id=applied_coupon.id,
                    user_id=user.id if user else None,
                    order_id=order.id,
                    discount_applied_minor=discount_minor,
                )
            )

        cart.status = "converted"
        db.commit()
        db.refresh(order)

        guest_access = (
            generate_guest_order_token(order.order_number, order.guest_email, self._settings)
            if user is None and order.guest_email
            else None
        )
        return OrderRepository.build_order_detail(db, order, guest_access_token=guest_access)

    def _authorize_order_access(
        self,
        order: Order,
        *,
        user: User | None,
        guest_token: str | None,
        is_admin: bool = False,
    ) -> None:
        if is_admin:
            return
        if user is not None and order.user_id == user.id:
            return
        if verify_guest_order_token(order, guest_token, self._settings):
            return
        raise AppError(
            code="forbidden",
            message="You do not have permission to view this order.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    def get_order_detail(
        self,
        db: Session,
        order_number: str,
        *,
        user: User | None,
        guest_token: str | None,
        is_admin: bool = False,
    ) -> OrderDetailResponse:
        order = OrderRepository.get_by_number(db, order_number)
        if order is None:
            raise AppError(
                code="order_not_found",
                message="Order not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        self._authorize_order_access(order, user=user, guest_token=guest_token, is_admin=is_admin)
        return OrderRepository.build_order_detail(db, order)

    def list_my_orders(
        self, db: Session, user_id: UUID, *, page: int = 1, page_size: int = 10
    ) -> OrderListResponse:
        return OrderRepository.list_orders_for_user(db, user_id, page=page, page_size=page_size)

    def _release_order_stock(
        self, db: Session, order: Order, *, actor_id: UUID | None, reason: str
    ) -> None:
        items = list(db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all())
        var_ids = sorted({i.variant_id for i in items if i.variant_id is not None})
        if not var_ids:
            return
        invs = {
            inv.variant_id: inv
            for inv in db.scalars(
                select(Inventory)
                .where(Inventory.variant_id.in_(var_ids))
                .order_by(Inventory.variant_id.asc())
                .with_for_update()
            ).all()
        }
        for oi in items:
            if oi.variant_id is None:
                continue
            inv = invs.get(oi.variant_id)
            if inv is None:
                continue
            before_avail = max(0, inv.quantity_on_hand - inv.quantity_reserved)
            release_qty = min(inv.quantity_reserved, oi.quantity)
            inv.quantity_reserved -= release_qty
            inv.version += 1
            after_avail = max(0, inv.quantity_on_hand - inv.quantity_reserved)
            if release_qty > 0:
                db.add(
                    InventoryMovement(
                        variant_id=oi.variant_id,
                        movement_type="release",
                        quantity_delta=-release_qty,
                        quantity_before=before_avail,
                        quantity_after=after_avail,
                        reference_type="order_cancel",
                        reference_id=order.id,
                        reason=reason,
                        performed_by=actor_id,
                    )
                )

    def cancel_order(
        self,
        db: Session,
        order_number: str,
        payload: CancelOrderRequest,
        *,
        user: User | None,
        guest_token: str | None,
        is_admin: bool = False,
    ) -> OrderDetailResponse:
        order = db.scalar(
            select(Order)
            .where(Order.order_number == order_number.strip().upper())
            .with_for_update()
        )
        if order is None:
            raise AppError(
                code="order_not_found",
                message="Order not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        self._authorize_order_access(order, user=user, guest_token=guest_token, is_admin=is_admin)

        if order.status not in CANCELLABLE_STATUSES:
            raise AppError(
                code="order_not_cancellable",
                message=f"Order cannot be cancelled while in '{order.status}' status.",
                status_code=status.HTTP_409_CONFLICT,
            )

        prev_status = order.status
        order.status = "cancelled"
        order.fulfillment_status = "cancelled"
        order.cancelled_at = datetime.now(UTC)

        # Cancel pending payment rows
        for pay in db.scalars(
            select(Payment).where(Payment.order_id == order.id, Payment.status == "pending")
        ).all():
            pay.status = "cancelled"

        # Release reserved stock atomically
        self._release_order_stock(
            db,
            order,
            actor_id=user.id if user else None,
            reason=payload.reason or f"Order {order.order_number} cancelled",
        )

        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=prev_status,
                to_status="cancelled",
                note=payload.reason or "Cancelled by customer.",
                changed_by=user.id if user else None,
            )
        )
        db.commit()
        db.refresh(order)
        return OrderRepository.build_order_detail(db, order)

    def mark_payment_failed(
        self,
        db: Session,
        order_number: str,
        payload: PaymentFailureRequest,
        *,
        user: User | None,
        guest_token: str | None,
    ) -> OrderDetailResponse:
        order = db.scalar(
            select(Order)
            .where(Order.order_number == order_number.strip().upper())
            .with_for_update()
        )
        if order is None:
            raise AppError(
                code="order_not_found",
                message="Order not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        self._authorize_order_access(order, user=user, guest_token=guest_token)
        if order.status != "pending_payment":
            raise AppError(
                code="invalid_state",
                message="Payment failure can only be recorded for orders awaiting payment.",
                status_code=status.HTTP_409_CONFLICT,
            )

        order.payment_status = "failed"
        pay = db.scalar(
            select(Payment)
            .where(Payment.order_id == order.id)
            .order_by(Payment.created_at.desc())
            .limit(1)
        )
        if pay is not None and pay.status in {"pending", "requires_action"}:
            pay.status = "failed"
            pay.failure_code = payload.failure_code or "payment_failed"
            pay.failure_message = payload.failure_message or "Payment attempt did not complete."

        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=order.status,
                to_status=order.status,
                note=payload.failure_message or "Payment failed — order remains awaiting payment.",
                changed_by=user.id if user else None,
            )
        )
        db.commit()
        db.refresh(order)
        return OrderRepository.build_order_detail(db, order)

    def admin_transition_status(
        self,
        db: Session,
        order_id: UUID,
        payload: AdminOrderStatusUpdateRequest,
        *,
        actor_id: UUID,
    ) -> OrderDetailResponse:
        order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
        if order is None:
            raise AppError(
                code="order_not_found",
                message="Order not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        allowed = ALLOWED_ORDER_TRANSITIONS.get(order.status, set())
        if payload.to_status not in allowed:
            raise AppError(
                code="invalid_order_transition",
                message=f"Cannot transition order from '{order.status}' to '{payload.to_status}'.",
                status_code=status.HTTP_409_CONFLICT,
            )
        prev = order.status
        order.status = payload.to_status
        order.fulfillment_status = ORDER_TO_FULFILLMENT.get(
            payload.to_status, order.fulfillment_status
        )
        if payload.to_status == "cancelled":
            order.cancelled_at = datetime.now(UTC)
            self._release_order_stock(
                db,
                order,
                actor_id=actor_id,
                reason=payload.note or f"Cancelled by admin from {prev}",
            )

        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=prev,
                to_status=payload.to_status,
                note=payload.note or f"Status updated to {payload.to_status}.",
                changed_by=actor_id,
            )
        )
        db.add(
            AdminActivityLog(
                actor_user_id=actor_id,
                action="order.status_updated",
                entity_type="order",
                entity_id=order.id,
                changes_json={"from": prev, "to": payload.to_status},
            )
        )
        db.commit()
        db.refresh(order)
        return OrderRepository.build_order_detail(db, order)
