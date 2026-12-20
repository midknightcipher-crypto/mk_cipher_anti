"""Data access layer for persistent guest/authenticated carts with server-verified pricing."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.catalog import Color, Inventory, Product, ProductImage, ProductVariant, Size
from app.models.content_ops import SiteSetting
from app.models.coupons import Coupon, CouponUsage
from app.models.media import MediaAsset
from app.models.shopping import Cart, CartItem
from app.schemas.cart import AppliedCouponSummary, CartItemResponse, CartResponse

DEFAULT_FREE_SHIPPING_THRESHOLD_MINOR = 299900
DEFAULT_STANDARD_SHIPPING_MINOR = 14900


def get_shipping_config(db: Session) -> tuple[int, int]:
    """Return (free_shipping_threshold_minor, standard_fee_minor) from site_settings."""
    setting = db.scalar(select(SiteSetting).where(SiteSetting.setting_key == "shipping.defaults"))
    val = setting.value_json if setting and isinstance(setting.value_json, dict) else {}
    threshold = int(val.get("free_shipping_threshold_minor", DEFAULT_FREE_SHIPPING_THRESHOLD_MINOR))
    standard = int(val.get("standard_fee_minor", DEFAULT_STANDARD_SHIPPING_MINOR))
    return max(0, threshold), max(0, standard)


def evaluate_coupon(
    db: Session,
    *,
    coupon: Coupon | None,
    subtotal_minor: int,
    user_id: UUID | None,
) -> tuple[bool, str | None, int, bool]:
    """Evaluate a coupon strictly against backend DB rules.

    Returns (is_valid, error_message, discount_minor, grants_free_shipping).
    """
    if coupon is None:
        return False, "Coupon code not found.", 0, False
    if not coupon.is_active:
        return False, f"Coupon '{coupon.code}' is no longer active.", 0, False

    now = datetime.now(UTC)
    if coupon.starts_at is not None and coupon.starts_at > now:
        return False, f"Coupon '{coupon.code}' is not yet active.", 0, False
    if coupon.ends_at is not None and coupon.ends_at < now:
        return False, f"Coupon '{coupon.code}' has expired.", 0, False

    if coupon.usage_limit_total is not None and coupon.used_count >= coupon.usage_limit_total:
        return False, f"Coupon '{coupon.code}' has reached its maximum usage limit.", 0, False

    if coupon.usage_limit_per_user is not None and user_id is not None:
        used_by_user = int(
            db.scalar(
                select(func.count(CouponUsage.id)).where(
                    CouponUsage.coupon_id == coupon.id,
                    CouponUsage.user_id == user_id,
                )
            )
            or 0
        )
        if used_by_user >= coupon.usage_limit_per_user:
            return (
                False,
                f"You have already used coupon '{coupon.code}' the maximum number of times.",
                0,
                False,
            )

    if subtotal_minor < coupon.min_order_amount_minor:
        needed = (coupon.min_order_amount_minor - subtotal_minor) / 100
        min_amt = coupon.min_order_amount_minor / 100
        return (
            False,
            (f"Add ₹{needed:,.0f} more to use '{coupon.code}' (minimum order ₹{min_amt:,.0f})."),
            0,
            False,
        )

    if coupon.discount_type == "free_shipping":
        return True, None, 0, True

    if coupon.discount_type == "percentage":
        raw_discount = (subtotal_minor * coupon.discount_value) // 10000
        if coupon.max_discount_amount_minor is not None:
            raw_discount = min(raw_discount, coupon.max_discount_amount_minor)
        return True, None, min(raw_discount, subtotal_minor), False

    # fixed_amount
    return True, None, min(coupon.discount_value, subtotal_minor), False


class CartRepository:
    @staticmethod
    def get_active_cart(
        db: Session, *, user_id: UUID | None, guest_token: str | None
    ) -> Cart | None:
        if user_id is not None:
            return db.scalar(select(Cart).where(Cart.user_id == user_id, Cart.status == "active"))
        if guest_token:
            return db.scalar(
                select(Cart).where(Cart.guest_token == guest_token, Cart.status == "active")
            )
        return None

    @staticmethod
    def get_or_create_active_cart(
        db: Session,
        *,
        user_id: UUID | None,
        guest_token: str | None,
        currency: str = "INR",
    ) -> Cart:
        cart = CartRepository.get_active_cart(db, user_id=user_id, guest_token=guest_token)
        if cart is not None:
            return cart
        cart = Cart(
            user_id=user_id,
            guest_token=None if user_id is not None else guest_token,
            currency=currency,
            status="active",
            expires_at=datetime.now(UTC) + timedelta(days=30),
        )
        db.add(cart)
        db.flush()
        return cart

    @staticmethod
    def get_cart_item(db: Session, cart_id: UUID, item_id: UUID) -> CartItem | None:
        return db.scalar(
            select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart_id)
        )

    @staticmethod
    def get_cart_item_by_variant(db: Session, cart_id: UUID, variant_id: UUID) -> CartItem | None:
        return db.scalar(
            select(CartItem).where(CartItem.cart_id == cart_id, CartItem.variant_id == variant_id)
        )

    @staticmethod
    def get_coupon_by_code(db: Session, code: str) -> Coupon | None:
        return db.scalar(select(Coupon).where(Coupon.code == code.strip().upper()))

    @staticmethod
    def build_cart_response(
        db: Session,
        cart: Cart | None,
        default_currency: str = "INR",
        sync_price_snapshots: bool = False,
    ) -> CartResponse:
        threshold_minor, standard_shipping_minor = get_shipping_config(db)
        if cart is None:
            return CartResponse(
                currency=default_currency,
                free_shipping_threshold_minor=threshold_minor,
                free_shipping_remaining_minor=threshold_minor,
            )

        rows = db.execute(
            select(CartItem, ProductVariant, Product, Size, Color, Inventory)
            .join(ProductVariant, ProductVariant.id == CartItem.variant_id)
            .join(Product, Product.id == ProductVariant.product_id)
            .join(Size, Size.id == ProductVariant.size_id)
            .join(Color, Color.id == ProductVariant.color_id)
            .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
            .where(CartItem.cart_id == cart.id)
            .order_by(CartItem.created_at.asc())
        ).all()

        if not rows:
            return CartResponse(
                id=cart.id,
                currency=cart.currency,
                free_shipping_threshold_minor=threshold_minor,
                free_shipping_remaining_minor=threshold_minor,
            )

        product_ids = list({p.id for _, _, p, _, _, _ in rows})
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

        items: list[CartItemResponse] = []
        warnings: list[str] = []
        item_count = 0
        subtotal_minor = 0
        all_available = True

        for ci, variant, product, size, color, inv in rows:
            avail = max(0, inv.quantity_on_hand - inv.quantity_reserved) if inv else 0
            allow_backorder = inv.allow_backorder if inv else False

            unavailable_reason: str | None = None
            if product.status != "active" or product.deleted_at is not None:
                unavailable_reason = "This product is no longer available."
            elif not variant.is_active:
                unavailable_reason = "This size/color variant is no longer available."
            elif not allow_backorder and avail == 0:
                unavailable_reason = "Currently out of stock."
            elif not allow_backorder and ci.quantity > avail:
                unavailable_reason = f"Only {avail} unit(s) available in stock."

            is_available = unavailable_reason is None
            if not is_available:
                all_available = False
                warnings.append(f"{product.name} ({size.code}): {unavailable_reason}")

            live_unit_price = (
                variant.price_override_minor
                if variant.price_override_minor is not None
                else product.base_price_minor
            )
            compare_price = (
                variant.compare_at_price_minor
                if variant.compare_at_price_minor is not None
                else product.compare_at_price_minor
            )
            price_changed = ci.unit_price_snapshot_minor != live_unit_price
            prev_price = ci.unit_price_snapshot_minor if price_changed else None
            if price_changed:
                warnings.append(
                    f"Price updated for {product.name} ({size.code}) to live catalog price."
                )
                if sync_price_snapshots:
                    ci.unit_price_snapshot_minor = live_unit_price

            line_total = live_unit_price * ci.quantity
            item_count += ci.quantity
            subtotal_minor += line_total
            items.append(
                CartItemResponse(
                    id=ci.id,
                    variant_id=variant.id,
                    product_id=product.id,
                    product_name=product.name,
                    product_slug=product.slug,
                    sku=variant.sku,
                    size_code=size.code,
                    color_name=color.name,
                    color_hex=color.hex_code,
                    image_url=img_map.get(product.id),
                    quantity=ci.quantity,
                    unit_price_minor=live_unit_price,
                    compare_at_price_minor=compare_price,
                    previous_unit_price_minor=prev_price,
                    price_changed=price_changed,
                    line_total_minor=line_total,
                    available_stock=avail,
                    allow_backorder=allow_backorder,
                    is_available=is_available,
                    unavailable_reason=unavailable_reason,
                )
            )

        # Evaluate coupon strictly on backend
        applied_coupon: AppliedCouponSummary | None = None
        coupon_warning: str | None = None
        discount_minor = 0
        coupon_free_ship = False

        if cart.applied_coupon_id is not None:
            coupon = db.scalar(select(Coupon).where(Coupon.id == cart.applied_coupon_id))
            valid, err_msg, calc_discount, grants_free_ship = evaluate_coupon(
                db,
                coupon=coupon,
                subtotal_minor=subtotal_minor,
                user_id=cart.user_id,
            )
            if valid and coupon is not None:
                discount_minor = calc_discount
                coupon_free_ship = grants_free_ship
                applied_coupon = AppliedCouponSummary(
                    code=coupon.code,
                    title=coupon.title,
                    description=coupon.description,
                    discount_type=coupon.discount_type,
                    discount_minor=discount_minor,
                )
            else:
                coupon_warning = err_msg
                if err_msg:
                    warnings.append(err_msg)

        taxable_subtotal = max(0, subtotal_minor - discount_minor)
        if coupon_free_ship or taxable_subtotal >= threshold_minor:
            shipping_minor = 0
        else:
            shipping_minor = standard_shipping_minor

        free_ship_remaining = 0 if coupon_free_ship else max(0, threshold_minor - taxable_subtotal)
        total_minor = taxable_subtotal + shipping_minor

        return CartResponse(
            id=cart.id,
            currency=cart.currency,
            item_count=item_count,
            subtotal_minor=subtotal_minor,
            discount_minor=discount_minor,
            shipping_minor=shipping_minor,
            free_shipping_threshold_minor=threshold_minor,
            free_shipping_remaining_minor=free_ship_remaining,
            total_minor=total_minor,
            applied_coupon=applied_coupon,
            coupon_warning=coupon_warning,
            can_checkout=len(items) > 0 and all_available,
            warnings=warnings,
            items=items,
        )
