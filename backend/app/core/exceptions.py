import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Domain-level error mapped directly to the standardized API error envelope."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or []


def _error_payload(
    request: Request,
    code: str,
    message: str,
    details: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or [],
        },
        "request_id": getattr(request.state, "request_id", None),
    }


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(request, exc.code, exc.message, exc.details),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                "field": ".".join(str(loc) for loc in err["loc"] if loc != "body"),
                "message": err["msg"],
                "type": err["type"],
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_payload(
                request,
                code="validation_error",
                message="Request validation failed.",
                details=details,
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code_map = {
            401: "unauthorized",
            403: "forbidden",
            404: "not_found",
            405: "method_not_allowed",
            409: "conflict",
            429: "rate_limited",
        }
        code = code_map.get(exc.status_code, f"http_{exc.status_code}")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(request, code=code, message=message),
        )

    def _safe_pgcode(exc: SQLAlchemyError) -> str | None:
        orig = getattr(exc, "orig", None)
        return getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)

    @app.exception_handler(OperationalError)
    async def handle_db_operational_error(
        request: Request, exc: OperationalError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.error(
            "Database operational error [request_id=%s %s %s pgcode=%s]: %s",
            request_id,
            request.method,
            request.url.path,
            _safe_pgcode(exc),
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=_error_payload(
                request,
                code="database_unavailable",
                message="Service is temporarily unable to reach the database. Please try again.",
            ),
        )

    @app.exception_handler(ProgrammingError)
    async def handle_db_programming_error(
        request: Request, exc: ProgrammingError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.error(
            "Database schema/permission error [request_id=%s %s %s pgcode=%s]: %s",
            request_id,
            request.method,
            request.url.path,
            _safe_pgcode(exc),
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                request,
                code="database_schema_error",
                message="Server database schema mismatch or missing permission. Check migrations.",
            ),
        )

    @app.exception_handler(IntegrityError)
    async def handle_db_integrity_error(request: Request, exc: IntegrityError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.warning(
            "Database integrity constraint error [request_id=%s %s %s pgcode=%s]: %s",
            request_id,
            request.method,
            request.url.path,
            _safe_pgcode(exc),
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_error_payload(
                request,
                code="database_conflict",
                message="This request conflicts with an existing record.",
            ),
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_db_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.error(
            "Database error [request_id=%s %s %s pgcode=%s]: %s",
            request_id,
            request.method,
            request.url.path,
            _safe_pgcode(exc),
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                request,
                code="database_error",
                message="A database error occurred while processing your request.",
            ),
        )

    @app.exception_handler(RuntimeError)
    async def handle_runtime_error(request: Request, exc: RuntimeError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.error(
            "Runtime configuration error [request_id=%s %s %s]: %s",
            request_id,
            request.method,
            request.url.path,
            str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                request,
                code="configuration_error",
                message="Server configuration is incomplete. Please contact support.",
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.exception(
            "Unhandled exception [request_id=%s %s %s]: %s",
            request_id,
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                request,
                code="internal_server_error",
                message="An unexpected server error occurred.",
            ),
        )
