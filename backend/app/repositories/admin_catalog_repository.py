"""Data access layer for admin catalog CRUD, variants, images, taxonomy, and audit logs."""

from math import ceil
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.catalog import (
    Category,
    Color,
    Inventory,
    Product,
    ProductCollection,
    ProductImage,
    ProductTag,
    ProductVariant,
    Size,
    Tag,
)
from app.models.content_ops import AdminActivityLog
from app.models.media import MediaAsset
from app.models.orders import OrderItem
from app.schemas.admin_catalog import (
    AdminProductDetailResponse,
    AdminProductImageResponse,
    AdminProductListItem,
    AdminProductListResponse,
    AdminVariantResponse,
)
from app.schemas.storefront import PaginationMeta


class AdminCatalogRepository:
    @staticmethod
    def log_admin_action(
        db: Session,
        *,
        actor_id: UUID | None,
        action: str,
        entity_type: str,
        entity_id: UUID | None,
        changes: dict | None = None,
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

    @staticmethod
    def list_products(
        db: Session,
        *,
        search: str | None = None,
        status_filter: str | None = None,
        category_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> AdminProductListResponse:
        base = (
            select(Product, Category)
            .join(Category, Category.id == Product.category_id)
            .where(Product.deleted_at.is_(None))
        )
        if status_filter == "archived":
            base = (
                select(Product, Category)
                .join(Category, Category.id == Product.category_id)
                .where(or_(Product.status == "archived", Product.deleted_at.is_not(None)))
            )
        elif status_filter in {"draft", "active"}:
            base = base.where(Product.status == status_filter)

        if category_id is not None:
            base = base.where(Product.category_id == category_id)
        if search:
            pat = f"%{search.strip()}%"
            base = base.where(
                or_(
                    Product.name.ilike(pat),
                    Product.slug.ilike(pat),
                    Product.sku_prefix.ilike(pat),
                )
            )

        total_items = int(db.scalar(select(func.count()).select_from(base.subquery())) or 0)
        total_pages = ceil(total_items / page_size) if total_items > 0 else 0

        rows = db.execute(
            base.order_by(Product.updated_at.desc()).offset((page - 1) * page_size).limit(page_size)
        ).all()
        if not rows:
            return AdminProductListResponse(
                items=[],
                meta=PaginationMeta(
                    page=page, page_size=page_size, total_items=total_items, total_pages=total_pages
                ),
            )

        product_ids = [p.id for p, _ in rows]

        var_rows = db.execute(
            select(
                ProductVariant.product_id,
                func.count(ProductVariant.id),
                func.coalesce(
                    func.sum(
                        func.greatest(0, Inventory.quantity_on_hand - Inventory.quantity_reserved)
                    ),
                    0,
                ),
            )
            .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
            .where(ProductVariant.product_id.in_(product_ids))
            .group_by(ProductVariant.product_id)
        ).all()
        var_stats = {pid: (int(cnt), int(stk)) for pid, cnt, stk in var_rows}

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
        primary_imgs: dict[UUID, str] = {}
        for pid, url in img_rows:
            primary_imgs.setdefault(pid, url)

        items = [
            AdminProductListItem(
                id=p.id,
                name=p.name,
                slug=p.slug,
                sku_prefix=p.sku_prefix,
                category_id=c.id,
                category_name=c.name,
                category_slug=c.slug,
                currency=p.currency,
                base_price_minor=p.base_price_minor,
                compare_at_price_minor=p.compare_at_price_minor,
                status="archived" if p.deleted_at is not None else p.status,
                is_featured=p.is_featured,
                is_new_arrival=p.is_new_arrival,
                variant_count=var_stats.get(p.id, (0, 0))[0],
                total_stock=var_stats.get(p.id, (0, 0))[1],
                primary_image_url=primary_imgs.get(p.id),
                updated_at=p.updated_at,
            )
            for p, c in rows
        ]
        return AdminProductListResponse(
            items=items,
            meta=PaginationMeta(
                page=page, page_size=page_size, total_items=total_items, total_pages=total_pages
            ),
        )

    @staticmethod
    def get_product_detail(db: Session, product_id: UUID) -> AdminProductDetailResponse | None:
        row = db.execute(
            select(Product, Category)
            .join(Category, Category.id == Product.category_id)
            .where(Product.id == product_id)
        ).first()
        if row is None:
            return None
        product, category = row

        img_rows = db.execute(
            select(ProductImage, MediaAsset, Color.name)
            .join(MediaAsset, MediaAsset.id == ProductImage.media_asset_id)
            .outerjoin(Color, Color.id == ProductImage.color_id)
            .where(ProductImage.product_id == product.id)
            .order_by(ProductImage.is_primary.desc(), ProductImage.sort_order.asc())
        ).all()
        images = [
            AdminProductImageResponse(
                id=pi.id,
                media_asset_id=asset.id,
                public_id=asset.public_id,
                url=asset.url,
                secure_url=asset.secure_url,
                alt_text=pi.alt_text,
                color_id=pi.color_id,
                color_name=color_name,
                is_primary=pi.is_primary,
                sort_order=pi.sort_order,
            )
            for pi, asset, color_name in img_rows
        ]

        var_rows = db.execute(
            select(ProductVariant, Size, Color, Inventory)
            .join(Size, Size.id == ProductVariant.size_id)
            .join(Color, Color.id == ProductVariant.color_id)
            .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
            .where(ProductVariant.product_id == product.id)
            .order_by(Color.sort_order.asc(), Size.sort_order.asc())
        ).all()
        variants = [
            AdminVariantResponse(
                id=v.id,
                product_id=v.product_id,
                sku=v.sku,
                size_id=s.id,
                size_code=s.code,
                size_name=s.name,
                color_id=c.id,
                color_name=c.name,
                color_hex=c.hex_code,
                price_override_minor=v.price_override_minor,
                compare_at_price_minor=v.compare_at_price_minor,
                effective_price_minor=(
                    v.price_override_minor
                    if v.price_override_minor is not None
                    else product.base_price_minor
                ),
                weight_grams=v.weight_grams,
                is_active=v.is_active,
                quantity_on_hand=inv.quantity_on_hand if inv else 0,
                quantity_reserved=inv.quantity_reserved if inv else 0,
                available_stock=(
                    max(0, inv.quantity_on_hand - inv.quantity_reserved) if inv else 0
                ),
                low_stock_threshold=inv.low_stock_threshold if inv else 5,
                allow_backorder=inv.allow_backorder if inv else False,
            )
            for v, s, c, inv in var_rows
        ]

        tag_ids = list(
            db.scalars(select(ProductTag.tag_id).where(ProductTag.product_id == product.id)).all()
        )
        collection_ids = list(
            db.scalars(
                select(ProductCollection.collection_id).where(
                    ProductCollection.product_id == product.id
                )
            ).all()
        )
        order_ref_count = int(
            db.scalar(select(func.count(OrderItem.id)).where(OrderItem.product_id == product.id))
            or 0
        )

        return AdminProductDetailResponse(
            id=product.id,
            department_id=product.department_id,
            category_id=product.category_id,
            category_name=category.name,
            category_slug=category.slug,
            name=product.name,
            slug=product.slug,
            sku_prefix=product.sku_prefix,
            short_description=product.short_description,
            description=product.description,
            fabric_composition=product.fabric_composition,
            care_instructions=product.care_instructions,
            fit_type=product.fit_type,
            model_info=product.model_info,
            currency=product.currency,
            base_price_minor=product.base_price_minor,
            compare_at_price_minor=product.compare_at_price_minor,
            tax_rate_bps=product.tax_rate_bps,
            status="archived" if product.deleted_at is not None else product.status,
            is_featured=product.is_featured,
            is_new_arrival=product.is_new_arrival,
            attributes_json=dict(product.attributes_json or {}),
            seo_title=product.seo_title,
            seo_description=product.seo_description,
            tag_ids=tag_ids,
            collection_ids=collection_ids,
            images=images,
            variants=variants,
            has_order_history=order_ref_count > 0,
            published_at=product.published_at,
            created_at=product.created_at,
            updated_at=product.updated_at,
        )

    @staticmethod
    def sync_tags(db: Session, product_id: UUID, tag_ids: list[UUID]) -> None:
        existing = list(
            db.scalars(select(ProductTag).where(ProductTag.product_id == product_id)).all()
        )
        for row in existing:
            db.delete(row)
        db.flush()
        for tid in set(tag_ids):
            if db.scalar(select(Tag.id).where(Tag.id == tid)) is not None:
                db.add(ProductTag(product_id=product_id, tag_id=tid))

    @staticmethod
    def sync_collections(db: Session, product_id: UUID, collection_ids: list[UUID]) -> None:
        existing = list(
            db.scalars(
                select(ProductCollection).where(ProductCollection.product_id == product_id)
            ).all()
        )
        for row in existing:
            db.delete(row)
        db.flush()
        for cid in set(collection_ids):
            db.add(ProductCollection(product_id=product_id, collection_id=cid))
