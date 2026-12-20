from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import Permission, Role, RolePermission, User, UserRole


class UserRepository:
    @staticmethod
    def get_by_id(db: Session, user_id: UUID) -> User | None:
        stmt = select(User).where(User.id == user_id, User.deleted_at.is_(None))
        return db.scalar(stmt)

    @staticmethod
    def get_by_email(db: Session, email: str) -> User | None:
        stmt = select(User).where(User.email == email.lower(), User.deleted_at.is_(None))
        return db.scalar(stmt)

    @staticmethod
    def create(db: Session, user: User) -> User:
        db.add(user)
        db.flush()
        return user

    @staticmethod
    def get_role_by_slug(db: Session, slug: str) -> Role | None:
        return db.scalar(select(Role).where(Role.slug == slug))

    @staticmethod
    def assign_role(db: Session, user_id: UUID, role_id: UUID) -> UserRole:
        user_role = UserRole(user_id=user_id, role_id=role_id)
        db.add(user_role)
        db.flush()
        return user_role

    @staticmethod
    def get_role_slugs(db: Session, user_id: UUID) -> list[str]:
        stmt = (
            select(Role.slug)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user_id)
            .order_by(Role.slug)
        )
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_permission_codes(db: Session, user_id: UUID) -> list[str]:
        stmt = (
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .join(UserRole, UserRole.role_id == RolePermission.role_id)
            .where(UserRole.user_id == user_id)
            .distinct()
            .order_by(Permission.code)
        )
        return list(db.scalars(stmt).all())
