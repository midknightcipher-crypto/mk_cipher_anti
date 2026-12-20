from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.auth import EmailVerificationToken, PasswordResetToken, UserSession


class AuthRepository:
    @staticmethod
    def create_session(db: Session, session: UserSession) -> UserSession:
        db.add(session)
        db.flush()
        return session

    @staticmethod
    def get_session_by_id(db: Session, session_id: UUID) -> UserSession | None:
        return db.scalar(select(UserSession).where(UserSession.id == session_id))

    @staticmethod
    def get_session_by_refresh_hash(db: Session, token_hash: str) -> UserSession | None:
        return db.scalar(select(UserSession).where(UserSession.refresh_token_hash == token_hash))

    @staticmethod
    def revoke_all_user_sessions(
        db: Session, user_id: UUID, exclude_session_id: UUID | None = None
    ) -> int:
        now = datetime.now(UTC)
        stmt = (
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        if exclude_session_id is not None:
            stmt = stmt.where(UserSession.id != exclude_session_id)
        result = db.execute(stmt)
        return int(result.rowcount or 0)

    @staticmethod
    def create_verification_token(
        db: Session, token: EmailVerificationToken
    ) -> EmailVerificationToken:
        db.add(token)
        db.flush()
        return token

    @staticmethod
    def get_verification_token_by_hash(
        db: Session, token_hash: str
    ) -> EmailVerificationToken | None:
        return db.scalar(
            select(EmailVerificationToken).where(EmailVerificationToken.token_hash == token_hash)
        )

    @staticmethod
    def invalidate_unused_verification_tokens(db: Session, user_id: UUID) -> None:
        now = datetime.now(UTC)
        db.execute(
            update(EmailVerificationToken)
            .where(
                EmailVerificationToken.user_id == user_id,
                EmailVerificationToken.used_at.is_(None),
            )
            .values(used_at=now)
        )

    @staticmethod
    def create_password_reset_token(db: Session, token: PasswordResetToken) -> PasswordResetToken:
        db.add(token)
        db.flush()
        return token

    @staticmethod
    def get_password_reset_token_by_hash(db: Session, token_hash: str) -> PasswordResetToken | None:
        return db.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        )

    @staticmethod
    def invalidate_unused_reset_tokens(db: Session, user_id: UUID) -> None:
        now = datetime.now(UTC)
        db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user_id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )
