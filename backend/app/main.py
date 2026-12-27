import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlparse
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.db.session import engine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Startup: Verify database connection
    settings = get_settings()
    parsed_db = urlparse(settings.database_url)
    db_target = (
        f"{parsed_db.username or 'unknown'}@{parsed_db.hostname or 'unknown'}"
        f":{parsed_db.port or 5432}{parsed_db.path or ''}"
    )
    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("Database connection verified successfully (%s)", db_target)
            last_error = None
            break
        except Exception as e:
            last_error = e
            logger.warning(
                "Database connection attempt %d/3 failed (%s): %s",
                attempt,
                db_target,
                type(e).__name__,
            )
            if attempt < 3:
                time.sleep(2)
    if last_error is not None:
        logger.error("Failed to connect to database on startup (%s): %s", db_target, last_error)
        raise RuntimeError(
            f"Database connection failed ({db_target}): {last_error}"
        ) from last_error

    yield

    # Shutdown: Dispose database engine
    engine.dispose()
    logger.info("Database engine disposed")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(debug=settings.debug)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url="/redoc" if settings.environment != "production" else None,
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.cors_origin_regex.strip() or None,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Request-ID",
            "X-CSRF-Token",
            "Idempotency-Key",
            "X-Guest-Cart-Token",
        ],
        expose_headers=[
            "X-Request-ID",
            "X-Guest-Cart-Token",
            "X-Guest-Cart-Clear",
        ],
    )

    @app.middleware("http")
    async def add_request_context(request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if settings.environment == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    logger.info(
        "App configured env=%s cors_origins=%s cors_regex=%s cookie_secure=%s cookie_samesite=%s",
        settings.environment,
        settings.cors_origin_list,
        bool(settings.cors_origin_regex.strip()),
        settings.cookie_secure,
        settings.cookie_samesite,
    )

    @app.get("/health", include_in_schema=False)
    def root_health(response: Response) -> dict[str, object]:
        from app.db.session import SessionLocal
        from app.services.health_service import HealthService

        with SessionLocal() as db:
            result = HealthService(settings=settings).get_health(db)
        if result.status != "ok":
            response.status_code = 503
        return result.model_dump()

    @app.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "health": f"{settings.api_v1_prefix}/health",
        }

    return app


app = create_app()
