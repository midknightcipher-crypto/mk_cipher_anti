from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.auth import Address


class AddressRepository:
    @staticmethod
    def list_for_user(db: Session, user_id: UUID) -> list[Address]:
        stmt = (
            select(Address)
            .where(Address.user_id == user_id)
            .order_by(
                Address.is_default_shipping.desc(),
                Address.is_default_billing.desc(),
                Address.created_at.desc(),
            )
        )
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_for_user(db: Session, user_id: UUID, address_id: UUID) -> Address | None:
        return db.scalar(
            select(Address).where(Address.id == address_id, Address.user_id == user_id)
        )

    @staticmethod
    def clear_default_shipping(db: Session, user_id: UUID, exclude_id: UUID | None = None) -> None:
        stmt = (
            update(Address)
            .where(Address.user_id == user_id, Address.is_default_shipping.is_(True))
            .values(is_default_shipping=False)
        )
        if exclude_id is not None:
            stmt = stmt.where(Address.id != exclude_id)
        db.execute(stmt)

    @staticmethod
    def clear_default_billing(db: Session, user_id: UUID, exclude_id: UUID | None = None) -> None:
        stmt = (
            update(Address)
            .where(Address.user_id == user_id, Address.is_default_billing.is_(True))
            .values(is_default_billing=False)
        )
        if exclude_id is not None:
            stmt = stmt.where(Address.id != exclude_id)
        db.execute(stmt)

    @staticmethod
    def create(db: Session, address: Address) -> Address:
        db.add(address)
        db.flush()
        return address

    @staticmethod
    def delete(db: Session, address: Address) -> None:
        db.delete(address)
        db.flush()
