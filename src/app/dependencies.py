"""FastAPI dependency injection providers and reusable Annotated aliases."""

from typing import Annotated

from fastapi import Depends, Header, Request

from app.config import Settings, get_settings
from app.services.booking_service import BookingService
from app.store import BookingStore


def get_store(request: Request) -> BookingStore:
    """Return the active BookingStore bound to application state."""
    store: BookingStore = request.app.state.store
    return store


def get_booking_service(
    store: Annotated[BookingStore, Depends(get_store)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> BookingService:
    """Build a BookingService wired with the active store and fee configuration."""
    return BookingService(store=store, platform_fee_rate=settings.platform_fee_rate)


StoreDep = Annotated[BookingStore, Depends(get_store)]
BookingServiceDep = Annotated[BookingService, Depends(get_booking_service)]
IdempotencyKeyHeader = Annotated[
    str | None,
    Header(
        alias="Idempotency-Key",
        min_length=1,
        max_length=128,
        description="Optional client-generated key to safely retry booking creation.",
    ),
]
