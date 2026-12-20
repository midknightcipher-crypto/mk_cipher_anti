from uuid import UUID

from fastapi import status
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.auth import Address, User
from app.repositories.address_repository import AddressRepository
from app.repositories.user_repository import UserRepository
from app.schemas.user import (
    AddressCreateRequest,
    AddressUpdateRequest,
    UpdateProfileRequest,
    UserProfileResponse,
)


class UserService:
    def __init__(self) -> None:
        self._users = UserRepository()
        self._addresses = AddressRepository()

    def get_profile(self, db: Session, user: User) -> UserProfileResponse:
        return UserProfileResponse(
            id=user.id,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            phone=user.phone,
            is_active=user.is_active,
            is_email_verified=user.is_email_verified,
            email_verified_at=user.email_verified_at,
            last_login_at=user.last_login_at,
            roles=self._users.get_role_slugs(db, user.id),
            permissions=self._users.get_permission_codes(db, user.id),
            created_at=user.created_at,
        )

    def update_profile(
        self, db: Session, user: User, payload: UpdateProfileRequest
    ) -> UserProfileResponse:
        updates = payload.model_dump(exclude_unset=True)
        for field, value in updates.items():
            if field == "first_name" and value is None:
                raise AppError(
                    code="invalid_first_name",
                    message="First name cannot be empty.",
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                )
            if field == "last_name" and value is None:
                value = ""
            setattr(user, field, value)
        db.commit()
        db.refresh(user)
        return self.get_profile(db, user)

    def list_addresses(self, db: Session, user: User) -> list[Address]:
        return self._addresses.list_for_user(db, user.id)

    def create_address(self, db: Session, user: User, payload: AddressCreateRequest) -> Address:
        existing = self._addresses.list_for_user(db, user.id)
        is_first = len(existing) == 0

        default_shipping = payload.is_default_shipping or is_first
        default_billing = payload.is_default_billing or is_first

        if default_shipping:
            self._addresses.clear_default_shipping(db, user.id)
        if default_billing:
            self._addresses.clear_default_billing(db, user.id)

        address = Address(
            user_id=user.id,
            label=payload.label,
            recipient_name=payload.recipient_name,
            phone=payload.phone,
            line1=payload.line1,
            line2=payload.line2,
            landmark=payload.landmark,
            city=payload.city,
            state=payload.state,
            postal_code=payload.postal_code,
            country_code=payload.country_code,
            address_type=payload.address_type,
            is_default_shipping=default_shipping,
            is_default_billing=default_billing,
        )
        self._addresses.create(db, address)
        db.commit()
        db.refresh(address)
        return address

    def update_address(
        self,
        db: Session,
        user: User,
        address_id: UUID,
        payload: AddressUpdateRequest,
    ) -> Address:
        address = self._addresses.get_for_user(db, user.id, address_id)
        if address is None:
            raise AppError(
                code="address_not_found",
                message="Address not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        updates = payload.model_dump(exclude_unset=True)
        if updates.get("is_default_shipping") is True:
            self._addresses.clear_default_shipping(db, user.id, exclude_id=address.id)
        if updates.get("is_default_billing") is True:
            self._addresses.clear_default_billing(db, user.id, exclude_id=address.id)

        for field, value in updates.items():
            setattr(address, field, value)

        db.commit()
        db.refresh(address)
        return address

    def delete_address(self, db: Session, user: User, address_id: UUID) -> None:
        address = self._addresses.get_for_user(db, user.id, address_id)
        if address is None:
            raise AppError(
                code="address_not_found",
                message="Address not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        was_default_shipping = address.is_default_shipping
        was_default_billing = address.is_default_billing
        self._addresses.delete(db, address)

        remaining = self._addresses.list_for_user(db, user.id)
        if remaining:
            if was_default_shipping and not any(a.is_default_shipping for a in remaining):
                remaining[0].is_default_shipping = True
            if was_default_billing and not any(a.is_default_billing for a in remaining):
                remaining[0].is_default_billing = True

        db.commit()
