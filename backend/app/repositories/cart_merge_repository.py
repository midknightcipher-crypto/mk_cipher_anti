"""Atomic guest-cart to authenticated user-cart merge helper."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Inventory
from app.models.shopping import Cart, CartItem


class CartMergeRepository:
    @staticmethod
    def merge_guest_cart_into_user_cart(
        db: Session, *, guest_token: str | None, user_id: UUID, default_currency: str = "INR"
    ) -> int:
        """Merge active guest cart items into user's active cart inside the caller's tx.

        Returns the number of item lines merged.
        """
        if not guest_token:
            return 0

        guest_cart = db.scalar(
            select(Cart)
            .where(Cart.guest_token == guest_token, Cart.status == "active")
            .with_for_update()
        )
        if guest_cart is None:
            return 0

        guest_items = list(
            db.scalars(select(CartItem).where(CartItem.cart_id == guest_cart.id)).all()
        )
        if not guest_items:
            guest_cart.status = "converted"
            return 0

        user_cart = db.scalar(
            select(Cart).where(Cart.user_id == user_id, Cart.status == "active").with_for_update()
        )
        if user_cart is None:
            # Promote guest cart cleanly to the authenticated customer.
            guest_cart.user_id = user_id
            guest_cart.guest_token = None
            guest_cart.currency = guest_cart.currency or default_currency
            db.flush()
            return len(guest_items)

        existing_by_variant = {
            item.variant_id: item
            for item in db.scalars(select(CartItem).where(CartItem.cart_id == user_cart.id)).all()
        }

        merged_count = 0
        for g_item in guest_items:
            inv = db.scalar(select(Inventory).where(Inventory.variant_id == g_item.variant_id))
            has_stock_record = inv is not None
            avail = max(0, inv.quantity_on_hand - inv.quantity_reserved) if inv else 0
            allow_backorder = inv.allow_backorder if inv else False

            existing = existing_by_variant.get(g_item.variant_id)
            if existing is not None:
                combined = existing.quantity + g_item.quantity
                if not has_stock_record or allow_backorder:
                    existing.quantity = min(combined, 20)
                elif avail > 0:
                    existing.quantity = max(1, min(combined, avail, 20))
            else:
                if not has_stock_record or allow_backorder:
                    qty = min(g_item.quantity, 20)
                elif avail > 0:
                    qty = max(1, min(g_item.quantity, avail, 20))
                else:
                    qty = g_item.quantity
                db.add(
                    CartItem(
                        cart_id=user_cart.id,
                        variant_id=g_item.variant_id,
                        quantity=qty,
                        unit_price_snapshot_minor=g_item.unit_price_snapshot_minor,
                    )
                )
            db.delete(g_item)
            merged_count += 1

        if user_cart.applied_coupon_id is None and guest_cart.applied_coupon_id is not None:
            user_cart.applied_coupon_id = guest_cart.applied_coupon_id

        guest_cart.status = "converted"
        db.flush()
        return merged_count
