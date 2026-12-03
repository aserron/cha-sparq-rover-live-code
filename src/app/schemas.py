"""Pydantic v2 domain schemas, enums, and boundary validators."""

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.config import get_settings

CENTS = Decimal("0.01")


def _quantize_money(value: Decimal) -> Decimal:
    """Quantize a Decimal monetary value to 2 decimal places using ROUND_HALF_UP."""
    return value.quantize(CENTS, rounding=ROUND_HALF_UP)


class PetSize(StrEnum):
    """Standard dog size tiers for sitter matching."""

    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"
    GIANT = "giant"


class BookingStatus(StrEnum):
    """Lifecycle status of a boarding booking."""

    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class PetInput(BaseModel):
    """Details of a pet included in a booking request."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=60, examples=["Biscuit"])
    size: PetSize = Field(examples=[PetSize.MEDIUM])
    weight_kg: Decimal = Field(gt=Decimal("0"), le=Decimal("120"), examples=[Decimal("14.5")])
    vaccinated: bool = True

    @field_validator("weight_kg")
    @classmethod
    def quantize_weight(cls, value: Decimal) -> Decimal:
        return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class SitterCreate(BaseModel):
    """Payload to register a new dog boarding sitter."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=80, examples=["Maya Lin"])
    nightly_rate: Decimal = Field(gt=Decimal("0"), le=Decimal("10000"), examples=[Decimal("55.00")])
    extra_pet_rate: Decimal = Field(
        ge=Decimal("0"), le=Decimal("10000"), examples=[Decimal("25.00")]
    )
    max_concurrent_pets: int = Field(ge=1, le=20, examples=[3])
    allowed_pet_sizes: list[PetSize] = Field(
        min_length=1,
        default_factory=lambda: list(PetSize),
        examples=[[PetSize.SMALL, PetSize.MEDIUM]],
    )
    max_pet_weight_kg: Decimal | None = Field(
        default=None, gt=Decimal("0"), le=Decimal("120"), examples=[Decimal("35.0")]
    )
    requires_vaccinated: bool = True

    @field_validator("nightly_rate", "extra_pet_rate")
    @classmethod
    def quantize_rates(cls, value: Decimal) -> Decimal:
        return _quantize_money(value)

    @field_validator("max_pet_weight_kg")
    @classmethod
    def quantize_max_weight(cls, value: Decimal | None) -> Decimal | None:
        if value is None:
            return None
        return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @field_validator("allowed_pet_sizes")
    @classmethod
    def deduplicate_sizes(cls, sizes: list[PetSize]) -> list[PetSize]:
        return list(dict.fromkeys(sizes))


class SitterResponse(BaseModel):
    """Public representation of a sitter."""

    id: str
    name: str
    nightly_rate: Decimal
    extra_pet_rate: Decimal
    max_concurrent_pets: int
    allowed_pet_sizes: list[PetSize]
    max_pet_weight_kg: Decimal | None = None
    requires_vaccinated: bool = True


class PriceBreakdown(BaseModel):
    """Itemized Decimal monetary breakdown for a booking."""

    nights: int = Field(ge=1)
    pet_count: int = Field(ge=1)
    base_subtotal: Decimal
    extra_pets_subtotal: Decimal
    subtotal: Decimal
    platform_fee: Decimal
    total: Decimal
    currency: Literal["USD"] = "USD"


class BookingCreate(BaseModel):
    """Payload to request a dog boarding booking over half-open range [start_date, end_date)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    sitter_id: str = Field(min_length=1, max_length=64, examples=["sitter-1"])
    owner_name: str = Field(min_length=1, max_length=80, examples=["Alex Rivera"])
    start_date: date = Field(examples=[date(2026, 6, 10)])
    end_date: date = Field(examples=[date(2026, 6, 13)])
    pets: list[PetInput] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def validate_date_range(self) -> "BookingCreate":
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be strictly after start_date")
        max_nights = get_settings().max_booking_nights
        nights = (self.end_date - self.start_date).days
        if nights > max_nights:
            raise ValueError(f"Booking cannot exceed {max_nights} nights (got {nights})")
        return self


class BookingResponse(BaseModel):
    """Persisted boarding booking returned by the API."""

    id: str
    sitter_id: str
    owner_name: str
    start_date: date
    end_date: date
    pets: list[PetInput]
    status: BookingStatus
    pricing: PriceBreakdown
    created_at: datetime


class NightlyOccupancy(BaseModel):
    """Deterministic per-night capacity breakdown for a single night date."""

    night: date
    occupied_pets: int
    remaining_capacity: int
    booking_ids: list[str]
    exceeds_capacity: bool


class CapacityAuditReport(BaseModel):
    """Full-window capacity audit across [start_date, end_date)."""

    sitter_id: str
    start_date: date
    end_date: date
    requested_pets: int
    max_concurrent_pets: int
    can_accommodate: bool
    conflict_dates: list[date]
    min_remaining_capacity: int
    nights: list[NightlyOccupancy]
