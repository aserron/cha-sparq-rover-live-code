"""Domain exceptions decoupled from HTTP, plus FastAPI exception handlers."""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel


class ErrorDetail(BaseModel):
    """Structured error body returned by domain exception handlers."""

    code: str
    message: str
    details: dict[str, Any] | None = None


class ErrorResponse(BaseModel):
    """Consistent top-level envelope for domain API errors."""

    error: ErrorDetail


class DomainError(Exception):
    """Base class for application/domain errors mapped to structured HTTP responses."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "domain_error"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details


class NotFoundError(DomainError):
    """Raised when a requested resource (sitter, booking) does not exist."""

    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class AvailabilityConflictError(DomainError):
    """Raised when a booking exceeds a sitter's per-night concurrent pet capacity."""

    status_code = status.HTTP_409_CONFLICT
    code = "availability_conflict"


class IdempotencyConflictError(DomainError):
    """Raised when an Idempotency-Key is reused with a different request payload."""

    status_code = status.HTTP_409_CONFLICT
    code = "idempotency_conflict"


class SitterConstraintError(DomainError):
    """Raised when one or more pets violate a sitter's size, weight, or vaccination policy."""

    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    code = "sitter_constraint_violation"


class InvalidStateTransitionError(DomainError):
    """Raised when a booking cannot transition or be modified in its current status."""

    status_code = status.HTTP_409_CONFLICT
    code = "invalid_state_transition"


def register_exception_handlers(app: FastAPI) -> None:
    """Attach domain exception handlers to a FastAPI application."""

    @app.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
        payload = ErrorResponse(
            error=ErrorDetail(
                code=exc.code,
                message=exc.message,
                details=exc.details,
            )
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(mode="json"),
        )
