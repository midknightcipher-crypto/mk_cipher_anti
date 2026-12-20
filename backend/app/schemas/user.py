from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    first_name: str
    last_name: str
    phone: str | None
    is_active: bool
    is_email_verified: bool
    email_verified_at: datetime | None
    last_login_at: datetime | None
    roles: list[str]
    permissions: list[str]
    created_at: datetime


class UpdateProfileRequest(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=32)

    @field_validator("first_name", "last_name")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class AddressBase(BaseModel):
    label: str | None = Field(default=None, max_length=60)
    recipient_name: str = Field(min_length=2, max_length=150)
    phone: str = Field(min_length=7, max_length=32)
    line1: str = Field(min_length=3, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    landmark: str | None = Field(default=None, max_length=150)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    postal_code: str = Field(min_length=4, max_length=20)
    country_code: str = Field(default="IN", min_length=2, max_length=2)
    address_type: Literal["shipping", "billing", "both"] = "shipping"
    is_default_shipping: bool = False
    is_default_billing: bool = False

    @field_validator("country_code")
    @classmethod
    def uppercase_country(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not normalized.isalpha() or len(normalized) != 2:
            raise ValueError("country_code must be a 2-letter ISO code.")
        return normalized


class AddressCreateRequest(AddressBase):
    pass


class AddressUpdateRequest(BaseModel):
    label: str | None = Field(default=None, max_length=60)
    recipient_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, min_length=7, max_length=32)
    line1: str | None = Field(default=None, min_length=3, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    landmark: str | None = Field(default=None, max_length=150)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    state: str | None = Field(default=None, min_length=2, max_length=100)
    postal_code: str | None = Field(default=None, min_length=4, max_length=20)
    country_code: str | None = Field(default=None, min_length=2, max_length=2)
    address_type: Literal["shipping", "billing", "both"] | None = None
    is_default_shipping: bool | None = None
    is_default_billing: bool | None = None

    @field_validator("country_code")
    @classmethod
    def uppercase_country(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().upper()
        if not normalized.isalpha() or len(normalized) != 2:
            raise ValueError("country_code must be a 2-letter ISO code.")
        return normalized


class AddressResponse(AddressBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    created_at: datetime
    updated_at: datetime


class AuthSessionResponse(BaseModel):
    user: UserProfileResponse
    merged_cart_items: int = 0
    dev_verification_token: str | None = None
