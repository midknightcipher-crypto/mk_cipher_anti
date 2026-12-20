from fastapi import APIRouter, Response, status

from app.api.deps import AppSettings, DbSession
from app.schemas.health import HealthResponse
from app.services.health_service import HealthService

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service liveness and database readiness",
)
def read_health(
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> HealthResponse:
    service = HealthService(settings=settings)
    result = service.get_health(db)
    if result.status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result
