"""Pure domain logic and BookingService orchestration for Rover-style boarding."""

from collections.abc import Iterator
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.exceptions import AvailabilityConflictError, SitterConstraintError
from app.schemas import BookingResponse, BookingStatus, PetInput, PriceBreakdown, SitterResponse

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
