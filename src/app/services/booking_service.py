"""Pure domain logic and BookingService orchestration for Rover-style boarding."""

import hashlib
import json
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import uuid4

from app.exceptions import (
    AvailabilityConflictError,
    IdempotencyConflictError,
    NotFoundError,
    SitterConstraintError,
)
from app.schemas import (
    BookingCreate,
    BookingResponse,
    BookingStatus,
    CapacityAuditReport,
    NightlyOccupancy,
    PetInput,
    PetSize,
    PriceBreakdown,
    SitterCreate,
    SitterResponse,
)
from app.store import BookingStore, IdempotencyRecord

CENTS = Decimal("0.01")


def ranges_overlap(start_a: date, end_a: date, start_b: date, end_b: date) -> bool:
    """Return True if half-open date ranges [start_a, end_a) and [start_b, end_b) overlap.

    Back-to-back ranges such as [Jun 1, Jun 4) and [Jun 4, Jun 6) do NOT overlap,
    allowing same-day checkout and check-in.
    """
    return start_a < end_b and start_b < end_a


def iter_nights(start_date: date, end_date: date) -> Iterator[date]:
    """Yield each night date d in the half-open interval [start_date, end_date)."""
    current = start_date
    while current < end_date:
        yield current
        current += timedelta(days=1)


def calculate_pricing(
    sitter: SitterResponse,
    start_date: date,
    end_date: date,
    pet_count: int,
    fee_rate: Decimal,
) -> PriceBreakdown:
    """Compute itemized Decimal booking pricing using ROUND_HALF_UP.

    Formula:
      - nights = (end_date - start_date).days
      - base_subtotal = round_half_up(sitter.nightly_rate * nights)              # first pet
      - extra_pets_subtotal = round_half_up(sitter.extra_pet_rate * max(0, pet_count - 1) * nights)
      - subtotal = base_subtotal + extra_pets_subtotal
      - platform_fee = round_half_up(subtotal * fee_rate)                        # applied once
      - total = round_half_up(subtotal + platform_fee)
    """
    nights = (end_date - start_date).days
    extra_pets = max(0, pet_count - 1)

    base_subtotal = (sitter.nightly_rate * nights).quantize(CENTS, rounding=ROUND_HALF_UP)
    extra_pets_subtotal = (sitter.extra_pet_rate * extra_pets * nights).quantize(
        CENTS, rounding=ROUND_HALF_UP
    )
    subtotal = (base_subtotal + extra_pets_subtotal).quantize(CENTS, rounding=ROUND_HALF_UP)
    platform_fee = (subtotal * fee_rate).quantize(CENTS, rounding=ROUND_HALF_UP)
    total = (subtotal + platform_fee).quantize(CENTS, rounding=ROUND_HALF_UP)

    return PriceBreakdown(
        nights=nights,
        pet_count=pet_count,
        base_subtotal=base_subtotal,
        extra_pets_subtotal=extra_pets_subtotal,
        subtotal=subtotal,
        platform_fee=platform_fee,
        total=total,
    )


def validate_sitter_constraints(sitter: SitterResponse, pets: list[PetInput]) -> None:
    """Validate that every pet satisfies the sitter's vaccination, size, and weight rules."""
    for pet in pets:
        if sitter.requires_vaccinated and not pet.vaccinated:
            raise SitterConstraintError(
                f"Sitter '{sitter.name}' requires all pets to be vaccinated (pet '{pet.name}').",
                details={"sitter_id": sitter.id, "pet_name": pet.name, "rule": "vaccination"},
            )
        if pet.size not in sitter.allowed_pet_sizes:
            raise SitterConstraintError(
                f"Sitter '{sitter.name}' does not accept {pet.size.value} pets (pet '{pet.name}').",
                details={
                    "sitter_id": sitter.id,
                    "pet_name": pet.name,
                    "pet_size": pet.size.value,
                    "allowed_pet_sizes": [s.value for s in sitter.allowed_pet_sizes],
                },
            )
        if sitter.max_pet_weight_kg is not None and pet.weight_kg > sitter.max_pet_weight_kg:
            raise SitterConstraintError(
                f"Pet '{pet.name}' ({pet.weight_kg} kg) exceeds sitter's "
                f"{sitter.max_pet_weight_kg} kg limit.",
                details={
                    "sitter_id": sitter.id,
                    "pet_name": pet.name,
                    "weight_kg": str(pet.weight_kg),
                    "max_pet_weight_kg": str(sitter.max_pet_weight_kg),
                },
            )


def sitter_matches_filters(
    sitter: SitterResponse,
    *,
    pet_size: PetSize | None = None,
    vaccinated: bool | None = None,
) -> bool:
    """Return True if a sitter satisfies optional search filters without raising errors."""
    if pet_size is not None and pet_size not in sitter.allowed_pet_sizes:
        return False
    return not (vaccinated is False and sitter.requires_vaccinated)


def find_capacity_conflict(
    sitter: SitterResponse,
    existing_bookings: list[BookingResponse],
    start_date: date,
    end_date: date,
    requested_pets: int,
) -> tuple[date, int] | None:
    """Check per-night occupancy across [start_date, end_date).

    Returns `(conflict_date, available_slots)` for the first overloaded night, or
    `None` if the sitter has enough capacity on every requested night.
    """
    overlapping = [
        booking
        for booking in existing_bookings
        if booking.status == BookingStatus.CONFIRMED
        and ranges_overlap(booking.start_date, booking.end_date, start_date, end_date)
    ]

    for night in iter_nights(start_date, end_date):
        occupied = sum(
            len(booking.pets)
            for booking in overlapping
            if booking.start_date <= night < booking.end_date
        )
        available = sitter.max_concurrent_pets - occupied
        if requested_pets > available:
            return night, max(0, available)

    return None


def audit_sitter_capacity(
    sitter: SitterResponse,
    existing_bookings: list[BookingResponse],
    start_date: date,
    end_date: date,
    requested_pets: int = 1,
) -> CapacityAuditReport:
    """Audit per-night occupancy and conflict dates across [start_date, end_date).

    Starter implementation contains defects: mutates input list, ignores status/sitter
    filtering, leaves booking_ids unsorted, breaks early on first conflict, and allows
    negative remaining_capacity without input validation.
    """
    existing_bookings.sort(key=lambda b: b.start_date)

    nights: list[NightlyOccupancy] = []
    conflict_dates: list[date] = []

    for night in iter_nights(start_date, end_date):
        matching = [
            booking
            for booking in existing_bookings
            if booking.start_date <= night < booking.end_date
        ]
        occupied = sum(len(booking.pets) for booking in matching)
        remaining = sitter.max_concurrent_pets - occupied
        exceeds = occupied + requested_pets > sitter.max_concurrent_pets
        nights.append(
            NightlyOccupancy(
                night=night,
                occupied_pets=occupied,
                remaining_capacity=remaining,
                booking_ids=[booking.id for booking in matching],
                exceeds_capacity=exceeds,
            )
        )
        if exceeds:
            conflict_dates.append(night)
            break

    min_remaining = min((n.remaining_capacity for n in nights), default=sitter.max_concurrent_pets)
    return CapacityAuditReport(
        sitter_id=sitter.id,
        start_date=start_date,
        end_date=end_date,
        requested_pets=requested_pets,
        max_concurrent_pets=sitter.max_concurrent_pets,
        can_accommodate=len(conflict_dates) == 0,
        conflict_dates=conflict_dates,
        min_remaining_capacity=min_remaining,
        nights=nights,
    )


def check_capacity(
    sitter: SitterResponse,
    existing_bookings: list[BookingResponse],
    start_date: date,
    end_date: date,
    requested_pets: int,
) -> None:
    """Raise AvailabilityConflictError (409) if any night exceeds sitter capacity."""
    conflict = find_capacity_conflict(
        sitter=sitter,
        existing_bookings=existing_bookings,
        start_date=start_date,
        end_date=end_date,
        requested_pets=requested_pets,
    )
    if conflict is not None:
        conflict_date, available = conflict
        raise AvailabilityConflictError(
            f"Sitter '{sitter.name}' exceeds capacity on {conflict_date.isoformat()} "
            f"(requested {requested_pets}, available {available}).",
            details={
                "sitter_id": sitter.id,
                "conflict_date": conflict_date.isoformat(),
                "requested": requested_pets,
                "available": available,
                "max_concurrent_pets": sitter.max_concurrent_pets,
            },
        )


def build_idempotency_scope_key(operation: str, sitter_id: str, raw_key: str) -> str:
    """Scope an Idempotency-Key by HTTP operation and sitter_id to avoid collisions."""
    return f"{operation}:{sitter_id}:{raw_key}"


def fingerprint_booking_payload(payload: BookingCreate) -> str:
    """Compute a deterministic SHA-256 digest of the canonical BookingCreate payload."""
    canonical = json.dumps(payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class BookingService:
    """Application service coordinating sitters, bookings, locking, and idempotency."""

    def __init__(self, store: BookingStore, platform_fee_rate: Decimal) -> None:
        self._store = store
        self._platform_fee_rate = platform_fee_rate

    def create_sitter(self, payload: SitterCreate) -> SitterResponse:
        sitter = SitterResponse(
            id=f"sitter-{uuid4().hex[:8]}",
            **payload.model_dump(),
        )
        return self._store.create_sitter(sitter)

    def get_sitter(self, sitter_id: str) -> SitterResponse:
        sitter = self._store.get_sitter(sitter_id)
        if sitter is None:
            raise NotFoundError(
                f"Sitter '{sitter_id}' not found.",
                details={"sitter_id": sitter_id},
            )
        return sitter

    def list_available_sitters(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        pet_count: int = 1,
        pet_size: PetSize | None = None,
        vaccinated: bool | None = None,
    ) -> list[SitterResponse]:
        """List sitters matching optional pet filters and date-range capacity."""
        results: list[SitterResponse] = []
        for sitter in self._store.list_sitters():
            if not sitter_matches_filters(sitter, pet_size=pet_size, vaccinated=vaccinated):
                continue
            if pet_count > sitter.max_concurrent_pets:
                continue
            if start_date is not None and end_date is not None:
                existing = self._store.list_bookings(sitter_id=sitter.id)
                if (
                    find_capacity_conflict(
                        sitter=sitter,
                        existing_bookings=existing,
                        start_date=start_date,
                        end_date=end_date,
                        requested_pets=pet_count,
                    )
                    is not None
                ):
                    continue
            results.append(sitter)
        return results

    def list_bookings(self, *, sitter_id: str | None = None) -> list[BookingResponse]:
        return self._store.list_bookings(sitter_id=sitter_id)

    def get_booking(self, booking_id: str) -> BookingResponse:
        booking = self._store.get_booking(booking_id)
        if booking is None:
            raise NotFoundError(
                f"Booking '{booking_id}' not found.",
                details={"booking_id": booking_id},
            )
        return booking

    def create_booking(
        self,
        payload: BookingCreate,
        *,
        idempotency_key: str | None = None,
        operation: str = "POST:/bookings",
    ) -> tuple[BookingResponse, bool]:
        """Create a booking atomically under the sitter's lock.

        Returns `(booking, created)` where `created` is `False` when replaying a
        previously stored idempotent booking.
        """
        scoped_key: str | None = None
        payload_hash: str | None = None
        if idempotency_key is not None:
            scoped_key = build_idempotency_scope_key(operation, payload.sitter_id, idempotency_key)
            payload_hash = fingerprint_booking_payload(payload)

        with self._store.sitter_lock(payload.sitter_id):
            if scoped_key is not None and payload_hash is not None:
                record = self._store.get_idempotency_record(scoped_key)
                if record is not None:
                    if record.payload_hash != payload_hash:
                        raise IdempotencyConflictError(
                            "Idempotency-Key was already used with a different booking payload.",
                            details={"sitter_id": payload.sitter_id},
                        )
                    existing_booking = self._store.get_booking(record.booking_id)
                    if existing_booking is not None:
                        return existing_booking, False

            sitter = self.get_sitter(payload.sitter_id)
            validate_sitter_constraints(sitter, payload.pets)

            existing_bookings = self._store.list_bookings(sitter_id=sitter.id)
            check_capacity(
                sitter=sitter,
                existing_bookings=existing_bookings,
                start_date=payload.start_date,
                end_date=payload.end_date,
                requested_pets=len(payload.pets),
            )

            pricing = calculate_pricing(
                sitter=sitter,
                start_date=payload.start_date,
                end_date=payload.end_date,
                pet_count=len(payload.pets),
                fee_rate=self._platform_fee_rate,
            )

            booking = BookingResponse(
                id=f"bkg-{uuid4().hex[:10]}",
                sitter_id=sitter.id,
                owner_name=payload.owner_name,
                start_date=payload.start_date,
                end_date=payload.end_date,
                pets=payload.pets,
                status=BookingStatus.CONFIRMED,
                pricing=pricing,
                created_at=datetime.now(UTC),
            )
            self._store.save_booking(booking)

            if scoped_key is not None and payload_hash is not None:
                self._store.save_idempotency_record(
                    scoped_key,
                    IdempotencyRecord(payload_hash=payload_hash, booking_id=booking.id),
                )

            return booking, True
