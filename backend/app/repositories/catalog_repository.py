"""Data access layer for public catalog, product cards, filtering, search, and detail."""

from datetime import UTC, datetime
from math import ceil
from uuid import UUID

from fastapi import status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.exceptions import AppError
from app.models.auth import User
from app.models.catalog import (
    Category,
    Collection,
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
from app.models.media import MediaAsset
from app.models.orders import Order, OrderItem
from app.models.returns_reviews import Review
from app.models.shopping import RecentlyViewedProduct, RecentSearch, WishlistItem
from app.schemas.storefront import (
    AppliedCatalogFilters,
    AvailabilityCounts,
    CatalogFacets,
    CategoryDetailResponse,
    CategorySummary,
    CategoryTreeResponse,
    CollectionSummary,
    ColorFacetItem,
    ColorSummary,
    MediaAssetSummary,
    PaginationMeta,
    PriceRangeFacet,
    ProductCardResponse,
    ProductDetailResponse,
    ProductReviewItem,
    ProductReviewsResponse,
    ProductReviewSummary,
    ProductTypeFacetItem,
    ProductVariantResponse,
    RecentSearchItem,
    SearchSuggestionCategory,
    SearchSuggestionProduct,
    SearchSuggestionsResponse,
    SizeFacetItem,
    SizeSummary,
    StringFacetItem,
)


def _available_stock_expr():
    return func.greatest(0, Inventory.quantity_on_hand - Inventory.quantity_reserved)


def _active_product_stock_subquery():
    """Aggregate available stock per product across active variants."""
    avail = _available_stock_expr()
    return (
        select(
            ProductVariant.product_id.label("product_id"),
            func.coalesce(func.sum(avail), 0).label("available_stock"),
            func.bool_or(Inventory.allow_backorder).label("has_backorder"),
        )
        .join(Inventory, Inventory.variant_id == ProductVariant.id)
        .where(ProductVariant.is_active.is_(True))
        .group_by(ProductVariant.product_id)
        .subquery()
    )


def _sales_subquery():
    """Aggregate real paid/confirmed units sold per product."""
    return (
        select(
            OrderItem.product_id.label("product_id"),
            func.coalesce(func.sum(OrderItem.quantity), 0).label("total_sold"),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(
            OrderItem.product_id.is_not(None),
            Order.payment_status.in_(("paid", "partially_refunded")),
            Order.status.notin_(("cancelled", "pending_payment", "refunded")),
        )
        .group_by(OrderItem.product_id)
        .subquery()
    )


class CatalogRepository:
    @staticmethod
    def build_product_cards(
        db: Session,
        product_ids: list[UUID],
        sold_map: dict[UUID, int] | None = None,
    ) -> list[ProductCardResponse]:
        """Hydrate ProductCardResponse DTOs while preserving input product_ids ordering."""
        if not product_ids:
            return []

        rows = db.execute(
            select(Product, Category)
            .join(Category, Category.id == Product.category_id)
            .where(
                Product.id.in_(product_ids),
                Product.status == "active",
                Product.deleted_at.is_(None),
            )
        ).all()
        product_map: dict[UUID, tuple[Product, Category]] = {p.id: (p, c) for p, c in rows}

        # Images ordered primary first, then sort_order
        img_rows = db.execute(
            select(ProductImage, MediaAsset)
            .join(MediaAsset, MediaAsset.id == ProductImage.media_asset_id)
            .where(ProductImage.product_id.in_(product_ids))
            .order_by(
                ProductImage.product_id,
                ProductImage.is_primary.desc(),
                ProductImage.sort_order.asc(),
            )
        ).all()
        images_by_product: dict[UUID, list[tuple[ProductImage, MediaAsset]]] = {}
        for pi, asset in img_rows:
            images_by_product.setdefault(pi.product_id, []).append((pi, asset))

        # Active variants + colors + live stock
        variant_rows = db.execute(
            select(ProductVariant, Color, Inventory)
            .join(Color, Color.id == ProductVariant.color_id)
            .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
            .where(
                ProductVariant.product_id.in_(product_ids),
                ProductVariant.is_active.is_(True),
            )
            .order_by(Color.sort_order.asc(), ProductVariant.created_at.asc())
        ).all()

        stock_by_product: dict[UUID, int] = {}
        colors_by_product: dict[UUID, dict[UUID, ColorSummary]] = {}
        default_variant_by_product: dict[UUID, UUID] = {}
        for variant, color, inv in variant_rows:
            avail = max(0, inv.quantity_on_hand - inv.quantity_reserved) if inv is not None else 0
            stock_by_product[variant.product_id] = (
                stock_by_product.get(variant.product_id, 0) + avail
            )
            colors_by_product.setdefault(variant.product_id, {})
            if color.id not in colors_by_product[variant.product_id]:
                colors_by_product[variant.product_id][color.id] = ColorSummary(
                    id=color.id,
                    name=color.name,
                    slug=color.slug,
                    hex_code=color.hex_code,
                )
            if variant.product_id not in default_variant_by_product and avail > 0:
                default_variant_by_product[variant.product_id] = variant.id

        # If no in-stock variant was picked as default, fallback to first active variant
        for variant, _, _ in variant_rows:
            default_variant_by_product.setdefault(variant.product_id, variant.id)

        cards: list[ProductCardResponse] = []
        for pid in product_ids:
            entry = product_map.get(pid)
            if entry is None:
                continue
            product, category = entry
            avail_stock = stock_by_product.get(pid, 0)
            imgs = images_by_product.get(pid, [])
            primary_url = imgs[0][1].secure_url if len(imgs) >= 1 else None
            primary_alt = (
                imgs[0][0].alt_text or imgs[0][1].alt_text or product.name
                if len(imgs) >= 1
                else product.name
            )
            secondary_url = imgs[1][1].secure_url if len(imgs) >= 2 else None
            cards.append(
                ProductCardResponse(
                    id=product.id,
                    name=product.name,
                    slug=product.slug,
                    category_name=category.name,
                    category_slug=category.slug,
                    currency=product.currency,
                    base_price_minor=product.base_price_minor,
                    compare_at_price_minor=product.compare_at_price_minor,
                    primary_image_url=primary_url,
                    secondary_image_url=secondary_url,
                    primary_image_alt=primary_alt,
                    is_featured=product.is_featured,
                    is_new_arrival=product.is_new_arrival,
                    available_stock=avail_stock,
                    colors=list(colors_by_product.get(pid, {}).values()),
                    default_variant_id=default_variant_by_product.get(pid),
                    total_sold=(sold_map or {}).get(pid, 0),
                )
            )
        return cards

    @staticmethod
    def list_new_arrivals(db: Session, limit: int = 8) -> list[ProductCardResponse]:
        stock_sq = _active_product_stock_subquery()
        stmt = (
            select(Product.id)
            .join(stock_sq, stock_sq.c.product_id == Product.id)
            .where(
                Product.status == "active",
                Product.deleted_at.is_(None),
                Product.is_new_arrival.is_(True),
                or_(stock_sq.c.available_stock > 0, stock_sq.c.has_backorder.is_(True)),
            )
            .order_by(Product.published_at.desc().nulls_last(), Product.created_at.desc())
            .limit(limit)
        )
        ids = list(db.scalars(stmt).all())
        return CatalogRepository.build_product_cards(db, ids)

    @staticmethod
    def list_featured_products(db: Session, limit: int = 8) -> list[ProductCardResponse]:
        stock_sq = _active_product_stock_subquery()
        stmt = (
            select(Product.id)
            .join(stock_sq, stock_sq.c.product_id == Product.id)
            .where(
                Product.status == "active",
                Product.deleted_at.is_(None),
                Product.is_featured.is_(True),
                or_(stock_sq.c.available_stock > 0, stock_sq.c.has_backorder.is_(True)),
            )
            .order_by(Product.published_at.desc().nulls_last(), Product.created_at.desc())
            .limit(limit)
        )
        ids = list(db.scalars(stmt).all())
        return CatalogRepository.build_product_cards(db, ids)

    @staticmethod
    def list_best_sellers(db: Session, limit: int = 8) -> list[ProductCardResponse]:
        """Strictly return products with actual paid/confirmed order volume > 0."""
        stock_sq = _active_product_stock_subquery()
        sales_sq = _sales_subquery()
        stmt = (
            select(Product.id, sales_sq.c.total_sold)
            .join(sales_sq, sales_sq.c.product_id == Product.id)
            .join(stock_sq, stock_sq.c.product_id == Product.id)
            .where(
                Product.status == "active",
                Product.deleted_at.is_(None),
                sales_sq.c.total_sold > 0,
                or_(stock_sq.c.available_stock > 0, stock_sq.c.has_backorder.is_(True)),
            )
            .order_by(sales_sq.c.total_sold.desc(), Product.published_at.desc().nulls_last())
            .limit(limit)
        )
        rows = db.execute(stmt).all()
        ids = [r[0] for r in rows]
        sold_map = {r[0]: int(r[1]) for r in rows}
        return CatalogRepository.build_product_cards(db, ids, sold_map=sold_map)

    @staticmethod
    def list_trending_products(db: Session, limit: int = 8) -> list[ProductCardResponse]:
        """Rank active available products by trending tag, sales, wishlist, and view signals."""
        stock_sq = _active_product_stock_subquery()
        sales_sq = _sales_subquery()
        wish_sq = (
            select(
                WishlistItem.product_id.label("product_id"),
                func.count(WishlistItem.id).label("wish_count"),
            )
            .group_by(WishlistItem.product_id)
            .subquery()
        )
        view_sq = (
            select(
                RecentlyViewedProduct.product_id.label("product_id"),
                func.count(RecentlyViewedProduct.id).label("view_count"),
            )
            .group_by(RecentlyViewedProduct.product_id)
            .subquery()
        )
        tag_sq = (
            select(
                ProductTag.product_id.label("product_id"),
                func.count(Tag.id).label("is_trending_tag"),
            )
            .join(Tag, Tag.id == ProductTag.tag_id)
            .where(Tag.slug == "trending")
            .group_by(ProductTag.product_id)
            .subquery()
        )

        score = (
            func.coalesce(tag_sq.c.is_trending_tag, 0) * 10
            + func.coalesce(sales_sq.c.total_sold, 0) * 3
            + func.coalesce(wish_sq.c.wish_count, 0) * 2
            + func.coalesce(view_sq.c.view_count, 0)
        )

        stmt = (
            select(Product.id, func.coalesce(sales_sq.c.total_sold, 0).label("total_sold"))
            .join(stock_sq, stock_sq.c.product_id == Product.id)
            .outerjoin(sales_sq, sales_sq.c.product_id == Product.id)
            .outerjoin(wish_sq, wish_sq.c.product_id == Product.id)
            .outerjoin(view_sq, view_sq.c.product_id == Product.id)
            .outerjoin(tag_sq, tag_sq.c.product_id == Product.id)
            .where(
                Product.status == "active",
                Product.deleted_at.is_(None),
                or_(stock_sq.c.available_stock > 0, stock_sq.c.has_backorder.is_(True)),
            )
            .order_by(
                score.desc(), Product.published_at.desc().nulls_last(), Product.created_at.desc()
            )
            .limit(limit)
        )
        rows = db.execute(stmt).all()
        ids = [r[0] for r in rows]
        sold_map = {r[0]: int(r[1]) for r in rows}
        return CatalogRepository.build_product_cards(db, ids, sold_map=sold_map)

    @staticmethod
    def list_recently_viewed(
        db: Session,
        *,
        user_id: UUID | None,
        visitor_token: str | None,
        limit: int = 8,
    ) -> list[ProductCardResponse]:
        if user_id is None and not visitor_token:
            return []
        stock_sq = _active_product_stock_subquery()
        owner_filter = (
            RecentlyViewedProduct.user_id == user_id
            if user_id is not None
            else RecentlyViewedProduct.visitor_token == visitor_token
        )
        stmt = (
            select(RecentlyViewedProduct.product_id)
            .join(Product, Product.id == RecentlyViewedProduct.product_id)
            .join(stock_sq, stock_sq.c.product_id == Product.id)
            .where(
                owner_filter,
                Product.status == "active",
                Product.deleted_at.is_(None),
                or_(stock_sq.c.available_stock > 0, stock_sq.c.has_backorder.is_(True)),
            )
            .order_by(RecentlyViewedProduct.viewed_at.desc())
            .limit(limit)
        )
        ids = list(db.scalars(stmt).all())
        return CatalogRepository.build_product_cards(db, ids)

    @staticmethod
    def list_categories_tree(db: Session) -> list[CategoryTreeResponse]:
        parents = CatalogRepository.list_categories_by_slugs(db, parent_only=True)
        if not parents:
            return []
        parent_ids = [p.id for p in parents]
        child_cats = list(
            db.scalars(
                select(Category)
                .where(Category.parent_id.in_(parent_ids), Category.is_active.is_(True))
                .order_by(Category.sort_order.asc(), Category.name.asc())
            ).all()
        )
        child_summaries = (
            CatalogRepository.list_categories_by_slugs(db, slugs=[c.slug for c in child_cats])
            if child_cats
            else []
        )
        children_by_parent: dict[str, list[CategorySummary]] = {}
        for cs in child_summaries:
            if cs.parent_slug:
                children_by_parent.setdefault(cs.parent_slug, []).append(cs)

        return [
            CategoryTreeResponse(
                **p.model_dump(),
                subcategories=children_by_parent.get(p.slug, []),
            )
            for p in parents
        ]

    @staticmethod
    def compute_facets_for_category_ids(
        db: Session, category_ids: list[UUID] | None = None
    ) -> CatalogFacets:
        stock_sq = _active_product_stock_subquery()
        prod_stmt = (
            select(Product.id, Product.base_price_minor)
            .join(stock_sq, stock_sq.c.product_id == Product.id)
            .where(
                Product.status == "active",
                Product.deleted_at.is_(None),
                or_(stock_sq.c.available_stock > 0, stock_sq.c.has_backorder.is_(True)),
            )
        )
        if category_ids is not None:
            if not category_ids:
                return CatalogFacets()
            prod_stmt = prod_stmt.where(Product.category_id.in_(category_ids))

        prod_rows = db.execute(prod_stmt).all()
        if not prod_rows:
            return CatalogFacets()

        prod_ids = [r[0] for r in prod_rows]
        prices = [int(r[1]) for r in prod_rows]
        avail = _available_stock_expr()

        size_rows = db.execute(
            select(Size.code, Size.name, func.count(func.distinct(ProductVariant.product_id)))
            .join(ProductVariant, ProductVariant.size_id == Size.id)
            .join(Inventory, Inventory.variant_id == ProductVariant.id)
            .where(
                ProductVariant.product_id.in_(prod_ids),
                ProductVariant.is_active.is_(True),
                Size.is_active.is_(True),
                or_(avail > 0, Inventory.allow_backorder.is_(True)),
            )
            .group_by(Size.code, Size.name, Size.sort_order)
            .order_by(Size.sort_order.asc())
        ).all()

        color_rows = db.execute(
            select(
                Color.slug,
                Color.name,
                Color.hex_code,
                func.count(func.distinct(ProductVariant.product_id)),
            )
            .join(ProductVariant, ProductVariant.color_id == Color.id)
            .join(Inventory, Inventory.variant_id == ProductVariant.id)
            .where(
                ProductVariant.product_id.in_(prod_ids),
                ProductVariant.is_active.is_(True),
                Color.is_active.is_(True),
                or_(avail > 0, Inventory.allow_backorder.is_(True)),
            )
            .group_by(Color.slug, Color.name, Color.hex_code, Color.sort_order)
            .order_by(Color.sort_order.asc())
        ).all()

        type_rows = db.execute(
            select(Tag.slug, Tag.name, func.count(func.distinct(ProductTag.product_id)))
            .join(ProductTag, ProductTag.tag_id == Tag.id)
            .where(ProductTag.product_id.in_(prod_ids))
            .group_by(Tag.slug, Tag.name)
            .order_by(Tag.name.asc())
        ).all()

        fit_rows = db.execute(
            select(Product.fit_type, func.count(Product.id))
            .where(
                Product.id.in_(prod_ids),
                Product.fit_type.is_not(None),
                Product.fit_type != "",
            )
            .group_by(Product.fit_type)
            .order_by(Product.fit_type.asc())
        ).all()

        pattern_expr = Product.attributes_json["pattern"].astext
        pattern_rows = db.execute(
            select(pattern_expr, func.count(Product.id))
            .where(
                Product.id.in_(prod_ids),
                pattern_expr.is_not(None),
                pattern_expr != "",
            )
            .group_by(pattern_expr)
            .order_by(pattern_expr.asc())
        ).all()

        # Availability counts across all active (non-deleted) products in the category scope
        avail_scope = (
            select(Product.id, stock_sq.c.available_stock, stock_sq.c.has_backorder)
            .outerjoin(stock_sq, stock_sq.c.product_id == Product.id)
            .where(Product.status == "active", Product.deleted_at.is_(None))
        )
        if category_ids is not None:
            avail_scope = avail_scope.where(Product.category_id.in_(category_ids))
        avail_rows = db.execute(avail_scope).all()
        in_stock_cnt = sum(1 for _, stk, bo in avail_rows if (stk or 0) > 0 or bool(bo))
        out_stock_cnt = max(0, len(avail_rows) - in_stock_cnt)

        return CatalogFacets(
            sizes=[SizeFacetItem(code=r[0], name=r[1], count=int(r[2])) for r in size_rows],
            colors=[
                ColorFacetItem(slug=r[0], name=r[1], hex_code=r[2], count=int(r[3]))
                for r in color_rows
            ],
            product_types=[
                ProductTypeFacetItem(slug=r[0], name=r[1], count=int(r[2])) for r in type_rows
            ],
            fits=[StringFacetItem(value=str(r[0]), count=int(r[1])) for r in fit_rows],
            patterns=[StringFacetItem(value=str(r[0]), count=int(r[1])) for r in pattern_rows],
            availability=AvailabilityCounts(
                in_stock=in_stock_cnt,
                out_of_stock=out_stock_cnt,
                all=len(avail_rows),
            ),
            price_range=PriceRangeFacet(min_minor=min(prices), max_minor=max(prices)),
        )

    @staticmethod
    def get_category_detail_by_slug(db: Session, slug: str) -> CategoryDetailResponse | None:
        cat_row = db.execute(
            select(Category, MediaAsset)
            .outerjoin(MediaAsset, MediaAsset.id == Category.image_asset_id)
            .where(Category.slug == slug, Category.is_active.is_(True))
        ).first()
        if cat_row is None:
            return None
        cat, asset = cat_row

        parent_summary: CategorySummary | None = None
        if cat.parent_id is not None:
            parent_list = CatalogRepository.list_categories_by_slugs(
                db,
                slugs=[
                    s
                    for s in [
                        db.scalar(
                            select(Category.slug).where(
                                Category.id == cat.parent_id, Category.is_active.is_(True)
                            )
                        )
                    ]
                    if s
                ],
            )
            parent_summary = parent_list[0] if parent_list else None

        child_cats = list(
            db.scalars(
                select(Category)
                .where(Category.parent_id == cat.id, Category.is_active.is_(True))
                .order_by(Category.sort_order.asc(), Category.name.asc())
            ).all()
        )
        subcategories = (
            CatalogRepository.list_categories_by_slugs(db, slugs=[c.slug for c in child_cats])
            if child_cats
            else []
        )

        scope_ids = [cat.id, *[c.id for c in child_cats]]
        stock_sq = _active_product_stock_subquery()
        product_count = int(
            db.scalar(
                select(func.count(Product.id))
                .join(stock_sq, stock_sq.c.product_id == Product.id)
                .where(
                    Product.category_id.in_(scope_ids),
                    Product.status == "active",
                    Product.deleted_at.is_(None),
                    or_(stock_sq.c.available_stock > 0, stock_sq.c.has_backorder.is_(True)),
                )
            )
            or 0
        )
        facets = CatalogRepository.compute_facets_for_category_ids(db, scope_ids)

        return CategoryDetailResponse(
            id=cat.id,
            name=cat.name,
            slug=cat.slug,
            description=cat.description,
            image_url=asset.secure_url if asset else None,
            parent_slug=parent_summary.slug if parent_summary else None,
            product_count=product_count,
            seo_title=cat.seo_title,
            seo_description=cat.seo_description,
            parent=parent_summary,
            subcategories=subcategories,
            facets=facets,
        )

    @staticmethod
    def list_categories_by_slugs(
        db: Session, slugs: list[str] | None = None, parent_only: bool = False
    ) -> list[CategorySummary]:
        stock_sq = _active_product_stock_subquery()
        stmt = (
            select(Category, MediaAsset)
            .outerjoin(MediaAsset, MediaAsset.id == Category.image_asset_id)
            .where(Category.is_active.is_(True))
        )
        if slugs:
            stmt = stmt.where(Category.slug.in_(slugs))
        if parent_only:
            stmt = stmt.where(Category.parent_id.is_(None))
        stmt = stmt.order_by(Category.sort_order.asc(), Category.name.asc())
        rows = db.execute(stmt).all()

        if not rows:
            return []

        cat_ids = [c.id for c, _ in rows]
        # Count active available products in category OR direct child subcategories
        child_rows = db.execute(
            select(Category.id, Category.parent_id).where(
                Category.parent_id.in_(cat_ids), Category.is_active.is_(True)
            )
        ).all()
        family_map: dict[UUID, set[UUID]] = {cid: {cid} for cid in cat_ids}
        for child_id, parent_id in child_rows:
            if parent_id in family_map:
                family_map[parent_id].add(child_id)

        all_relevant_ids = {cid for ids in family_map.values() for cid in ids}
        count_rows = db.execute(
            select(Product.category_id, func.count(Product.id))
            .join(stock_sq, stock_sq.c.product_id == Product.id)
            .where(
                Product.category_id.in_(all_relevant_ids),
                Product.status == "active",
                Product.deleted_at.is_(None),
                or_(stock_sq.c.available_stock > 0, stock_sq.c.has_backorder.is_(True)),
            )
            .group_by(Product.category_id)
        ).all()
        raw_counts = {cid: int(cnt) for cid, cnt in count_rows}

        parent_slug_map = {
            c.id: c.slug
            for c in db.scalars(select(Category).where(Category.is_active.is_(True))).all()
        }

        summaries: list[CategorySummary] = []
        for cat, asset in rows:
            total_count = sum(raw_counts.get(fid, 0) for fid in family_map.get(cat.id, {cat.id}))
            summaries.append(
                CategorySummary(
                    id=cat.id,
                    name=cat.name,
                    slug=cat.slug,
                    description=cat.description,
                    image_url=asset.secure_url if asset is not None else None,
                    parent_slug=parent_slug_map.get(cat.parent_id) if cat.parent_id else None,
                    product_count=total_count,
                )
            )

        if slugs:
            order_idx = {s: i for i, s in enumerate(slugs)}
            summaries.sort(key=lambda item: order_idx.get(item.slug, 999))
        return summaries

    @staticmethod
    def list_featured_collections(db: Session, limit: int = 4) -> list[CollectionSummary]:
        now_expr = func.now()
        rows = db.execute(
            select(Collection, MediaAsset)
            .outerjoin(MediaAsset, MediaAsset.id == Collection.banner_asset_id)
            .where(
                Collection.is_active.is_(True),
                Collection.is_featured.is_(True),
                or_(Collection.starts_at.is_(None), Collection.starts_at <= now_expr),
                or_(Collection.ends_at.is_(None), Collection.ends_at >= now_expr),
            )
            .order_by(Collection.sort_order.asc(), Collection.created_at.desc())
            .limit(limit)
        ).all()
        if not rows:
            return []

        col_ids = [c.id for c, _ in rows]
        count_rows = db.execute(
            select(ProductCollection.collection_id, func.count(ProductCollection.product_id))
            .join(Product, Product.id == ProductCollection.product_id)
            .where(
                ProductCollection.collection_id.in_(col_ids),
                Product.status == "active",
                Product.deleted_at.is_(None),
            )
            .group_by(ProductCollection.collection_id)
        ).all()
        counts = {cid: int(cnt) for cid, cnt in count_rows}

        return [
            CollectionSummary(
                id=col.id,
                name=col.name,
                slug=col.slug,
                description=col.description,
                banner_url=asset.secure_url if asset is not None else None,
                is_featured=col.is_featured,
                product_count=counts.get(col.id, 0),
            )
            for col, asset in rows
        ]

    @staticmethod
    def get_collection_by_slug(db: Session, slug: str) -> CollectionSummary | None:
        row = db.execute(
            select(Collection, MediaAsset)
            .outerjoin(MediaAsset, MediaAsset.id == Collection.banner_asset_id)
            .where(Collection.slug == slug, Collection.is_active.is_(True))
        ).first()
        if row is None:
            return None
        col, asset = row
        count = db.scalar(
            select(func.count(ProductCollection.product_id))
            .join(Product, Product.id == ProductCollection.product_id)
            .where(
                ProductCollection.collection_id == col.id,
                Product.status == "active",
                Product.deleted_at.is_(None),
            )
        )
        return CollectionSummary(
            id=col.id,
            name=col.name,
            slug=col.slug,
            description=col.description,
            banner_url=asset.secure_url if asset is not None else None,
            is_featured=col.is_featured,
            product_count=int(count or 0),
        )

    @staticmethod
    def list_products_paginated(
        db: Session,
        *,
        category_slug: str | None = None,
        subcategory_slug: str | None = None,
        collection_slug: str | None = None,
        search_query: str | None = None,
        sizes: list[str] | None = None,
        colors: list[str] | None = None,
        product_types: list[str] | None = None,
        fits: list[str] | None = None,
        patterns: list[str] | None = None,
        availability: str = "in_stock",
        min_price_minor: int | None = None,
        max_price_minor: int | None = None,
        sort: str = "newest",
        page: int = 1,
        page_size: int = 12,
        include_out_of_stock: bool = False,
    ) -> tuple[
        list[ProductCardResponse],
        PaginationMeta,
        CategorySummary | None,
        CategorySummary | None,
        CollectionSummary | None,
        list[CategorySummary],
        CatalogFacets,
        AppliedCatalogFilters,
    ]:
        stock_sq = _active_product_stock_subquery()
        sales_sq = _sales_subquery()
        wish_sq = (
            select(
                WishlistItem.product_id.label("product_id"),
                func.count(WishlistItem.id).label("wish_count"),
            )
            .group_by(WishlistItem.product_id)
            .subquery()
        )
        view_sq = (
            select(
                RecentlyViewedProduct.product_id.label("product_id"),
                func.count(RecentlyViewedProduct.id).label("view_count"),
            )
            .group_by(RecentlyViewedProduct.product_id)
            .subquery()
        )
        rating_sq = (
            select(
                Review.product_id.label("product_id"),
                func.avg(Review.rating).label("avg_rating"),
                func.count(Review.id).label("review_count"),
            )
            .where(Review.status == "approved")
            .group_by(Review.product_id)
            .subquery()
        )

        norm_sizes = [s.strip().upper() for s in (sizes or []) if s.strip()]
        norm_colors = [c.strip().lower() for c in (colors or []) if c.strip()]
        norm_types = [t.strip().lower() for t in (product_types or []) if t.strip()]
        norm_fits = [f.strip() for f in (fits or []) if f.strip()]
        norm_patterns = [p.strip() for p in (patterns or []) if p.strip()]
        norm_availability = availability.strip().lower()
        if norm_availability not in {"in_stock", "out_of_stock", "all"}:
            norm_availability = "in_stock"
        if include_out_of_stock and norm_availability == "in_stock":
            norm_availability = "all"

        if (
            min_price_minor is not None
            and max_price_minor is not None
            and min_price_minor > max_price_minor
        ):
            raise AppError(
                code="invalid_price_range",
                message="Minimum price cannot be greater than maximum price.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        applied = AppliedCatalogFilters(
            category=category_slug,
            subcategory=subcategory_slug,
            sizes=norm_sizes,
            colors=norm_colors,
            product_types=norm_types,
            fits=norm_fits,
            patterns=norm_patterns,
            availability=norm_availability,
            min_price=min_price_minor // 100 if min_price_minor is not None else None,
            max_price=max_price_minor // 100 if max_price_minor is not None else None,
            sort_by=sort,
        )

        category_summary: CategorySummary | None = None
        active_subcategory: CategorySummary | None = None
        collection_summary: CollectionSummary | None = None
        subcategories: list[CategorySummary] = []
        facet_category_ids: list[UUID] | None = None

        parent_cat = aliased(Category)
        base = (
            select(Product.id, func.coalesce(sales_sq.c.total_sold, 0).label("total_sold"))
            .join(Category, Category.id == Product.category_id)
            .outerjoin(parent_cat, parent_cat.id == Category.parent_id)
            .outerjoin(stock_sq, stock_sq.c.product_id == Product.id)
            .outerjoin(sales_sq, sales_sq.c.product_id == Product.id)
            .outerjoin(wish_sq, wish_sq.c.product_id == Product.id)
            .outerjoin(view_sq, view_sq.c.product_id == Product.id)
            .outerjoin(rating_sq, rating_sq.c.product_id == Product.id)
            .where(
                Product.status == "active",
                Product.deleted_at.is_(None),
                Category.is_active.is_(True),
            )
        )

        if norm_availability == "in_stock":
            base = base.where(
                or_(
                    func.coalesce(stock_sq.c.available_stock, 0) > 0,
                    stock_sq.c.has_backorder.is_(True),
                )
            )
        elif norm_availability == "out_of_stock":
            base = base.where(
                func.coalesce(stock_sq.c.available_stock, 0) == 0,
                or_(
                    stock_sq.c.has_backorder.is_(None),
                    stock_sq.c.has_backorder.is_(False),
                ),
            )

        if category_slug:
            cat_row = db.execute(
                select(Category, MediaAsset)
                .outerjoin(MediaAsset, MediaAsset.id == Category.image_asset_id)
                .where(Category.slug == category_slug, Category.is_active.is_(True))
            ).first()
            if cat_row is None:
                empty_meta = PaginationMeta(
                    page=page, page_size=page_size, total_items=0, total_pages=0
                )
                return [], empty_meta, None, None, None, [], CatalogFacets(), applied
            cat, cat_asset = cat_row
            child_cats = list(
                db.scalars(
                    select(Category)
                    .where(Category.parent_id == cat.id, Category.is_active.is_(True))
                    .order_by(Category.sort_order.asc(), Category.name.asc())
                ).all()
            )
            cat_ids = [cat.id, *[c.id for c in child_cats]]
            facet_category_ids = cat_ids
            if child_cats:
                subcategories = CatalogRepository.list_categories_by_slugs(
                    db, slugs=[c.slug for c in child_cats]
                )
            total_parent_count = int(
                db.scalar(
                    select(func.count(Product.id))
                    .join(stock_sq, stock_sq.c.product_id == Product.id)
                    .where(
                        Product.category_id.in_(cat_ids),
                        Product.status == "active",
                        Product.deleted_at.is_(None),
                        or_(stock_sq.c.available_stock > 0, stock_sq.c.has_backorder.is_(True)),
                    )
                )
                or 0
            )
            category_summary = CategorySummary(
                id=cat.id,
                name=cat.name,
                slug=cat.slug,
                description=cat.description,
                image_url=cat_asset.secure_url if cat_asset else None,
                product_count=total_parent_count,
                seo_title=cat.seo_title,
                seo_description=cat.seo_description,
            )

            # Strict validation: subcategory must be an active child of the selected category
            if subcategory_slug and subcategory_slug.lower() != "all":
                matched_sub = next(
                    (c for c in child_cats if c.slug == subcategory_slug.strip().lower()),
                    None,
                )
                if matched_sub is None:
                    raise AppError(
                        code="invalid_subcategory",
                        message=(
                            f"Subcategory '{subcategory_slug}' does not belong to "
                            f"category '{category_slug}'."
                        ),
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
                active_subcategory = next(
                    (s for s in subcategories if s.slug == matched_sub.slug), None
                )
                base = base.where(Product.category_id == matched_sub.id)
                facet_category_ids = [matched_sub.id]
            else:
                base = base.where(Product.category_id.in_(cat_ids))
        elif subcategory_slug and subcategory_slug.lower() != "all":
            sub_cat = db.scalar(
                select(Category).where(
                    Category.slug == subcategory_slug.strip().lower(),
                    Category.is_active.is_(True),
                )
            )
            if sub_cat is None:
                empty_meta = PaginationMeta(
                    page=page, page_size=page_size, total_items=0, total_pages=0
                )
                return [], empty_meta, None, None, None, [], CatalogFacets(), applied
            base = base.where(Product.category_id == sub_cat.id)
            facet_category_ids = [sub_cat.id]
            sub_list = CatalogRepository.list_categories_by_slugs(db, slugs=[sub_cat.slug])
            active_subcategory = sub_list[0] if sub_list else None

        if collection_slug:
            if collection_slug == "new-arrivals":
                base = base.where(Product.is_new_arrival.is_(True))
                collection_summary = CollectionSummary(
                    id=UUID(int=1),
                    name="New Arrivals",
                    slug="new-arrivals",
                    description="The latest monochrome silhouettes added to MIDKNIGHT CIPHER.",
                )
            elif collection_slug == "featured":
                base = base.where(Product.is_featured.is_(True))
                collection_summary = CollectionSummary(
                    id=UUID(int=2),
                    name="Featured Products",
                    slug="featured",
                    description="Admin-curated essentials defining the current season.",
                )
            elif collection_slug == "best-sellers":
                base = base.where(func.coalesce(sales_sq.c.total_sold, 0) > 0)
                sort = "best_selling" if sort == "newest" else sort
                collection_summary = CollectionSummary(
                    id=UUID(int=3),
                    name="Best Sellers",
                    slug="best-sellers",
                    description="Most-requested silhouettes based on verified customer orders.",
                )
            elif collection_slug == "trending":
                tag_sub = (
                    select(ProductTag.product_id)
                    .join(Tag, Tag.id == ProductTag.tag_id)
                    .where(Tag.slug == "trending")
                )
                base = base.where(
                    or_(
                        Product.id.in_(tag_sub),
                        func.coalesce(sales_sq.c.total_sold, 0) > 0,
                        Product.is_featured.is_(True),
                    )
                )
                collection_summary = CollectionSummary(
                    id=UUID(int=4),
                    name="Trending Now",
                    slug="trending",
                    description="High-interest garments moving fastest this season.",
                )
            elif collection_slug == "all":
                collection_summary = CollectionSummary(
                    id=UUID(int=5),
                    name="All Essentials",
                    slug="all",
                    description="Explore every active garment across T-shirts, shirts, and jeans.",
                )
            else:
                col_summary = CatalogRepository.get_collection_by_slug(db, collection_slug)
                if col_summary is None:
                    empty_meta = PaginationMeta(
                        page=page, page_size=page_size, total_items=0, total_pages=0
                    )
                    return (
                        [],
                        empty_meta,
                        category_summary,
                        active_subcategory,
                        None,
                        subcategories,
                        CatalogFacets(),
                        applied,
                    )
                base = base.join(
                    ProductCollection, ProductCollection.product_id == Product.id
                ).where(ProductCollection.collection_id == col_summary.id)
                collection_summary = col_summary

        # Compute facets scoped to category/subcategory so filter options remain discoverable
        facets = CatalogRepository.compute_facets_for_category_ids(db, facet_category_ids)

        if search_query:
            q_clean = search_query.strip()
            pattern = f"%{q_clean}%"
            tag_match = (
                select(ProductTag.product_id)
                .join(Tag, Tag.id == ProductTag.tag_id)
                .where(or_(Tag.name.ilike(pattern), Tag.slug.ilike(pattern)))
            )
            sku_match = select(ProductVariant.product_id).where(
                ProductVariant.is_active.is_(True),
                ProductVariant.sku.ilike(pattern),
            )
            base = base.where(
                or_(
                    Product.name.ilike(pattern),
                    Product.short_description.ilike(pattern),
                    Product.description.ilike(pattern),
                    Category.name.ilike(pattern),
                    Category.slug.ilike(pattern),
                    parent_cat.name.ilike(pattern),
                    parent_cat.slug.ilike(pattern),
                    Product.sku_prefix.ilike(pattern),
                    Product.id.in_(sku_match),
                    Product.id.in_(tag_match),
                )
            )

        if min_price_minor is not None:
            base = base.where(Product.base_price_minor >= min_price_minor)
        if max_price_minor is not None:
            base = base.where(Product.base_price_minor <= max_price_minor)

        avail_expr = _available_stock_expr()
        if norm_sizes:
            size_sub = (
                select(ProductVariant.product_id)
                .join(Size, Size.id == ProductVariant.size_id)
                .join(Inventory, Inventory.variant_id == ProductVariant.id)
                .where(
                    ProductVariant.is_active.is_(True),
                    Size.code.in_(norm_sizes),
                    or_(avail_expr > 0, Inventory.allow_backorder.is_(True)),
                )
            )
            base = base.where(Product.id.in_(size_sub))

        if norm_colors:
            color_sub = (
                select(ProductVariant.product_id)
                .join(Color, Color.id == ProductVariant.color_id)
                .join(Inventory, Inventory.variant_id == ProductVariant.id)
                .where(
                    ProductVariant.is_active.is_(True),
                    Color.slug.in_(norm_colors),
                    or_(avail_expr > 0, Inventory.allow_backorder.is_(True)),
                )
            )
            base = base.where(Product.id.in_(color_sub))

        if norm_types:
            type_sub = (
                select(ProductTag.product_id)
                .join(Tag, Tag.id == ProductTag.tag_id)
                .where(Tag.slug.in_(norm_types))
            )
            base = base.where(Product.id.in_(type_sub))

        if norm_fits:
            base = base.where(func.lower(Product.fit_type).in_([f.lower() for f in norm_fits]))

        if norm_patterns:
            base = base.where(
                func.lower(Product.attributes_json["pattern"].astext).in_(
                    [p.lower() for p in norm_patterns]
                )
            )

        count_stmt = select(func.count()).select_from(base.subquery())
        total_items = int(db.scalar(count_stmt) or 0)
        total_pages = ceil(total_items / page_size) if total_items > 0 else 0

        if sort == "price_asc":
            base = base.order_by(asc(Product.base_price_minor), desc(Product.published_at))
        elif sort == "price_desc":
            base = base.order_by(desc(Product.base_price_minor), desc(Product.published_at))
        elif sort == "best_selling":
            base = base.order_by(
                desc(func.coalesce(sales_sq.c.total_sold, 0)),
                desc(Product.published_at).nulls_last(),
            )
        elif sort == "popularity":
            popularity_score = (
                func.coalesce(sales_sq.c.total_sold, 0) * 5
                + func.coalesce(wish_sq.c.wish_count, 0) * 3
                + func.coalesce(view_sq.c.view_count, 0)
            )
            base = base.order_by(
                desc(popularity_score),
                desc(Product.is_featured),
                desc(Product.published_at).nulls_last(),
            )
        elif sort == "rating":
            base = base.order_by(
                desc(func.coalesce(rating_sq.c.avg_rating, 0)),
                desc(func.coalesce(rating_sq.c.review_count, 0)),
                desc(Product.published_at).nulls_last(),
            )
        elif sort == "featured":
            base = base.order_by(
                desc(Product.is_featured),
                desc(Product.published_at).nulls_last(),
                desc(Product.created_at),
            )
        else:
            base = base.order_by(desc(Product.published_at).nulls_last(), desc(Product.created_at))

        rows = db.execute(base.offset((page - 1) * page_size).limit(page_size)).all()
        ids = [r[0] for r in rows]
        sold_map = {r[0]: int(r[1]) for r in rows}
        items = CatalogRepository.build_product_cards(db, ids, sold_map=sold_map)

        meta = PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
        )
        return (
            items,
            meta,
            category_summary,
            active_subcategory,
            collection_summary,
            subcategories,
            facets,
            applied,
        )

    @staticmethod
    def get_product_reviews(
        db: Session, product_id: UUID, viewer_user_id: UUID | None = None
    ) -> ProductReviewsResponse:
        status_filter = Review.status == "approved"
        if viewer_user_id is not None:
            status_filter = or_(Review.status == "approved", Review.user_id == viewer_user_id)

        rows = db.execute(
            select(Review, User.first_name, User.last_name)
            .join(User, User.id == Review.user_id)
            .where(Review.product_id == product_id, status_filter)
            .order_by(Review.created_at.desc())
        ).all()

        approved_ratings: list[int] = []
        counts = {"5": 0, "4": 0, "3": 0, "2": 0, "1": 0}
        items: list[ProductReviewItem] = []
        for rev, first_name, last_name in rows:
            author = f"{first_name} {last_name[:1] + '.' if last_name else ''}".strip()
            if rev.status == "approved":
                approved_ratings.append(rev.rating)
                counts[str(rev.rating)] = counts.get(str(rev.rating), 0) + 1
            items.append(
                ProductReviewItem(
                    id=rev.id,
                    author_name=author or "Verified Customer",
                    rating=rev.rating,
                    title=rev.title,
                    body=rev.body,
                    is_verified_purchase=rev.is_verified_purchase,
                    status=rev.status,
                    created_at=rev.created_at,
                )
            )
        avg = round(sum(approved_ratings) / len(approved_ratings), 1) if approved_ratings else 0.0
        return ProductReviewsResponse(
            summary=ProductReviewSummary(
                average_rating=avg,
                total_reviews=len(approved_ratings),
                rating_counts=counts,
            ),
            items=items,
        )

    @staticmethod
    def get_product_detail_by_slug(
        db: Session, slug: str, viewer_user_id: UUID | None = None
    ) -> ProductDetailResponse | None:
        row = db.execute(
            select(Product, Category)
            .join(Category, Category.id == Product.category_id)
            .where(
                Product.slug == slug,
                Product.status == "active",
                Product.deleted_at.is_(None),
            )
        ).first()
        if row is None:
            return None
        product, category = row

        parent_category: CategorySummary | None = None
        if category.parent_id is not None:
            parent_row = db.scalar(
                select(Category).where(
                    Category.id == category.parent_id, Category.is_active.is_(True)
                )
            )
            if parent_row is not None:
                parent_category = CategorySummary(
                    id=parent_row.id,
                    name=parent_row.name,
                    slug=parent_row.slug,
                    description=parent_row.description,
                )

        img_rows = db.execute(
            select(ProductImage, MediaAsset, Color.slug)
            .join(MediaAsset, MediaAsset.id == ProductImage.media_asset_id)
            .outerjoin(Color, Color.id == ProductImage.color_id)
            .where(ProductImage.product_id == product.id)
            .order_by(ProductImage.is_primary.desc(), ProductImage.sort_order.asc())
        ).all()
        images = [
            MediaAssetSummary(
                id=asset.id,
                product_image_id=pi.id,
                url=asset.url,
                secure_url=asset.secure_url,
                alt_text=pi.alt_text or asset.alt_text or product.name,
                width=asset.width,
                height=asset.height,
                color_id=pi.color_id,
                color_slug=color_slug,
                is_primary=pi.is_primary,
                sort_order=pi.sort_order,
            )
            for pi, asset, color_slug in img_rows
        ]

        variant_rows = db.execute(
            select(ProductVariant, Size, Color, Inventory)
            .join(Size, Size.id == ProductVariant.size_id)
            .join(Color, Color.id == ProductVariant.color_id)
            .outerjoin(Inventory, Inventory.variant_id == ProductVariant.id)
            .where(
                ProductVariant.product_id == product.id,
                ProductVariant.is_active.is_(True),
            )
            .order_by(Color.sort_order.asc(), Size.sort_order.asc())
        ).all()

        variants: list[ProductVariantResponse] = []
        total_avail = 0
        for variant, size, color, inv in variant_rows:
            avail = max(0, inv.quantity_on_hand - inv.quantity_reserved) if inv else 0
            threshold = inv.low_stock_threshold if inv else 5
            allow_backorder = inv.allow_backorder if inv else False
            total_avail += avail
            variants.append(
                ProductVariantResponse(
                    id=variant.id,
                    sku=variant.sku,
                    size=SizeSummary(
                        id=size.id,
                        code=size.code,
                        name=size.name,
                        size_group=size.size_group,
                    ),
                    color=ColorSummary(
                        id=color.id,
                        name=color.name,
                        slug=color.slug,
                        hex_code=color.hex_code,
                    ),
                    price_minor=(
                        variant.price_override_minor
                        if variant.price_override_minor is not None
                        else product.base_price_minor
                    ),
                    compare_at_price_minor=(
                        variant.compare_at_price_minor
                        if variant.compare_at_price_minor is not None
                        else product.compare_at_price_minor
                    ),
                    available_stock=avail,
                    in_stock=avail > 0 or allow_backorder,
                    low_stock=0 < avail <= threshold,
                    allow_backorder=allow_backorder,
                )
            )

        tags = list(
            db.scalars(
                select(Tag.name)
                .join(ProductTag, ProductTag.tag_id == Tag.id)
                .where(ProductTag.product_id == product.id)
                .order_by(Tag.name.asc())
            ).all()
        )

        # Related products from same category OR parent category family
        related_cat_ids = [product.category_id]
        if category.parent_id is not None:
            siblings = list(
                db.scalars(
                    select(Category.id).where(
                        Category.parent_id == category.parent_id,
                        Category.is_active.is_(True),
                    )
                ).all()
            )
            related_cat_ids = list({*related_cat_ids, *siblings})

        stock_sq = _active_product_stock_subquery()
        related_ids = list(
            db.scalars(
                select(Product.id)
                .join(stock_sq, stock_sq.c.product_id == Product.id)
                .where(
                    Product.category_id.in_(related_cat_ids),
                    Product.id != product.id,
                    Product.status == "active",
                    Product.deleted_at.is_(None),
                    or_(stock_sq.c.available_stock > 0, stock_sq.c.has_backorder.is_(True)),
                )
                .order_by(Product.published_at.desc().nulls_last())
                .limit(4)
            ).all()
        )
        related = CatalogRepository.build_product_cards(db, related_ids)

        discount_pct: int | None = None
        if (
            product.compare_at_price_minor
            and product.compare_at_price_minor > product.base_price_minor
        ):
            discount_pct = round(
                (product.compare_at_price_minor - product.base_price_minor)
                / product.compare_at_price_minor
                * 100
            )

        reviews_payload = CatalogRepository.get_product_reviews(
            db, product.id, viewer_user_id=viewer_user_id
        )

        return ProductDetailResponse(
            id=product.id,
            name=product.name,
            slug=product.slug,
            sku_prefix=product.sku_prefix,
            short_description=product.short_description,
            description=product.description,
            fabric_composition=product.fabric_composition,
            care_instructions=product.care_instructions,
            fit_type=product.fit_type,
            model_info=product.model_info,
            specifications=dict(product.attributes_json or {}),
            category=CategorySummary(
                id=category.id,
                name=category.name,
                slug=category.slug,
                description=category.description,
                parent_slug=parent_category.slug if parent_category else None,
            ),
            parent_category=parent_category,
            currency=product.currency,
            base_price_minor=product.base_price_minor,
            compare_at_price_minor=product.compare_at_price_minor,
            discount_percent=discount_pct,
            is_featured=product.is_featured,
            is_new_arrival=product.is_new_arrival,
            available_stock=total_avail,
            images=images,
            variants=variants,
            tags=tags,
            review_summary=reviews_payload.summary,
            reviews=reviews_payload.items,
            related_products=related,
            seo_title=product.seo_title,
            seo_description=product.seo_description,
        )

    @staticmethod
    def search_suggestions(db: Session, *, query: str, limit: int = 6) -> SearchSuggestionsResponse:
        q_clean = query.strip()
        popular_terms = [
            "Oversized Tee",
            "Oxford Shirt",
            "Raw Selvedge",
            "V-Neck",
            "Black Jeans",
            "Linen Shirt",
        ]
        if not q_clean:
            return SearchSuggestionsResponse(
                query="",
                products=[],
                categories=[],
                popular_terms=popular_terms,
            )

        pattern = f"%{q_clean}%"
        parent_cat = aliased(Category)
        sku_match = select(ProductVariant.product_id).where(
            ProductVariant.is_active.is_(True),
            ProductVariant.sku.ilike(pattern),
        )
        prod_rows = db.execute(
            select(Product, Category)
            .join(Category, Category.id == Product.category_id)
            .outerjoin(parent_cat, parent_cat.id == Category.parent_id)
            .where(
                Product.status == "active",
                Product.deleted_at.is_(None),
                Category.is_active.is_(True),
                or_(
                    Product.name.ilike(pattern),
                    Product.sku_prefix.ilike(pattern),
                    Product.short_description.ilike(pattern),
                    Category.name.ilike(pattern),
                    parent_cat.name.ilike(pattern),
                    Product.id.in_(sku_match),
                ),
            )
            .order_by(
                desc(Product.name.ilike(f"{q_clean}%")),
                desc(Product.is_featured),
                desc(Product.published_at).nulls_last(),
            )
            .limit(limit)
        ).all()

        prod_ids = [p.id for p, _ in prod_rows]
        primary_imgs: dict[UUID, str] = {}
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
                primary_imgs.setdefault(pid, url)

        cat_rows = db.execute(
            select(Category, parent_cat.slug)
            .outerjoin(parent_cat, parent_cat.id == Category.parent_id)
            .where(
                Category.is_active.is_(True),
                or_(Category.name.ilike(pattern), Category.slug.ilike(pattern)),
            )
            .order_by(Category.parent_id.is_not(None), Category.sort_order.asc())
            .limit(5)
        ).all()

        return SearchSuggestionsResponse(
            query=q_clean,
            products=[
                SearchSuggestionProduct(
                    id=p.id,
                    name=p.name,
                    slug=p.slug,
                    category_name=c.name,
                    sku_prefix=p.sku_prefix,
                    price_minor=p.base_price_minor,
                    currency=p.currency,
                    image_url=primary_imgs.get(p.id),
                )
                for p, c in prod_rows
            ],
            categories=[
                SearchSuggestionCategory(
                    id=c.id,
                    name=c.name,
                    slug=c.slug,
                    parent_slug=pslug,
                )
                for c, pslug in cat_rows
            ],
            popular_terms=popular_terms,
        )

    @staticmethod
    def record_recent_search(
        db: Session,
        *,
        query: str,
        user_id: UUID | None,
        visitor_token: str | None,
    ) -> None:
        cleaned = " ".join(query.strip().split())
        if not cleaned or (user_id is None and not visitor_token):
            return
        normalized = cleaned.lower()[:120]
        cleaned = cleaned[:120]
        now = datetime.now(UTC)

        owner_filter = (
            RecentSearch.user_id == user_id
            if user_id is not None
            else RecentSearch.visitor_token == visitor_token
        )
        existing = db.scalar(
            select(RecentSearch).where(
                owner_filter,
                RecentSearch.normalized_query == normalized,
            )
        )
        if existing is not None:
            existing.query = cleaned
            existing.searched_at = now
            db.flush()
            return

        db.add(
            RecentSearch(
                user_id=user_id,
                visitor_token=None if user_id is not None else visitor_token,
                query=cleaned,
                normalized_query=normalized,
                searched_at=now,
            )
        )
        db.flush()

    @staticmethod
    def list_recent_searches(
        db: Session,
        *,
        user_id: UUID | None,
        visitor_token: str | None,
        limit: int = 8,
    ) -> list[RecentSearchItem]:
        if user_id is None and not visitor_token:
            return []
        owner_filter = (
            RecentSearch.user_id == user_id
            if user_id is not None
            else RecentSearch.visitor_token == visitor_token
        )
        rows = db.scalars(
            select(RecentSearch)
            .where(owner_filter)
            .order_by(RecentSearch.searched_at.desc())
            .limit(limit)
        ).all()
        return [RecentSearchItem(id=r.id, query=r.query, searched_at=r.searched_at) for r in rows]

    @staticmethod
    def clear_recent_searches(
        db: Session,
        *,
        user_id: UUID | None,
        visitor_token: str | None,
        query: str | None = None,
    ) -> None:
        if user_id is None and not visitor_token:
            return
        owner_filter = (
            RecentSearch.user_id == user_id
            if user_id is not None
            else RecentSearch.visitor_token == visitor_token
        )
        stmt = select(RecentSearch).where(owner_filter)
        if query:
            stmt = stmt.where(RecentSearch.normalized_query == query.strip().lower())
        for row in db.scalars(stmt).all():
            db.delete(row)
        db.flush()
