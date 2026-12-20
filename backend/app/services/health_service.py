from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.repositories.health_repository import HealthRepository
from app.schemas.health import DatabaseStatus, HealthResponse


class HealthService:
    """Coordinates application liveness and dependency readiness reporting."""

    def __init__(self, settings: Settings, repository: HealthRepository | None = None) -> None:
        self._settings = settings
        self._repository = repository or HealthRepository()

    def get_health(self, db: Session) -> HealthResponse:
        db_ok, latency_ms, revision, table_count = self._repository.ping_database(db)
        return HealthResponse(
            status="ok" if db_ok else "degraded",
            service=self._settings.app_name,
            version=self._settings.app_version,
            environment=self._settings.environment,
            default_currency=self._settings.default_currency,
            timestamp=datetime.now(UTC),
            database=DatabaseStatus(
                status="up" if db_ok else "down",
                latency_ms=latency_ms,
                alembic_revision=revision,
                table_count=table_count,
            ),
        )
