"""Admin-protected endpoints for controlling homepage sections, banners, and public settings."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.deps import AppSettings, DbSession, require_permissions
from app.models.auth import User
from app.schemas.admin_homepage import (
    AdminBannerUpdateRequest,
    AdminHomepageSectionResponse,
    AdminHomepageSectionUpdateRequest,
    AdminSiteSettingUpdateRequest,
)
from app.services.storefront_service import StorefrontService

router = APIRouter(prefix="/admin/homepage", tags=["admin-homepage"])

ContentAdmin = Annotated[User, Depends(require_permissions("content.write"))]
SettingsAdmin = Annotated[User, Depends(require_permissions("settings.write"))]


@router.get(
    "/sections",
    response_model=list[AdminHomepageSectionResponse],
    summary="List all homepage sections including inactive ones",
)
def admin_list_sections(
    _: ContentAdmin,
    db: DbSession,
    settings: AppSettings,
) -> list[AdminHomepageSectionResponse]:
    return StorefrontService(settings).admin_list_sections(db)


@router.patch(
    "/sections/{section_id}",
    response_model=AdminHomepageSectionResponse,
    summary="Toggle visibility, reorder, or update config of a homepage section",
)
def admin_update_section(
    section_id: UUID,
    payload: AdminHomepageSectionUpdateRequest,
    _: ContentAdmin,
    db: DbSession,
    settings: AppSettings,
) -> AdminHomepageSectionResponse:
    return StorefrontService(settings).admin_update_section(db, section_id, payload)


@router.patch(
    "/banners/{banner_id}",
    summary="Update hero or editorial banner content and CTA destination",
)
def admin_update_banner(
    banner_id: UUID,
    payload: AdminBannerUpdateRequest,
    _: ContentAdmin,
    db: DbSession,
    settings: AppSettings,
) -> dict:
    return StorefrontService(settings).admin_update_banner(db, banner_id, payload)


@router.patch(
    "/settings/{setting_key}",
    summary="Update storefront announcement, footer, or contact settings",
)
def admin_update_setting(
    setting_key: str,
    payload: AdminSiteSettingUpdateRequest,
    admin: SettingsAdmin,
    db: DbSession,
    settings: AppSettings,
) -> dict:
    return StorefrontService(settings).admin_update_setting(
        db, setting_key, payload, actor_id=admin.id
    )
