"""Pure domain logic and BookingService orchestration for Rover-style boarding."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.exceptions import SitterConstraintError
from app.schemas import PetInput, PriceBreakdown, SitterResponse

CENTS = Decimal("0.01")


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
