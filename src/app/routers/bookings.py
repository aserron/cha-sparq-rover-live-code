"""Thin FastAPI router for dog boarding bookings with idempotency support."""

from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status

from app.dependencies import BookingServiceDep, IdempotencyKeyHeader
from app.exceptions import ErrorResponse
from app.schemas import BookingCreate, BookingReschedule, BookingResponse

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post(
    "",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a boarding booking",
    responses={
        200: {
            "model": BookingResponse,
            "description": "Idempotent replay of an existing booking (X-Idempotent-Replay: true)",
        },
        404: {"model": ErrorResponse, "description": "Sitter not found"},
        409: {
            "model": ErrorResponse,
            "description": "Capacity conflict or Idempotency-Key payload mismatch",
        },
        422: {
            "model": ErrorResponse,
            "description": "Validation error or sitter pet constraint violation",
        },
    },
)
def create_booking(
    payload: BookingCreate,
    request: Request,
    response: Response,
    service: BookingServiceDep,
    idempotency_key: IdempotencyKeyHeader = None,
) -> BookingResponse:
    """Create a booking over half-open [start_date, end_date).

    Returns `201 Created` for a new booking, or `200 OK` with
    `X-Idempotent-Replay: true` when replaying a matching `Idempotency-Key`.
    """
    operation = f"{request.method}:{request.url.path}"
    booking, created = service.create_booking(
        payload,
        idempotency_key=idempotency_key,
        operation=operation,
    )
    if not created:
        response.status_code = status.HTTP_200_OK
        response.headers["X-Idempotent-Replay"] = "true"
    return booking


@router.get(
    "",
    response_model=list[BookingResponse],
    summary="List bookings",
)
def list_bookings(
    service: BookingServiceDep,
    sitter_id: Annotated[str | None, Query(description="Filter bookings by sitter ID")] = None,
) -> list[BookingResponse]:
    """List all bookings, optionally filtered by sitter_id."""
    return service.list_bookings(sitter_id=sitter_id)


@router.get(
    "/{booking_id}",
    response_model=BookingResponse,
    responses={404: {"model": ErrorResponse, "description": "Booking not found"}},
)
def get_booking(booking_id: str, service: BookingServiceDep) -> BookingResponse:
    """Fetch a single booking by ID."""
    return service.get_booking(booking_id)


@router.patch(
    "/{booking_id}",
    response_model=BookingResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Booking not found"},
        409: {
            "model": ErrorResponse,
            "description": "Capacity conflict or invalid booking state transition",
        },
        422: {
            "model": ErrorResponse,
            "description": "Invalid date range or sitter pet constraint violation",
        },
    },
    summary="Reschedule booking dates or pets",
)
def reschedule_booking(
    booking_id: str,
    payload: BookingReschedule,
    service: BookingServiceDep,
) -> BookingResponse:
    """Atomically reschedule an existing booking with rollback on failure."""
    return service.reschedule_booking(booking_id, payload)
