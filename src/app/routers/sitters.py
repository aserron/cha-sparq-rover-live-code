"""Thin FastAPI router for sitter management and availability search."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.dependencies import BookingServiceDep
from app.exceptions import ErrorResponse
from app.schemas import PetSize, SitterCreate, SitterResponse, SitterUpdate

router = APIRouter(prefix="/sitters", tags=["sitters"])


@router.get(
    "",
    response_model=list[SitterResponse],
    summary="List sitters with optional availability and pet filters",
)
def list_sitters(
    service: BookingServiceDep,
    start_date: Annotated[date | None, Query(description="Check-in date (inclusive)")] = None,
    end_date: Annotated[date | None, Query(description="Check-out date (exclusive)")] = None,
    pet_count: Annotated[int, Query(ge=1, le=10, description="Number of pets to board")] = 1,
    pet_size: Annotated[PetSize | None, Query(description="Filter by accepted pet size")] = None,
    vaccinated: Annotated[
        bool | None,
        Query(description="Set to false to exclude sitters that require vaccination"),
    ] = None,
) -> list[SitterResponse]:
    """Return sitters matching optional date capacity and pet preference filters.

    Non-matching sitters are excluded cleanly (200 OK). Only malformed query parameters
    (e.g., providing only one of start_date/end_date, or end_date <= start_date) return 422.
    """
    if (start_date is None) != (end_date is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Both start_date and end_date must be provided together.",
        )
    if start_date is not None and end_date is not None and end_date <= start_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="end_date must be strictly after start_date.",
        )

    return service.list_available_sitters(
        start_date=start_date,
        end_date=end_date,
        pet_count=pet_count,
        pet_size=pet_size,
        vaccinated=vaccinated,
    )


@router.get(
    "/{sitter_id}",
    response_model=SitterResponse,
    responses={404: {"model": ErrorResponse, "description": "Sitter not found"}},
)
def get_sitter(sitter_id: str, service: BookingServiceDep) -> SitterResponse:
    """Fetch a single sitter by ID."""
    return service.get_sitter(sitter_id)


@router.post(
    "",
    response_model=SitterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new sitter",
)
def create_sitter(payload: SitterCreate, service: BookingServiceDep) -> SitterResponse:
    """Create and persist a new dog boarding sitter."""
    return service.create_sitter(payload)


@router.patch(
    "/{sitter_id}",
    response_model=SitterResponse,
    responses={404: {"model": ErrorResponse, "description": "Sitter not found"}},
    summary="Partially update a sitter profile",
)
def update_sitter(
    sitter_id: str,
    payload: SitterUpdate,
    service: BookingServiceDep,
) -> SitterResponse:
    """Apply a strict partial update to a sitter profile."""
    return service.update_sitter(sitter_id, payload)
