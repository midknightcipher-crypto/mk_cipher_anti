"""Business logic for persistent shopping cart, backend coupon validation, and wishlist."""

from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.models.catalog import Inventory, Product, ProductVariant
from app.models.shopping import CartItem
from app.repositories.cart_repository import CartRepository, evaluate_coupon
from app.repositories.wishlist_repository import WishlistRepository
from app.schemas.cart import (
    CartApplyCouponRequest,
    CartItemAddRequest,
    CartItemUpdateRequest,
    CartResponse,
    CartValidationResponse,
    WishlistMoveToCartRequest,
    WishlistMoveToCartResponse,
    WishlistResponse,
    WishlistToggleRequest,
    WishlistToggleResponse,
)


class CartService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def get_cart(
        self, db: Session, *, user_id: UUID | None, guest_token: str | None
    ) -> CartResponse:
        cart = CartRepository.get_active_cart(db, user_id=user_id, guest_token=guest_token)
        response = CartRepository.build_cart_response(
            db,
            cart,
            default_currency=self._settings.default_currency,
            sync_price_snapshots=True,
        )
        if cart is not None and db.dirty:
            db.commit()
        return response

    def add_item(
        self,
        db: Session,
        *,
        user_id: UUID | None,
        guest_token: str | None,
        payload: CartItemAddRequest,
    ) -> CartResponse:
        row = db.execute(
            select(ProductVariant, Product, Inventory)
            .join(Product, Product.id == ProductVariant.product_id)
            .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
            .where(
                ProductVariant.id == payload.variant_id,
                ProductVariant.is_active.is_(True),
                Product.status == "active",
                Product.deleted_at.is_(None),
            )
        ).first()
        if row is None:
            raise AppError(
                code="variant_not_found",
                message="Selected size/color variant is unavailable.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        variant, product, inv = row
        avail = max(0, inv.quantity_on_hand - inv.quantity_reserved) if inv else 0
        allow_backorder = inv.allow_backorder if inv else False

        cart = CartRepository.get_or_create_active_cart(
            db,
            user_id=user_id,
            guest_token=guest_token,
            currency=product.currency or self._settings.default_currency,
        )
        existing = CartRepository.get_cart_item_by_variant(db, cart.id, variant.id)
        desired_qty = (existing.quantity if existing else 0) + payload.quantity

        if not allow_backorder and desired_qty > avail:
            raise AppError(
                code="insufficient_stock",
                message=f"Only {avail} unit(s) currently available for this selection.",
                status_code=status.HTTP_409_CONFLICT,
            )
        if desired_qty > 20:
            raise AppError(
                code="max_quantity_exceeded",
                message="Maximum 20 units per item allowed in a single order.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        unit_price = (
            variant.price_override_minor
            if variant.price_override_minor is not None
            else product.base_price_minor
        )
        if existing is not None:
            existing.quantity = desired_qty
            existing.unit_price_snapshot_minor = unit_price
        else:
            db.add(
                CartItem(
                    cart_id=cart.id,
                    variant_id=variant.id,
                    quantity=payload.quantity,
                    unit_price_snapshot_minor=unit_price,
                )
            )
        db.commit()
        return CartRepository.build_cart_response(
            db, cart, default_currency=self._settings.default_currency
        )

    def update_item(
        self,
        db: Session,
        *,
        user_id: UUID | None,
        guest_token: str | None,
        item_id: UUID,
        payload: CartItemUpdateRequest,
    ) -> CartResponse:
        cart = CartRepository.get_active_cart(db, user_id=user_id, guest_token=guest_token)
        if cart is None:
            raise AppError(
                code="cart_not_found",
                message="Shopping bag not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        item = CartRepository.get_cart_item(db, cart.id, item_id)
        if item is None:
            raise AppError(
                code="cart_item_not_found",
                message="Item not found in your shopping bag.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        row = db.execute(
            select(ProductVariant, Product, Inventory)
            .join(Product, Product.id == ProductVariant.product_id)
            .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
            .where(ProductVariant.id == item.variant_id)
        ).first()
        if row is None:
            raise AppError(
                code="variant_not_found",
                message="This variant is no longer available.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        variant, product, inv = row
        if product.status != "active" or product.deleted_at is not None or not variant.is_active:
            raise AppError(
                code="variant_unavailable",
                message="This product is no longer available. Please remove it from your bag.",
                status_code=status.HTTP_409_CONFLICT,
            )
        avail = max(0, inv.quantity_on_hand - inv.quantity_reserved) if inv else 0
        allow_backorder = inv.allow_backorder if inv else False
        if not allow_backorder and payload.quantity > avail:
            raise AppError(
                code="insufficient_stock",
                message=f"Only {avail} unit(s) currently available.",
                status_code=status.HTTP_409_CONFLICT,
            )
        item.quantity = payload.quantity
        live_price = (
            variant.price_override_minor
            if variant.price_override_minor is not None
            else product.base_price_minor
        )
        item.unit_price_snapshot_minor = live_price
        db.commit()
        return CartRepository.build_cart_response(
            db, cart, default_currency=self._settings.default_currency
        )

    def remove_item(
        self,
        db: Session,
        *,
        user_id: UUID | None,
        guest_token: str | None,
        item_id: UUID,
    ) -> CartResponse:
        cart = CartRepository.get_active_cart(db, user_id=user_id, guest_token=guest_token)
        if cart is None:
            return CartRepository.build_cart_response(
                db, None, default_currency=self._settings.default_currency
            )
        item = CartRepository.get_cart_item(db, cart.id, item_id)
        if item is not None:
            db.delete(item)
            db.flush()
        response = CartRepository.build_cart_response(
            db, cart, default_currency=self._settings.default_currency
        )
        if not response.items and cart.applied_coupon_id is not None:
            cart.applied_coupon_id = None
            response = CartRepository.build_cart_response(
                db, cart, default_currency=self._settings.default_currency
            )
        db.commit()
        return response

    def apply_coupon(
        self,
        db: Session,
        *,
        user_id: UUID | None,
        guest_token: str | None,
        payload: CartApplyCouponRequest,
    ) -> CartResponse:
        cart = CartRepository.get_active_cart(db, user_id=user_id, guest_token=guest_token)
        if cart is None:
            raise AppError(
                code="cart_empty",
                message="Add items to your shopping bag before applying a coupon.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        preview = CartRepository.build_cart_response(
            db, cart, default_currency=self._settings.default_currency
        )
        if not preview.items:
            raise AppError(
                code="cart_empty",
                message="Add items to your shopping bag before applying a coupon.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        coupon = CartRepository.get_coupon_by_code(db, payload.code)
        is_valid, err_msg, _, _ = evaluate_coupon(
            db,
            coupon=coupon,
            subtotal_minor=preview.subtotal_minor,
            user_id=user_id,
        )
        if not is_valid or coupon is None:
            raise AppError(
                code="invalid_coupon",
                message=err_msg or "Coupon code is invalid or expired.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        cart.applied_coupon_id = coupon.id
        db.commit()
        return CartRepository.build_cart_response(
            db, cart, default_currency=self._settings.default_currency
        )

    def remove_coupon(
        self,
        db: Session,
        *,
        user_id: UUID | None,
        guest_token: str | None,
    ) -> CartResponse:
        cart = CartRepository.get_active_cart(db, user_id=user_id, guest_token=guest_token)
        if cart is not None and cart.applied_coupon_id is not None:
            cart.applied_coupon_id = None
            db.commit()
        return CartRepository.build_cart_response(
            db, cart, default_currency=self._settings.default_currency
        )

    def validate_for_checkout(
        self,
        db: Session,
        *,
        user_id: UUID | None,
        guest_token: str | None,
    ) -> CartValidationResponse:
        cart = CartRepository.get_active_cart(db, user_id=user_id, guest_token=guest_token)
        response = CartRepository.build_cart_response(
            db,
            cart,
            default_currency=self._settings.default_currency,
            sync_price_snapshots=True,
        )
        if cart is not None and db.dirty:
            db.commit()

        errors: list[str] = []
        if not response.items:
            errors.append("Your shopping bag is empty.")
        for item in response.items:
            if not item.is_available:
                errors.append(
                    f"{item.product_name} ({item.color_name} / {item.size_code}): "
                    f"{item.unavailable_reason}"
                )
        if response.coupon_warning:
            errors.append(response.coupon_warning)

        return CartValidationResponse(valid=len(errors) == 0, errors=errors, cart=response)


class WishlistService:
    @staticmethod
    def get_wishlist(db: Session, user_id: UUID) -> WishlistResponse:
        return WishlistRepository.build_wishlist_response(db, user_id)

    @staticmethod
    def toggle(
        db: Session, user_id: UUID, payload: WishlistToggleRequest
    ) -> WishlistToggleResponse:
        product = db.scalar(
            select(Product).where(
                Product.id == payload.product_id,
                Product.status == "active",
                Product.deleted_at.is_(None),
            )
        )
        if product is None:
            raise AppError(
                code="product_not_found",
                message="Product not found or inactive.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        wishlisted, count = WishlistRepository.toggle_item(
            db,
            user_id=user_id,
            product_id=payload.product_id,
            variant_id=payload.variant_id,
        )
        db.commit()
        return WishlistToggleResponse(
            product_id=payload.product_id,
            wishlisted=wishlisted,
            count=count,
        )

    @staticmethod
    def remove_item(db: Session, user_id: UUID, item_id: UUID) -> WishlistResponse:
        item = WishlistRepository.get_item_for_user(db, user_id, item_id)
        if item is None:
            raise AppError(
                code="wishlist_item_not_found",
                message="Wishlist item not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        db.delete(item)
        db.commit()
        return WishlistRepository.build_wishlist_response(db, user_id)

    @staticmethod
    def move_to_cart(
        db: Session,
        *,
        settings: Settings,
        user_id: UUID,
        item_id: UUID,
        payload: WishlistMoveToCartRequest,
    ) -> WishlistMoveToCartResponse:
        item = WishlistRepository.get_item_for_user(db, user_id, item_id)
        if item is None:
            raise AppError(
                code="wishlist_item_not_found",
                message="Wishlist item not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        target_variant_id = payload.variant_id or item.variant_id
        if target_variant_id is None:
            # Pick first active in-stock variant for this product
            target_variant_id = db.scalar(
                select(ProductVariant.id)
                .join(Inventory, Inventory.variant_id == ProductVariant.id)
                .where(
                    ProductVariant.product_id == item.product_id,
                    ProductVariant.is_active.is_(True),
                    (Inventory.quantity_on_hand - Inventory.quantity_reserved > 0)
                    | Inventory.allow_backorder.is_(True),
                )
                .limit(1)
            )
        if target_variant_id is None:
            raise AppError(
                code="product_out_of_stock",
                message="This product is currently out of stock and cannot be moved to your bag.",
                status_code=status.HTTP_409_CONFLICT,
            )

        row = db.execute(
            select(ProductVariant, Product, Inventory)
            .join(Product, Product.id == ProductVariant.product_id)
            .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
            .where(
                ProductVariant.id == target_variant_id,
                ProductVariant.product_id == item.product_id,
                ProductVariant.is_active.is_(True),
                Product.status == "active",
                Product.deleted_at.is_(None),
            )
        ).first()
        if row is None:
            raise AppError(
                code="variant_unavailable",
                message="This product or variant is no longer available.",
                status_code=status.HTTP_409_CONFLICT,
            )
        variant, product, inv = row
        avail = max(0, inv.quantity_on_hand - inv.quantity_reserved) if inv else 0
        allow_backorder = inv.allow_backorder if inv else False

        cart = CartRepository.get_or_create_active_cart(
            db,
            user_id=user_id,
            guest_token=None,
            currency=product.currency or settings.default_currency,
        )
        existing = CartRepository.get_cart_item_by_variant(db, cart.id, variant.id)
        desired_qty = (existing.quantity if existing else 0) + payload.quantity
        if not allow_backorder and desired_qty > avail:
            raise AppError(
                code="insufficient_stock",
                message=f"Only {avail} unit(s) available for this selection.",
                status_code=status.HTTP_409_CONFLICT,
            )

        live_price = (
            variant.price_override_minor
            if variant.price_override_minor is not None
            else product.base_price_minor
        )
        if existing is not None:
            existing.quantity = min(desired_qty, 20)
            existing.unit_price_snapshot_minor = live_price
        else:
            db.add(
                CartItem(
                    cart_id=cart.id,
                    variant_id=variant.id,
                    quantity=payload.quantity,
                    unit_price_snapshot_minor=live_price,
                )
            )
        db.delete(item)
        db.commit()

        return WishlistMoveToCartResponse(
            message=f"{product.name} moved to your shopping bag.",
            cart=CartRepository.build_cart_response(
                db, cart, default_currency=settings.default_currency
            ),
            wishlist=WishlistRepository.build_wishlist_response(db, user_id),
        )
