"""Business logic for admin product, variant, media upload, taxonomy, and review management."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.integrations.cloudinary_client import CloudinaryClient
from app.models.catalog import (
    Category,
    Color,
    Inventory,
    Product,
    ProductImage,
    ProductVariant,
    Size,
    Tag,
)
from app.models.inventory import InventoryMovement
from app.models.media import MediaAsset
from app.models.orders import Order, OrderItem
from app.models.returns_reviews import Review
from app.repositories.admin_catalog_repository import AdminCatalogRepository
from app.repositories.catalog_repository import CatalogRepository
from app.schemas.admin_catalog import (
    AdminCategoryCreateRequest,
    AdminCategoryResponse,
    AdminCategoryUpdateRequest,
    AdminColorCreateRequest,
    AdminColorResponse,
    AdminProductCreateRequest,
    AdminProductDetailResponse,
    AdminProductImageUpdateRequest,
    AdminProductListResponse,
    AdminProductUpdateRequest,
    AdminReviewModerateRequest,
    AdminSizeCreateRequest,
    AdminSizeResponse,
    AdminTagCreateRequest,
    AdminTagResponse,
    AdminVariantCreateRequest,
    AdminVariantUpdateRequest,
)
from app.schemas.storefront import ProductReviewCreateRequest, ProductReviewsResponse


class AdminCatalogService:
    def __init__(self, settings: Settings, cloudinary: CloudinaryClient | None = None) -> None:
        self._settings = settings
        self._cloudinary = cloudinary or CloudinaryClient(settings)

    def media_status(self) -> dict[str, object]:
        return {
            "provider": "cloudinary",
            "configured": self._cloudinary.is_configured,
            "folder": self._settings.cloudinary_upload_folder,
        }

    def list_products(
        self,
        db: Session,
        *,
        search: str | None = None,
        status_filter: str | None = None,
        category_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> AdminProductListResponse:
        return AdminCatalogRepository.list_products(
            db,
            search=search,
            status_filter=status_filter,
            category_id=category_id,
            page=page,
            page_size=page_size,
        )

    def get_product(self, db: Session, product_id: UUID) -> AdminProductDetailResponse:
        detail = AdminCatalogRepository.get_product_detail(db, product_id)
        if detail is None:
            raise AppError(
                code="product_not_found",
                message="Product not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return detail

    def create_product(
        self, db: Session, payload: AdminProductCreateRequest, *, actor_id: UUID
    ) -> AdminProductDetailResponse:
        if (
            payload.compare_at_price_minor is not None
            and payload.compare_at_price_minor < payload.base_price_minor
        ):
            raise AppError(
                code="invalid_compare_price",
                message=(
                    "Original (compare-at) price must be greater than or equal to current price."
                ),
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        cat = db.scalar(select(Category).where(Category.id == payload.category_id))
        if cat is None:
            raise AppError(
                code="category_not_found",
                message="Selected category does not exist.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if db.scalar(select(Product.id).where(Product.slug == payload.slug)) is not None:
            raise AppError(
                code="slug_already_exists",
                message=f"A product with slug '{payload.slug}' already exists.",
                status_code=status.HTTP_409_CONFLICT,
            )

        now = datetime.now(UTC)
        product = Product(
            department_id=payload.department_id or cat.department_id,
            category_id=payload.category_id,
            name=payload.name.strip(),
            slug=payload.slug,
            sku_prefix=payload.sku_prefix.strip() if payload.sku_prefix else None,
            short_description=payload.short_description,
            description=payload.description,
            fabric_composition=payload.fabric_composition,
            care_instructions=payload.care_instructions,
            fit_type=payload.fit_type,
            model_info=payload.model_info,
            currency=payload.currency,
            base_price_minor=payload.base_price_minor,
            compare_at_price_minor=payload.compare_at_price_minor,
            tax_rate_bps=payload.tax_rate_bps,
            status=payload.status,
            is_featured=payload.is_featured,
            is_new_arrival=payload.is_new_arrival,
            attributes_json=payload.attributes_json,
            seo_title=payload.seo_title,
            seo_description=payload.seo_description,
            published_at=now if payload.status == "active" else None,
        )
        db.add(product)
        db.flush()

        if payload.tag_ids:
            AdminCatalogRepository.sync_tags(db, product.id, payload.tag_ids)
        if payload.collection_ids:
            AdminCatalogRepository.sync_collections(db, product.id, payload.collection_ids)

        AdminCatalogRepository.log_admin_action(
            db,
            actor_id=actor_id,
            action="product.created",
            entity_type="product",
            entity_id=product.id,
            changes={"name": product.name, "slug": product.slug, "status": product.status},
        )
        db.commit()
        return self.get_product(db, product.id)

    def update_product(
        self,
        db: Session,
        product_id: UUID,
        payload: AdminProductUpdateRequest,
        *,
        actor_id: UUID,
    ) -> AdminProductDetailResponse:
        product = db.scalar(select(Product).where(Product.id == product_id))
        if product is None:
            raise AppError(
                code="product_not_found",
                message="Product not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        next_base = (
            payload.base_price_minor
            if payload.base_price_minor is not None
            else product.base_price_minor
        )
        if payload.clear_compare_at_price:
            next_compare = None
        elif payload.compare_at_price_minor is not None:
            next_compare = payload.compare_at_price_minor
        else:
            next_compare = product.compare_at_price_minor

        if next_compare is not None and next_compare < next_base:
            raise AppError(
                code="invalid_compare_price",
                message=(
                    "Original (compare-at) price must be greater than or equal to current price."
                ),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if payload.slug is not None and payload.slug != product.slug:
            dup = db.scalar(
                select(Product.id).where(Product.slug == payload.slug, Product.id != product.id)
            )
            if dup is not None:
                raise AppError(
                    code="slug_already_exists",
                    message=f"Slug '{payload.slug}' is already in use.",
                    status_code=status.HTTP_409_CONFLICT,
                )
            product.slug = payload.slug

        if payload.category_id is not None:
            if db.scalar(select(Category.id).where(Category.id == payload.category_id)) is None:
                raise AppError(
                    code="category_not_found",
                    message="Selected category does not exist.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            product.category_id = payload.category_id

        for field in (
            "name",
            "sku_prefix",
            "short_description",
            "description",
            "fabric_composition",
            "care_instructions",
            "fit_type",
            "model_info",
            "tax_rate_bps",
            "is_featured",
            "is_new_arrival",
            "attributes_json",
            "seo_title",
            "seo_description",
        ):
            val = getattr(payload, field)
            if val is not None:
                setattr(product, field, val)

        product.base_price_minor = next_base
        product.compare_at_price_minor = next_compare

        if payload.status is not None:
            product.status = payload.status
            if payload.status == "active":
                product.deleted_at = None
                if product.published_at is None:
                    product.published_at = datetime.now(UTC)
            elif payload.status == "archived":
                product.deleted_at = datetime.now(UTC)

        if payload.tag_ids is not None:
            AdminCatalogRepository.sync_tags(db, product.id, payload.tag_ids)
        if payload.collection_ids is not None:
            AdminCatalogRepository.sync_collections(db, product.id, payload.collection_ids)

        AdminCatalogRepository.log_admin_action(
            db,
            actor_id=actor_id,
            action="product.updated",
            entity_type="product",
            entity_id=product.id,
            changes={"status": product.status, "base_price_minor": product.base_price_minor},
        )
        db.commit()
        return self.get_product(db, product.id)

    def archive_product(self, db: Session, product_id: UUID, *, actor_id: UUID) -> dict[str, str]:
        """Soft-archive product so historical order_items remain completely intact."""
        product = db.scalar(select(Product).where(Product.id == product_id))
        if product is None:
            raise AppError(
                code="product_not_found",
                message="Product not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        product.status = "archived"
        product.deleted_at = datetime.now(UTC)
        AdminCatalogRepository.log_admin_action(
            db,
            actor_id=actor_id,
            action="product.archived",
            entity_type="product",
            entity_id=product.id,
            changes={"name": product.name, "preserved_orders": True},
        )
        db.commit()
        return {
            "id": str(product.id),
            "status": "archived",
            "message": "Product archived safely. Historical order records were preserved.",
        }

    # --- Variants ---
    def create_variant(
        self,
        db: Session,
        product_id: UUID,
        payload: AdminVariantCreateRequest,
        *,
        actor_id: UUID,
    ) -> AdminProductDetailResponse:
        product = db.scalar(select(Product).where(Product.id == product_id))
        if product is None:
            raise AppError(
                code="product_not_found",
                message="Product not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if db.scalar(select(ProductVariant.id).where(ProductVariant.sku == payload.sku)):
            raise AppError(
                code="sku_already_exists",
                message=f"Variant SKU '{payload.sku}' already exists.",
                status_code=status.HTTP_409_CONFLICT,
            )
        if db.scalar(select(Size.id).where(Size.id == payload.size_id)) is None:
            raise AppError(
                code="size_not_found",
                message="Selected size not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if db.scalar(select(Color.id).where(Color.id == payload.color_id)) is None:
            raise AppError(
                code="color_not_found",
                message="Selected color not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        variant = ProductVariant(
            product_id=product_id,
            size_id=payload.size_id,
            color_id=payload.color_id,
            sku=payload.sku,
            price_override_minor=payload.price_override_minor,
            compare_at_price_minor=payload.compare_at_price_minor,
            weight_grams=payload.weight_grams,
            is_active=payload.is_active,
        )
        db.add(variant)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise AppError(
                code="variant_duplicate",
                message="A variant with this size and color already exists for this product.",
                status_code=status.HTTP_409_CONFLICT,
            ) from None

        db.add(
            Inventory(
                variant_id=variant.id,
                quantity_on_hand=payload.quantity_on_hand,
                quantity_reserved=0,
                low_stock_threshold=payload.low_stock_threshold,
                allow_backorder=payload.allow_backorder,
            )
        )
        if payload.quantity_on_hand > 0:
            db.add(
                InventoryMovement(
                    variant_id=variant.id,
                    movement_type="purchase",
                    quantity_delta=payload.quantity_on_hand,
                    quantity_before=0,
                    quantity_after=payload.quantity_on_hand,
                    reference_type="admin_variant_create",
                    reference_id=variant.id,
                    reason="Initial stock added via admin catalog",
                    performed_by=actor_id,
                )
            )
        db.commit()
        return self.get_product(db, product_id)

    def update_variant(
        self,
        db: Session,
        product_id: UUID,
        variant_id: UUID,
        payload: AdminVariantUpdateRequest,
        *,
        actor_id: UUID,
    ) -> AdminProductDetailResponse:
        variant = db.scalar(
            select(ProductVariant).where(
                ProductVariant.id == variant_id,
                ProductVariant.product_id == product_id,
            )
        )
        if variant is None:
            raise AppError(
                code="variant_not_found",
                message="Variant not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if payload.sku is not None and payload.sku != variant.sku:
            if db.scalar(
                select(ProductVariant.id).where(
                    ProductVariant.sku == payload.sku, ProductVariant.id != variant.id
                )
            ):
                raise AppError(
                    code="sku_already_exists",
                    message=f"SKU '{payload.sku}' is already in use.",
                    status_code=status.HTTP_409_CONFLICT,
                )
            variant.sku = payload.sku

        if payload.clear_price_override:
            variant.price_override_minor = None
        elif payload.price_override_minor is not None:
            variant.price_override_minor = payload.price_override_minor

        if payload.compare_at_price_minor is not None:
            variant.compare_at_price_minor = payload.compare_at_price_minor
        if payload.weight_grams is not None:
            variant.weight_grams = payload.weight_grams
        if payload.is_active is not None:
            variant.is_active = payload.is_active

        inv = db.scalar(select(Inventory).where(Inventory.variant_id == variant.id))
        if inv is None:
            inv = Inventory(variant_id=variant.id, quantity_on_hand=0, quantity_reserved=0)
            db.add(inv)
            db.flush()

        if payload.low_stock_threshold is not None:
            inv.low_stock_threshold = payload.low_stock_threshold
        if payload.allow_backorder is not None:
            inv.allow_backorder = payload.allow_backorder

        if (
            payload.quantity_on_hand is not None
            and payload.quantity_on_hand != inv.quantity_on_hand
        ):
            if payload.quantity_on_hand < inv.quantity_reserved:
                raise AppError(
                    code="stock_below_reserved",
                    message=(
                        f"Cannot reduce stock below currently reserved quantity "
                        f"({inv.quantity_reserved})."
                    ),
                    status_code=status.HTTP_409_CONFLICT,
                )
            before = inv.quantity_on_hand
            after = payload.quantity_on_hand
            inv.quantity_on_hand = after
            inv.version += 1
            db.add(
                InventoryMovement(
                    variant_id=variant.id,
                    movement_type="adjustment",
                    quantity_delta=after - before,
                    quantity_before=before,
                    quantity_after=after,
                    reference_type="admin_adjustment",
                    reference_id=variant.id,
                    reason=payload.stock_reason or "Admin manual stock update",
                    performed_by=actor_id,
                )
            )
        db.commit()
        return self.get_product(db, product_id)

    def delete_or_deactivate_variant(
        self,
        db: Session,
        product_id: UUID,
        variant_id: UUID,
        *,
        actor_id: UUID,
    ) -> AdminProductDetailResponse:
        variant = db.scalar(
            select(ProductVariant).where(
                ProductVariant.id == variant_id,
                ProductVariant.product_id == product_id,
            )
        )
        if variant is None:
            raise AppError(
                code="variant_not_found",
                message="Variant not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        ref_count = int(
            db.scalar(select(func.count(OrderItem.id)).where(OrderItem.variant_id == variant.id))
            or 0
        )
        mov_count = int(
            db.scalar(
                select(func.count(InventoryMovement.id)).where(
                    InventoryMovement.variant_id == variant.id
                )
            )
            or 0
        )
        if ref_count > 0 or mov_count > 0:
            variant.is_active = False
        else:
            db.delete(variant)

        AdminCatalogRepository.log_admin_action(
            db,
            actor_id=actor_id,
            action="variant.removed"
            if (ref_count == 0 and mov_count == 0)
            else "variant.deactivated",
            entity_type="product_variant",
            entity_id=variant.id,
        )
        db.commit()
        return self.get_product(db, product_id)

    # --- Images (Cloudinary upload) ---
    def upload_product_image(
        self,
        db: Session,
        *,
        product_id: UUID,
        content: bytes,
        filename: str,
        content_type: str | None,
        alt_text: str | None,
        color_id: UUID | None,
        is_primary: bool,
        actor_id: UUID,
    ) -> AdminProductDetailResponse:
        product = db.scalar(select(Product).where(Product.id == product_id))
        if product is None:
            raise AppError(
                code="product_not_found",
                message="Product not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        uploaded = self._cloudinary.upload_image(
            content=content,
            filename=filename,
            content_type=content_type,
            subfolder=f"products/{product.slug}",
        )
        asset = MediaAsset(
            public_id=uploaded.public_id,
            url=uploaded.url,
            secure_url=uploaded.secure_url,
            resource_type=uploaded.resource_type,
            file_format=uploaded.file_format,
            mime_type=content_type,
            width=uploaded.width,
            height=uploaded.height,
            bytes_size=uploaded.bytes_size,
            folder=uploaded.folder,
            alt_text=alt_text or product.name,
            uploaded_by=actor_id,
        )
        db.add(asset)
        db.flush()

        existing_count = int(
            db.scalar(
                select(func.count(ProductImage.id)).where(ProductImage.product_id == product_id)
            )
            or 0
        )
        make_primary = is_primary or existing_count == 0
        if make_primary:
            db.execute(
                update(ProductImage)
                .where(ProductImage.product_id == product_id)
                .values(is_primary=False)
            )

        db.add(
            ProductImage(
                product_id=product_id,
                color_id=color_id,
                media_asset_id=asset.id,
                alt_text=alt_text or product.name,
                is_primary=make_primary,
                sort_order=existing_count,
            )
        )
        db.commit()
        return self.get_product(db, product_id)

    def update_product_image(
        self,
        db: Session,
        product_id: UUID,
        image_id: UUID,
        payload: AdminProductImageUpdateRequest,
    ) -> AdminProductDetailResponse:
        img = db.scalar(
            select(ProductImage).where(
                ProductImage.id == image_id,
                ProductImage.product_id == product_id,
            )
        )
        if img is None:
            raise AppError(
                code="image_not_found",
                message="Product image not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if payload.alt_text is not None:
            img.alt_text = payload.alt_text
        if payload.clear_color:
            img.color_id = None
        elif payload.color_id is not None:
            img.color_id = payload.color_id
        if payload.sort_order is not None:
            img.sort_order = payload.sort_order
        if payload.is_primary is True:
            db.execute(
                update(ProductImage)
                .where(ProductImage.product_id == product_id, ProductImage.id != img.id)
                .values(is_primary=False)
            )
            img.is_primary = True
        elif payload.is_primary is False:
            img.is_primary = False
        db.commit()
        return self.get_product(db, product_id)

    def delete_product_image(
        self, db: Session, product_id: UUID, image_id: UUID
    ) -> AdminProductDetailResponse:
        img = db.scalar(
            select(ProductImage).where(
                ProductImage.id == image_id,
                ProductImage.product_id == product_id,
            )
        )
        if img is None:
            raise AppError(
                code="image_not_found",
                message="Product image not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        asset = db.scalar(select(MediaAsset).where(MediaAsset.id == img.media_asset_id))
        was_primary = img.is_primary
        db.delete(img)
        db.flush()

        if was_primary:
            next_img = db.scalar(
                select(ProductImage)
                .where(ProductImage.product_id == product_id)
                .order_by(ProductImage.sort_order.asc())
                .limit(1)
            )
            if next_img is not None:
                next_img.is_primary = True

        db.commit()
        if asset is not None:
            self._cloudinary.destroy_image(asset.public_id)
        return self.get_product(db, product_id)

    # --- Taxonomy ---
    def list_categories(self, db: Session) -> list[AdminCategoryResponse]:
        rows = db.scalars(
            select(Category).order_by(Category.parent_id.is_not(None), Category.sort_order.asc())
        ).all()
        return [AdminCategoryResponse.model_validate(r) for r in rows]

    def create_category(
        self, db: Session, payload: AdminCategoryCreateRequest
    ) -> AdminCategoryResponse:
        if db.scalar(select(Category.id).where(Category.slug == payload.slug)):
            raise AppError(
                code="slug_already_exists",
                message=f"Category slug '{payload.slug}' already exists.",
                status_code=status.HTTP_409_CONFLICT,
            )
        cat = Category(
            name=payload.name.strip(),
            slug=payload.slug,
            parent_id=payload.parent_id,
            description=payload.description,
            seo_title=payload.seo_title,
            seo_description=payload.seo_description,
            sort_order=payload.sort_order,
            is_active=payload.is_active,
        )
        db.add(cat)
        db.commit()
        db.refresh(cat)
        return AdminCategoryResponse.model_validate(cat)

    def update_category(
        self, db: Session, category_id: UUID, payload: AdminCategoryUpdateRequest
    ) -> AdminCategoryResponse:
        cat = db.scalar(select(Category).where(Category.id == category_id))
        if cat is None:
            raise AppError(
                code="category_not_found",
                message="Category not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        for field in (
            "name",
            "parent_id",
            "description",
            "seo_title",
            "seo_description",
            "sort_order",
            "is_active",
        ):
            val = getattr(payload, field)
            if val is not None:
                setattr(cat, field, val)
        db.commit()
        db.refresh(cat)
        return AdminCategoryResponse.model_validate(cat)

    def list_sizes(self, db: Session) -> list[AdminSizeResponse]:
        rows = db.scalars(select(Size).order_by(Size.sort_order.asc())).all()
        return [AdminSizeResponse.model_validate(r) for r in rows]

    def create_size(self, db: Session, payload: AdminSizeCreateRequest) -> AdminSizeResponse:
        if db.scalar(select(Size.id).where(Size.code == payload.code)):
            raise AppError(
                code="size_exists",
                message=f"Size '{payload.code}' already exists.",
                status_code=status.HTTP_409_CONFLICT,
            )
        size = Size(**payload.model_dump())
        db.add(size)
        db.commit()
        db.refresh(size)
        return AdminSizeResponse.model_validate(size)

    def list_colors(self, db: Session) -> list[AdminColorResponse]:
        rows = db.scalars(select(Color).order_by(Color.sort_order.asc())).all()
        return [AdminColorResponse.model_validate(r) for r in rows]

    def create_color(self, db: Session, payload: AdminColorCreateRequest) -> AdminColorResponse:
        if db.scalar(select(Color.id).where(Color.slug == payload.slug)):
            raise AppError(
                code="color_exists",
                message=f"Color '{payload.slug}' already exists.",
                status_code=status.HTTP_409_CONFLICT,
            )
        color = Color(**payload.model_dump())
        db.add(color)
        db.commit()
        db.refresh(color)
        return AdminColorResponse.model_validate(color)

    def list_tags(self, db: Session) -> list[AdminTagResponse]:
        rows = db.scalars(select(Tag).order_by(Tag.name.asc())).all()
        return [AdminTagResponse.model_validate(r) for r in rows]

    def create_tag(self, db: Session, payload: AdminTagCreateRequest) -> AdminTagResponse:
        if db.scalar(select(Tag.id).where(Tag.slug == payload.slug)):
            raise AppError(
                code="tag_exists",
                message=f"Tag '{payload.slug}' already exists.",
                status_code=status.HTTP_409_CONFLICT,
            )
        tag = Tag(**payload.model_dump())
        db.add(tag)
        db.commit()
        db.refresh(tag)
        return AdminTagResponse.model_validate(tag)

    # --- Reviews ---
    @staticmethod
    def submit_customer_review(
        db: Session,
        *,
        slug: str,
        user_id: UUID,
        payload: ProductReviewCreateRequest,
    ) -> ProductReviewsResponse:
        product = db.scalar(
            select(Product).where(
                Product.slug == slug,
                Product.status == "active",
                Product.deleted_at.is_(None),
            )
        )
        if product is None:
            raise AppError(
                code="product_not_found",
                message="Product not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        existing = db.scalar(
            select(Review).where(Review.product_id == product.id, Review.user_id == user_id)
        )
        if existing is not None:
            raise AppError(
                code="review_already_submitted",
                message="You have already submitted a review for this product.",
                status_code=status.HTTP_409_CONFLICT,
            )

        # Check if user actually purchased this product in a paid/confirmed order
        order_item_id = db.scalar(
            select(OrderItem.id)
            .join(Order, Order.id == OrderItem.order_id)
            .where(
                Order.user_id == user_id,
                OrderItem.product_id == product.id,
                Order.payment_status.in_(("paid", "partially_refunded")),
            )
            .limit(1)
        )
        review = Review(
            product_id=product.id,
            user_id=user_id,
            order_item_id=order_item_id,
            rating=payload.rating,
            title=payload.title,
            body=payload.body,
            is_verified_purchase=order_item_id is not None,
            status="pending",
        )
        db.add(review)
        db.commit()
        return CatalogRepository.get_product_reviews(db, product.id, viewer_user_id=user_id)

    @staticmethod
    def moderate_review(
        db: Session,
        *,
        review_id: UUID,
        payload: AdminReviewModerateRequest,
        actor_id: UUID,
    ) -> dict[str, str]:
        review = db.scalar(select(Review).where(Review.id == review_id))
        if review is None:
            raise AppError(
                code="review_not_found",
                message="Review not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        review.status = payload.status
        review.moderated_by = actor_id
        review.moderated_at = datetime.now(UTC)
        db.commit()
        return {"id": str(review.id), "status": review.status}
