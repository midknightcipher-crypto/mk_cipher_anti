from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class DatabaseStatus(BaseModel):
    status: Literal["up", "down"]
    latency_ms: float | None = None
    alembic_revision: str | None = None
    table_count: int | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    default_currency: str
    timestamp: datetime
    database: DatabaseStatus
