"""Grader tests for Drill 02: Exact Decimal Fee & Surcharge Breakdown."""

from datetime import date
from decimal import Decimal

import pytest

from app.schemas import PetSize, SitterResponse
from app.services.booking_service import calculate_detailed_quote


def _sitter(nightly: str = "55.00", extra: str = "25.00") -> SitterResponse:
    return SitterResponse(
        id="sitter-quote",
        name="Quote Sitter",
        nightly_rate=Decimal(nightly),
        extra_pet_rate=Decimal(extra),
        max_concurrent_pets=3,
        allowed_pet_sizes=[PetSize.SMALL, PetSize.MEDIUM],
    )


@pytest.mark.grader
def test_standard_quote_without_holidays() -> None:
    quote = calculate_detailed_quote(
        sitter=_sitter("55.00", "25.00"),
        start_date=date(2026, 6, 10),
        end_date=date(2026, 6, 13),
        pet_count=2,
        fee_rate=Decimal("0.15"),
    )
    assert quote.nights == 3
    assert quote.holiday_nights == 0
    assert quote.pet_count == 2
    assert quote.base_subtotal == Decimal("165.00")
    assert quote.extra_pets_subtotal == Decimal("75.00")
    assert quote.holiday_surcharge == Decimal("0.00")
    assert quote.subtotal == Decimal("240.00")
    assert quote.platform_fee == Decimal("36.00")
    assert quote.total == Decimal("276.00")


@pytest.mark.grader
def test_holiday_surcharge_respects_half_open_checkout_boundary() -> None:
    # Nights: Jul 3, Jul 4, Jul 5 (checkout Jul 6 is excluded)
    # Base = 60*3 = 180.00, Extra (1 extra pet) = 20*3 = 60.00
    # 1 holiday night (Jul 4): (60 + 20) * 1 * 0.25 = 20.00
    # Subtotal = 260.00, Fee (15%) = 39.00, Total = 299.00
    quote = calculate_detailed_quote(
        sitter=_sitter("60.00", "20.00"),
        start_date=date(2026, 7, 3),
        end_date=date(2026, 7, 6),
        pet_count=2,
        fee_rate=Decimal("0.15"),
        holiday_dates=frozenset({date(2026, 7, 4), date(2026, 7, 6)}),
    )
    assert quote.nights == 3
    assert quote.holiday_nights == 1
    assert quote.base_subtotal == Decimal("180.00")
    assert quote.extra_pets_subtotal == Decimal("60.00")
    assert quote.holiday_surcharge == Decimal("20.00")
    assert quote.subtotal == Decimal("260.00")
    assert quote.platform_fee == Decimal("39.00")
    assert quote.total == Decimal("299.00")


@pytest.mark.grader
def test_round_half_up_half_cent_and_repeating_decimals() -> None:
    # 1.00 * 0.025 = 0.025 -> ROUND_HALF_UP produces 0.03 (banker's ROUND_HALF_EVEN gives 0.02)
    half_cent = calculate_detailed_quote(
        sitter=_sitter("1.00", "0.00"),
        start_date=date(2026, 8, 1),
        end_date=date(2026, 8, 2),
        pet_count=1,
        fee_rate=Decimal("0.025"),
    )
    assert half_cent.platform_fee == Decimal("0.03")
    assert half_cent.total == Decimal("1.03")

    # 33.33 * 0.15 = 4.9995 -> 5.00
    repeating = calculate_detailed_quote(
        sitter=_sitter("33.33", "10.00"),
        start_date=date(2026, 8, 1),
        end_date=date(2026, 8, 2),
        pet_count=1,
        fee_rate=Decimal("0.15"),
    )
    assert repeating.platform_fee == Decimal("5.00")
    assert repeating.total == Decimal("38.33")

    for field_name in (
        "base_subtotal",
        "extra_pets_subtotal",
        "holiday_surcharge",
        "subtotal",
        "platform_fee",
        "total",
    ):
        value = getattr(repeating, field_name)
        assert isinstance(value, Decimal)
        assert value.as_tuple().exponent == -2


@pytest.mark.grader
def test_rejects_invalid_inputs_and_floats() -> None:
    sitter = _sitter()
    with pytest.raises(ValueError):
        calculate_detailed_quote(sitter, date(2026, 8, 5), date(2026, 8, 5), 1, Decimal("0.15"))
    with pytest.raises(ValueError):
        calculate_detailed_quote(sitter, date(2026, 8, 5), date(2026, 8, 4), 1, Decimal("0.15"))
    with pytest.raises(ValueError):
        calculate_detailed_quote(sitter, date(2026, 8, 1), date(2026, 8, 3), 0, Decimal("0.15"))
    with pytest.raises(ValueError):
        calculate_detailed_quote(sitter, date(2026, 8, 1), date(2026, 8, 3), 1, Decimal("-0.01"))
    with pytest.raises(ValueError):
        calculate_detailed_quote(
            sitter,
            date(2026, 8, 1),
            date(2026, 8, 3),
            1,
            Decimal("0.15"),
            holiday_surcharge_rate=Decimal("-0.10"),
        )
    with pytest.raises(TypeError):
        calculate_detailed_quote(
            sitter,
            date(2026, 8, 1),
            date(2026, 8, 3),
            1,
            0.15,  # type: ignore[arg-type]
        )
    with pytest.raises(TypeError):
        calculate_detailed_quote(
            sitter,
            date(2026, 8, 1),
            date(2026, 8, 3),
            1,
            Decimal("0.15"),
            holiday_surcharge_rate=0.25,  # type: ignore[arg-type]
        )
