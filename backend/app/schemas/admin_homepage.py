"""Pydantic v2 DTOs for admin homepage section, banner, and site settings management."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AdminHomepageSectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    section_key: str
    section_type: str
    title: str | None
    subtitle: str | None
    collection_id: UUID | None
    banner_id: UUID | None
    config_json: dict[str, Any]
    sort_order: int
    is_active: bool
    updated_at: datetime


class AdminHomepageSectionUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    subtitle: str | None = Field(default=None, max_length=320)
    collection_id: UUID | None = None
    banner_id: UUID | None = None
    config_json: dict[str, Any] | None = None
    sort_order: int | None = Field(default=None, ge=0, le=1000)
    is_active: bool | None = None


class AdminSiteSettingUpdateRequest(BaseModel):
    value_json: dict[str, Any]
    is_public: bool | None = None


class AdminBannerUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    subtitle: str | None = Field(default=None, max_length=320)
    cta_label: str | None = Field(default=None, max_length=80)
    cta_url: str | None = None
    is_active: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=1000)
