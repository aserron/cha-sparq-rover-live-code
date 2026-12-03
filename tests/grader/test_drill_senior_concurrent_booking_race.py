"""Grader tests for Drill 12: Concurrent Booking Race Condition Under Contention."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.exceptions import AvailabilityConflictError
from app.main import create_app
from app.schemas import BookingCreate, BookingResponse, PetInput, PetSize
from app.services.booking_service import BookingService
from app.store import IdempotencyRecord, InMemoryBookingStore


class InstrumentedBookingStore(InMemoryBookingStore):
    """Store subclass injecting a tiny post-read delay to expose check-then-act races."""

    def list_bookings(self, *, sitter_id: str | None = None) -> list[BookingResponse]:
        result = super().list_bookings(sitter_id=sitter_id)
        time.sleep(0.05)
        return result

    def get_idempotency_record(self, scoped_key: str) -> IdempotencyRecord | None:
        result = super().get_idempotency_record(scoped_key)
        time.sleep(0.05)
        return result


@pytest.mark.grader
def test_concurrent_bookings_single_slot_never_oversell() -> None:
    store = InstrumentedBookingStore.with_seed_data()
    service = BookingService(store=store, platform_fee_rate=Decimal("0.15"))
    workers = 8
    barrier = threading.Barrier(workers)

    def attempt(idx: int) -> str:
        payload = BookingCreate(
            sitter_id="sitter-3",  # max_concurrent_pets = 1
            owner_name=f"Owner {idx}",
            start_date=date(2026, 8, 1),
            end_date=date(2026, 8, 4),
            pets=[PetInput(name=f"Dog {idx}", size=PetSize.MEDIUM, weight_kg=Decimal("12.0"))],
        )
        barrier.wait()
        try:
            service.create_booking(payload)
            return "created"
        except AvailabilityConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=workers) as executor:
        outcomes = list(executor.map(attempt, range(workers)))

    assert outcomes.count("created") == 1
    assert outcomes.count("conflict") == workers - 1
    assert len(store.list_bookings(sitter_id="sitter-3")) == 1


@pytest.mark.grader
def test_concurrent_bookings_multi_slot_respect_exact_capacity() -> None:
    store = InstrumentedBookingStore.with_seed_data()
    service = BookingService(store=store, platform_fee_rate=Decimal("0.15"))
    workers = 8
    barrier = threading.Barrier(workers)

    def attempt(idx: int) -> str:
        payload = BookingCreate(
            sitter_id="sitter-1",  # max_concurrent_pets = 2
            owner_name=f"Owner {idx}",
            start_date=date(2026, 8, 10),
            end_date=date(2026, 8, 13),
            pets=[PetInput(name=f"Pup {idx}", size=PetSize.SMALL, weight_kg=Decimal("7.5"))],
        )
        barrier.wait()
        try:
            service.create_booking(payload)
            return "created"
        except AvailabilityConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=workers) as executor:
        outcomes = list(executor.map(attempt, range(workers)))

    assert outcomes.count("created") == 2
    assert outcomes.count("conflict") == workers - 2
    assert len(store.list_bookings(sitter_id="sitter-1")) == 2


@pytest.mark.grader
def test_concurrent_identical_idempotency_key_creates_once_and_replays() -> None:
    store = InstrumentedBookingStore.with_seed_data()
    service = BookingService(store=store, platform_fee_rate=Decimal("0.15"))
    workers = 6
    barrier = threading.Barrier(workers)
    payload = BookingCreate(
        sitter_id="sitter-2",  # max_concurrent_pets = 4
        owner_name="Retry Owner",
        start_date=date(2026, 9, 1),
        end_date=date(2026, 9, 4),
        pets=[PetInput(name="Mochi", size=PetSize.SMALL, weight_kg=Decimal("6.5"))],
    )

    def attempt(_idx: int) -> tuple[str, bool]:
        barrier.wait()
        booking, created = service.create_booking(payload, idempotency_key="race-idem-key")
        return booking.id, created

    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(attempt, range(workers)))

    booking_ids = {booking_id for booking_id, _created in results}
    created_flags = [created for _booking_id, created in results]

    assert len(booking_ids) == 1
    assert created_flags.count(True) == 1
    assert created_flags.count(False) == workers - 1
    assert len(store.list_bookings(sitter_id="sitter-2")) == 1


@pytest.mark.grader
def test_concurrent_http_bookings_no_oversell_or_deadlock() -> None:
    app_instance = create_app(store=InstrumentedBookingStore.with_seed_data())
    workers = 6
    barrier = threading.Barrier(workers)

    def post_booking(idx: int) -> int:
        with TestClient(app_instance) as local_client:
            barrier.wait()
            resp = local_client.post(
                "/bookings",
                json={
                    "sitter_id": "sitter-3",
                    "owner_name": f"HTTP Owner {idx}",
                    "start_date": "2026-10-01",
                    "end_date": "2026-10-03",
                    "pets": [
                        {
                            "name": f"Dog {idx}",
                            "size": "small",
                            "weight_kg": "8.0",
                            "vaccinated": True,
                        }
                    ],
                },
            )
            return resp.status_code

    with ThreadPoolExecutor(max_workers=workers) as executor:
        statuses = list(executor.map(post_booking, range(workers)))

    assert statuses.count(201) == 1
    assert statuses.count(409) == workers - 1
