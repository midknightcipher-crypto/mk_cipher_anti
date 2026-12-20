"""Data access layer for authenticated customer wishlists with unavailable-item handling."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.catalog import (
    Category,
    Color,
    Inventory,
    Product,
    ProductImage,
    ProductVariant,
    Size,
)
from app.models.media import MediaAsset
from app.models.shopping import Wishlist, WishlistItem
from app.schemas.cart import WishlistItemResponse, WishlistResponse
from app.schemas.storefront import ColorSummary, ProductCardResponse


class WishlistRepository:
    @staticmethod
    def get_or_create_wishlist(db: Session, user_id: UUID) -> Wishlist:
        wishlist = db.scalar(select(Wishlist).where(Wishlist.user_id == user_id))
        if wishlist is not None:
            return wishlist
        wishlist = Wishlist(user_id=user_id, name="Saved Items")
        db.add(wishlist)
        db.flush()
        return wishlist

    @staticmethod
    def get_item_for_user(db: Session, user_id: UUID, item_id: UUID) -> WishlistItem | None:
        return db.scalar(
            select(WishlistItem)
            .join(Wishlist, Wishlist.id == WishlistItem.wishlist_id)
            .where(Wishlist.user_id == user_id, WishlistItem.id == item_id)
        )

    @staticmethod
    def count_items(db: Session, wishlist_id: UUID) -> int:
        return int(
            db.scalar(
                select(func.count(WishlistItem.id)).where(WishlistItem.wishlist_id == wishlist_id)
            )
            or 0
        )

    @staticmethod
    def toggle_item(
        db: Session,
        *,
        user_id: UUID,
        product_id: UUID,
        variant_id: UUID | None = None,
    ) -> tuple[bool, int]:
        wishlist = WishlistRepository.get_or_create_wishlist(db, user_id)
        existing = db.scalar(
            select(WishlistItem).where(
                WishlistItem.wishlist_id == wishlist.id,
                WishlistItem.product_id == product_id,
            )
        )

        if existing is not None:
            db.delete(existing)
            db.flush()
            return False, WishlistRepository.count_items(db, wishlist.id)

        item = WishlistItem(
            wishlist_id=wishlist.id,
            product_id=product_id,
            variant_id=variant_id,
        )
        db.add(item)
        db.flush()
        return True, WishlistRepository.count_items(db, wishlist.id)

    @staticmethod
    def build_wishlist_response(db: Session, user_id: UUID) -> WishlistResponse:
        wishlist = db.scalar(select(Wishlist).where(Wishlist.user_id == user_id))
        if wishlist is None:
            return WishlistResponse(count=0, product_ids=[], items=[])

        rows = db.execute(
            select(WishlistItem, Product, Category)
            .join(Product, Product.id == WishlistItem.product_id)
            .join(Category, Category.id == Product.category_id)
            .where(WishlistItem.wishlist_id == wishlist.id)
            .order_by(WishlistItem.created_at.desc())
        ).all()
        if not rows:
            return WishlistResponse(count=0, product_ids=[], items=[])

        product_ids = list({p.id for _, p, _ in rows})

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

        var_rows = db.execute(
            select(ProductVariant, Size, Color, Inventory)
            .join(Size, Size.id == ProductVariant.size_id)
            .join(Color, Color.id == ProductVariant.color_id)
            .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
            .where(ProductVariant.product_id.in_(product_ids))
            .order_by(Color.sort_order.asc(), Size.sort_order.asc())
        ).all()

        variants_by_id: dict[UUID, tuple[ProductVariant, Size, Color, Inventory | None]] = {}
        stock_by_product: dict[UUID, int] = {}
        default_variant_by_product: dict[UUID, UUID] = {}
        colors_by_product: dict[UUID, dict[UUID, ColorSummary]] = {}
        backorder_by_product: dict[UUID, bool] = {}

        for v, s, c, inv in var_rows:
            variants_by_id[v.id] = (v, s, c, inv)
            if not v.is_active:
                continue
            avail = max(0, inv.quantity_on_hand - inv.quantity_reserved) if inv else 0
            stock_by_product[v.product_id] = stock_by_product.get(v.product_id, 0) + avail
            if inv and inv.allow_backorder:
                backorder_by_product[v.product_id] = True
            colors_by_product.setdefault(v.product_id, {})[c.id] = ColorSummary(
                id=c.id, name=c.name, slug=c.slug, hex_code=c.hex_code
            )
            if v.product_id not in default_variant_by_product and (
                avail > 0 or (inv and inv.allow_backorder)
            ):
                default_variant_by_product[v.product_id] = v.id

        items: list[WishlistItemResponse] = []
        product_id_list: list[UUID] = []

        for wi, product, category in rows:
            product_id_list.append(product.id)
            total_avail = stock_by_product.get(product.id, 0)
            has_backorder = backorder_by_product.get(product.id, False)

            sel_size_code: str | None = None
            sel_color_name: str | None = None
            unavailable_reason: str | None = None
            item_avail_stock = total_avail

            if product.status != "active" or product.deleted_at is not None:
                unavailable_reason = "No longer available."
                item_avail_stock = 0
            elif wi.variant_id and wi.variant_id in variants_by_id:
                v, s, c, inv = variants_by_id[wi.variant_id]
                sel_size_code = s.code
                sel_color_name = c.name
                v_avail = max(0, inv.quantity_on_hand - inv.quantity_reserved) if inv else 0
                item_avail_stock = v_avail
                if not v.is_active:
                    unavailable_reason = f"Selected variant ({c.name} / {s.code}) is unavailable."
                elif v_avail == 0 and not (inv and inv.allow_backorder):
                    unavailable_reason = f"{c.name} / {s.code} is currently out of stock."
            elif total_avail == 0 and not has_backorder:
                unavailable_reason = "Currently out of stock."

            card = ProductCardResponse(
                id=product.id,
                name=product.name,
                slug=product.slug,
                category_name=category.name,
                category_slug=category.slug,
                currency=product.currency,
                base_price_minor=product.base_price_minor,
                compare_at_price_minor=product.compare_at_price_minor,
                primary_image_url=img_map.get(product.id),
                primary_image_alt=product.name,
                is_featured=product.is_featured,
                is_new_arrival=product.is_new_arrival,
                available_stock=total_avail,
                colors=list(colors_by_product.get(product.id, {}).values()),
                default_variant_id=default_variant_by_product.get(product.id),
                total_sold=0,
            )

            items.append(
                WishlistItemResponse(
                    id=wi.id,
                    product_id=product.id,
                    variant_id=wi.variant_id or default_variant_by_product.get(product.id),
                    selected_size_code=sel_size_code,
                    selected_color_name=sel_color_name,
                    is_available=unavailable_reason is None,
                    unavailable_reason=unavailable_reason,
                    available_stock=item_avail_stock,
                    product=card,
                )
            )

        return WishlistResponse(count=len(items), product_ids=product_id_list, items=items)
