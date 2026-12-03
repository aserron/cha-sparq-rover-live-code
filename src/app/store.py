"""Persistence protocol and thread-safe in-memory store with per-sitter locking.

Production persistence & concurrency mapping:
- PostgreSQL:
  * Per-sitter lock -> `SELECT id FROM sitters WHERE id = $1 FOR UPDATE` inside a
    transaction so concurrent bookings for the same sitter serialize cleanly while
    bookings for different sitters proceed in parallel.
  * Single-slot exclusivity (when max_concurrent_pets == 1) -> `EXCLUDE USING gist`
    on `(sitter_id WITH =, daterange(start_date, end_date, '[)') WITH &&)` where
    `status = 'confirmed'`.
  * Idempotency -> `UNIQUE (method, path, sitter_id, idempotency_key)` table storing
    `(payload_hash, booking_id)` written in the same transaction as the booking insert.
- SQLite:
  * Begin write transactions with `BEGIN IMMEDIATE` to serialize concurrent writers
    and avoid `SQLITE_BUSY` mid-transaction upgrade deadlocks.
"""

import threading
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from app.schemas import BookingResponse, PetSize, SitterResponse


@dataclass(frozen=True)
class IdempotencyRecord:
    """Stored idempotency metadata linking a scoped key to a payload hash and booking ID."""

    payload_hash: str
    booking_id: str


class BookingStore(Protocol):
    """Repository and concurrency boundary for sitters, bookings, and idempotency records."""

    def sitter_lock(self, sitter_id: str) -> AbstractContextManager[None]:
        """Acquire an exclusive lock for mutations targeting a specific sitter."""
        ...

    def get_sitter(self, sitter_id: str) -> SitterResponse | None: ...

    def list_sitters(self) -> list[SitterResponse]: ...

    def create_sitter(self, sitter: SitterResponse) -> SitterResponse: ...

    def list_bookings(self, *, sitter_id: str | None = None) -> list[BookingResponse]: ...

    def get_booking(self, booking_id: str) -> BookingResponse | None: ...

    def save_booking(self, booking: BookingResponse) -> BookingResponse: ...

    def get_idempotency_record(self, scoped_key: str) -> IdempotencyRecord | None: ...

    def save_idempotency_record(self, scoped_key: str, record: IdempotencyRecord) -> None: ...


class InMemoryBookingStore:
    """Thread-safe in-memory implementation of BookingStore.

    Uses a registry of lazily allocated per-sitter `threading.Lock` instances so
    concurrent requests targeting the same sitter serialize safely without blocking
    unrelated sitters.
    """

    def __init__(self) -> None:
        self._sitters: dict[str, SitterResponse] = {}
        self._bookings: dict[str, BookingResponse] = {}
        self._idempotency: dict[str, IdempotencyRecord] = {}
        self._registry_lock = threading.Lock()
        self._sitter_locks: dict[str, threading.Lock] = {}

    @classmethod
    def with_seed_data(cls) -> "InMemoryBookingStore":
        """Return an isolated store pre-populated with 3 realistic sitter profiles."""
        store = cls()
        seed_sitters = [
            SitterResponse(
                id="sitter-1",
                name="Maya Lin",
                nightly_rate=Decimal("55.00"),
                extra_pet_rate=Decimal("25.00"),
                max_concurrent_pets=2,
                allowed_pet_sizes=[PetSize.SMALL, PetSize.MEDIUM],
                max_pet_weight_kg=Decimal("20.00"),
                requires_vaccinated=True,
            ),
            SitterResponse(
                id="sitter-2",
                name="Carlos Mendez",
                nightly_rate=Decimal("70.00"),
                extra_pet_rate=Decimal("30.00"),
                max_concurrent_pets=4,
                allowed_pet_sizes=[PetSize.SMALL, PetSize.MEDIUM, PetSize.LARGE, PetSize.GIANT],
                max_pet_weight_kg=None,
                requires_vaccinated=True,
            ),
            SitterResponse(
                id="sitter-3",
                name="Hannah Patel",
                nightly_rate=Decimal("45.00"),
                extra_pet_rate=Decimal("20.00"),
                max_concurrent_pets=1,
                allowed_pet_sizes=[PetSize.SMALL, PetSize.MEDIUM, PetSize.LARGE],
                max_pet_weight_kg=Decimal("40.00"),
                requires_vaccinated=False,
            ),
        ]
        for sitter in seed_sitters:
            store.create_sitter(sitter)
        return store

    @contextmanager
    def sitter_lock(self, sitter_id: str) -> Iterator[None]:
        """Acquire the per-sitter lock for the duration of a critical section."""
        with self._registry_lock:
            lock = self._sitter_locks.setdefault(sitter_id, threading.Lock())
        with lock:
            yield

    def get_sitter(self, sitter_id: str) -> SitterResponse | None:
        return self._sitters.get(sitter_id)

    def list_sitters(self) -> list[SitterResponse]:
        return list(self._sitters.values())

    def create_sitter(self, sitter: SitterResponse) -> SitterResponse:
        with self._registry_lock:
            self._sitters[sitter.id] = sitter
        return sitter

    def list_bookings(self, *, sitter_id: str | None = None) -> list[BookingResponse]:
        bookings = list(self._bookings.values())
        if sitter_id is not None:
            return [b for b in bookings if b.sitter_id == sitter_id]
        return bookings

    def get_booking(self, booking_id: str) -> BookingResponse | None:
        return self._bookings.get(booking_id)

    def save_booking(self, booking: BookingResponse) -> BookingResponse:
        self._bookings[booking.id] = booking
        return booking

    def get_idempotency_record(self, scoped_key: str) -> IdempotencyRecord | None:
        return self._idempotency.get(scoped_key)

    def save_idempotency_record(self, scoped_key: str, record: IdempotencyRecord) -> None:
        self._idempotency[scoped_key] = record
