from __future__ import annotations

import structlog
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import ORJSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.exceptions import AppError

logger = structlog.get_logger(__name__)


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        try:
            return await call_next(request)
        except AppError as exc:
            logger.warning("application_error", code=exc.code, path=request.url.path)
            return ORJSONResponse(
                status_code=exc.status_code,
                content={"code": exc.code, "message": exc.message, "details": exc.details},
            )
        except Exception:
            logger.exception("unhandled_error", path=request.url.path)
            return ORJSONResponse(
                status_code=500,
                content={"code": "internal_error", "message": "Unexpected server error", "details": {}},
            )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> ORJSONResponse:
    return ORJSONResponse(
        status_code=422,
        content={
            "code": "validation_error",
            "message": "Request validation failed",
            "details": {"errors": exc.errors()},
        },
    )
