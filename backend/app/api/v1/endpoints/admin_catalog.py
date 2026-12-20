"""Admin-protected REST endpoints for products, variants, Cloudinary media, and taxonomy."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status

from app.api.deps import AppSettings, DbSession, require_permissions
from app.models.auth import User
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
from app.services.admin_catalog_service import AdminCatalogService

router = APIRouter(prefix="/admin", tags=["admin-catalog"])

CatalogReader = Annotated[User, Depends(require_permissions("catalog.read"))]
CatalogWriter = Annotated[User, Depends(require_permissions("catalog.write"))]
MediaWriter = Annotated[User, Depends(require_permissions("media.write"))]
ReviewModerator = Annotated[User, Depends(require_permissions("reviews.moderate"))]


@router.get("/media/status", summary="Check Cloudinary configuration readiness")
def get_media_status(_: CatalogReader, settings: AppSettings) -> dict[str, object]:
    return AdminCatalogService(settings).media_status()


@router.get(
    "/products",
    response_model=AdminProductListResponse,
    summary="List all products (draft, active, archived) for admin management",
)
def admin_list_products(
    _: CatalogReader,
    db: DbSession,
    settings: AppSettings,
    search: str | None = Query(default=None, max_length=120),
    status_filter: str | None = Query(default=None, alias="status"),
    category_id: Annotated[UUID | None, Query()] = None,
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=100),
) -> AdminProductListResponse:
    return AdminCatalogService(settings).list_products(
        db,
        search=search,
        status_filter=status_filter,
        category_id=category_id,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/products",
    response_model=AdminProductDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new product",
)
def admin_create_product(
    payload: AdminProductCreateRequest,
    admin: CatalogWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminProductDetailResponse:
    return AdminCatalogService(settings).create_product(db, payload, actor_id=admin.id)


@router.get(
    "/products/{product_id}",
    response_model=AdminProductDetailResponse,
    summary="Get full admin product record with variants and images",
)
def admin_get_product(
    product_id: UUID,
    _: CatalogReader,
    db: DbSession,
    settings: AppSettings,
) -> AdminProductDetailResponse:
    return AdminCatalogService(settings).get_product(db, product_id)


@router.patch(
    "/products/{product_id}",
    response_model=AdminProductDetailResponse,
    summary="Update product details, prices, category, status, and SEO",
)
def admin_update_product(
    product_id: UUID,
    payload: AdminProductUpdateRequest,
    admin: CatalogWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminProductDetailResponse:
    return AdminCatalogService(settings).update_product(db, product_id, payload, actor_id=admin.id)


@router.delete(
    "/products/{product_id}",
    summary="Safely archive product without destroying historical orders",
)
def admin_archive_product(
    product_id: UUID,
    admin: CatalogWriter,
    db: DbSession,
    settings: AppSettings,
) -> dict[str, str]:
    return AdminCatalogService(settings).archive_product(db, product_id, actor_id=admin.id)


@router.post(
    "/products/{product_id}/variants",
    response_model=AdminProductDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add size/color variant and initial inventory",
)
def admin_create_variant(
    product_id: UUID,
    payload: AdminVariantCreateRequest,
    admin: CatalogWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminProductDetailResponse:
    return AdminCatalogService(settings).create_variant(db, product_id, payload, actor_id=admin.id)


@router.patch(
    "/products/{product_id}/variants/{variant_id}",
    response_model=AdminProductDetailResponse,
    summary="Update variant SKU, price override, active flag, or stock level",
)
def admin_update_variant(
    product_id: UUID,
    variant_id: UUID,
    payload: AdminVariantUpdateRequest,
    admin: CatalogWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminProductDetailResponse:
    return AdminCatalogService(settings).update_variant(
        db, product_id, variant_id, payload, actor_id=admin.id
    )


@router.delete(
    "/products/{product_id}/variants/{variant_id}",
    response_model=AdminProductDetailResponse,
    summary="Remove or deactivate variant safely preserving order history",
)
def admin_delete_variant(
    product_id: UUID,
    variant_id: UUID,
    admin: CatalogWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminProductDetailResponse:
    return AdminCatalogService(settings).delete_or_deactivate_variant(
        db, product_id, variant_id, actor_id=admin.id
    )


@router.post(
    "/products/{product_id}/images",
    response_model=AdminProductDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload product image to Cloudinary via backend",
)
async def admin_upload_product_image(
    product_id: UUID,
    admin: MediaWriter,
    db: DbSession,
    settings: AppSettings,
    file: Annotated[UploadFile, File()],
    alt_text: Annotated[str | None, Form()] = None,
    color_id: Annotated[UUID | None, Form()] = None,
    is_primary: Annotated[bool, Form()] = False,
) -> AdminProductDetailResponse:
    content = await file.read()
    return AdminCatalogService(settings).upload_product_image(
        db,
        product_id=product_id,
        content=content,
        filename=file.filename or "product.jpg",
        content_type=file.content_type,
        alt_text=alt_text,
        color_id=color_id,
        is_primary=is_primary,
        actor_id=admin.id,
    )


@router.patch(
    "/products/{product_id}/images/{image_id}",
    response_model=AdminProductDetailResponse,
    summary="Update image primary flag, color link, alt text, or sort order",
)
def admin_update_product_image(
    product_id: UUID,
    image_id: UUID,
    payload: AdminProductImageUpdateRequest,
    _: MediaWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminProductDetailResponse:
    return AdminCatalogService(settings).update_product_image(db, product_id, image_id, payload)


@router.delete(
    "/products/{product_id}/images/{image_id}",
    response_model=AdminProductDetailResponse,
    summary="Delete product image and clean up Cloudinary asset",
)
def admin_delete_product_image(
    product_id: UUID,
    image_id: UUID,
    _: MediaWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminProductDetailResponse:
    return AdminCatalogService(settings).delete_product_image(db, product_id, image_id)


# Taxonomy Management
@router.get("/categories", response_model=list[AdminCategoryResponse])
def admin_list_categories(
    _: CatalogReader, db: DbSession, settings: AppSettings
) -> list[AdminCategoryResponse]:
    return AdminCatalogService(settings).list_categories(db)


@router.post(
    "/categories",
    response_model=AdminCategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_category(
    payload: AdminCategoryCreateRequest,
    _: CatalogWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminCategoryResponse:
    return AdminCatalogService(settings).create_category(db, payload)


@router.patch("/categories/{category_id}", response_model=AdminCategoryResponse)
def admin_update_category(
    category_id: UUID,
    payload: AdminCategoryUpdateRequest,
    _: CatalogWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminCategoryResponse:
    return AdminCatalogService(settings).update_category(db, category_id, payload)


@router.get("/sizes", response_model=list[AdminSizeResponse])
def admin_list_sizes(
    _: CatalogReader, db: DbSession, settings: AppSettings
) -> list[AdminSizeResponse]:
    return AdminCatalogService(settings).list_sizes(db)


@router.post("/sizes", response_model=AdminSizeResponse, status_code=status.HTTP_201_CREATED)
def admin_create_size(
    payload: AdminSizeCreateRequest,
    _: CatalogWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminSizeResponse:
    return AdminCatalogService(settings).create_size(db, payload)


@router.get("/colors", response_model=list[AdminColorResponse])
def admin_list_colors(
    _: CatalogReader, db: DbSession, settings: AppSettings
) -> list[AdminColorResponse]:
    return AdminCatalogService(settings).list_colors(db)


@router.post("/colors", response_model=AdminColorResponse, status_code=status.HTTP_201_CREATED)
def admin_create_color(
    payload: AdminColorCreateRequest,
    _: CatalogWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminColorResponse:
    return AdminCatalogService(settings).create_color(db, payload)


@router.get("/tags", response_model=list[AdminTagResponse])
def admin_list_tags(
    _: CatalogReader, db: DbSession, settings: AppSettings
) -> list[AdminTagResponse]:
    return AdminCatalogService(settings).list_tags(db)


@router.post("/tags", response_model=AdminTagResponse, status_code=status.HTTP_201_CREATED)
def admin_create_tag(
    payload: AdminTagCreateRequest,
    _: CatalogWriter,
    db: DbSession,
    settings: AppSettings,
) -> AdminTagResponse:
    return AdminCatalogService(settings).create_tag(db, payload)


@router.patch("/reviews/{review_id}", summary="Moderate customer product review")
def admin_moderate_review(
    review_id: UUID,
    payload: AdminReviewModerateRequest,
    admin: ReviewModerator,
    db: DbSession,
    settings: AppSettings,
) -> dict[str, str]:
    return AdminCatalogService.moderate_review(
        db, review_id=review_id, payload=payload, actor_id=admin.id
    )
