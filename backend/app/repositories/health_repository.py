import time

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session


class HealthRepository:
    """Data access layer for infrastructure readiness checks."""

    @staticmethod
    def ping_database(db: Session) -> tuple[bool, float | None, str | None, int | None]:
        started = time.perf_counter()
        try:
            db.execute(text("SELECT 1"))
            latency_ms = round((time.perf_counter() - started) * 1000, 2)
        except SQLAlchemyError:
            return False, None, None, None

        revision: str | None = None
        table_count: int | None = None
        try:
            rev_row = db.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).first()
            revision = str(rev_row[0]) if rev_row else None
        except SQLAlchemyError:
            db.rollback()

        try:
            count_val = db.execute(
                text(
                    "SELECT COUNT(*) FROM information_schema.tables "
                    "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
                    "AND table_name <> 'alembic_version'"
                )
            ).scalar()
            table_count = int(count_val) if count_val is not None else None
        except SQLAlchemyError:
            db.rollback()

        return True, latency_ms, revision, table_count
