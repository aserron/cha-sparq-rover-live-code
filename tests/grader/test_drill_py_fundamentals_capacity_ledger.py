"""Grader tests for Drill 03: Deterministic Conflict & Capacity Audit."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.schemas import (
    BookingResponse,
    BookingStatus,
    PetInput,
    PetSize,
    PriceBreakdown,
    SitterResponse,
)
from app.services.booking_service import audit_sitter_capacity


def _sitter(sitter_id: str = "sitter-a", max_pets: int = 2) -> SitterResponse:
    return SitterResponse(
        id=sitter_id,
        name="Audit Sitter",
        nightly_rate=Decimal("50.00"),
        extra_pet_rate=Decimal("20.00"),
        max_concurrent_pets=max_pets,
        allowed_pet_sizes=[PetSize.SMALL, PetSize.MEDIUM],
    )


def _booking(
    booking_id: str,
    start: date,
    end: date,
    *,
    sitter_id: str = "sitter-a",
    pet_count: int = 1,
    status: BookingStatus = BookingStatus.CONFIRMED,
) -> BookingResponse:
    nights = (end - start).days
    pets = [
        PetInput(name=f"Pet-{i}", size=PetSize.SMALL, weight_kg=Decimal("8.0"))
        for i in range(pet_count)
    ]
    return BookingResponse(
        id=booking_id,
        sitter_id=sitter_id,
        owner_name="Owner",
        start_date=start,
        end_date=end,
        pets=pets,
        status=status,
        pricing=PriceBreakdown(
            nights=nights,
            pet_count=pet_count,
            base_subtotal=Decimal("50.00") * nights,
            extra_pets_subtotal=Decimal("0.00"),
            subtotal=Decimal("50.00") * nights,
            platform_fee=Decimal("7.50") * nights,
            total=Decimal("57.50") * nights,
        ),
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


@pytest.mark.grader
def test_audits_all_nights_and_reports_every_conflict_date() -> None:
    sitter = _sitter(max_pets=2)
    # Jul 10: 2/2 (conflict), Jul 11: 1/2 (ok), Jul 12: 3/2 (already overbooked -> clamped 0)
    bookings = [
        _booking("bkg-2", date(2026, 7, 10), date(2026, 7, 11), pet_count=2),
        _booking("bkg-1", date(2026, 7, 11), date(2026, 7, 13), pet_count=1),
        _booking("bkg-3", date(2026, 7, 12), date(2026, 7, 13), pet_count=2),
    ]
    report = audit_sitter_capacity(
        sitter=sitter,
        existing_bookings=bookings,
        start_date=date(2026, 7, 10),
        end_date=date(2026, 7, 13),
        requested_pets=1,
    )
    assert len(report.nights) == 3
    assert [n.night for n in report.nights] == [
        date(2026, 7, 10),
        date(2026, 7, 11),
        date(2026, 7, 12),
    ]
    assert report.conflict_dates == [date(2026, 7, 10), date(2026, 7, 12)]
    assert report.can_accommodate is False
    assert report.min_remaining_capacity == 0
    assert report.nights[2].occupied_pets == 3
    assert report.nights[2].remaining_capacity == 0


@pytest.mark.grader
def test_ignores_cancelled_and_other_sitter_bookings() -> None:
    sitter = _sitter(sitter_id="sitter-a", max_pets=2)
    bookings = [
        _booking(
            "bkg-cancel", date(2026, 7, 10), date(2026, 7, 12), status=BookingStatus.CANCELLED
        ),
        _booking("bkg-other", date(2026, 7, 10), date(2026, 7, 12), sitter_id="sitter-b"),
        _booking("bkg-real", date(2026, 7, 10), date(2026, 7, 12), pet_count=1),
    ]
    report = audit_sitter_capacity(
        sitter=sitter,
        existing_bookings=bookings,
        start_date=date(2026, 7, 10),
        end_date=date(2026, 7, 12),
        requested_pets=1,
    )
    assert report.can_accommodate is True
    assert report.conflict_dates == []
    assert [n.occupied_pets for n in report.nights] == [1, 1]
    assert [n.booking_ids for n in report.nights] == [["bkg-real"], ["bkg-real"]]


@pytest.mark.grader
def test_does_not_mutate_input_list_and_is_order_independent() -> None:
    sitter = _sitter(max_pets=4)
    bookings = [
        _booking("bkg-z", date(2026, 7, 12), date(2026, 7, 14), pet_count=1),
        _booking("bkg-a", date(2026, 7, 10), date(2026, 7, 13), pet_count=1),
        _booking("bkg-m", date(2026, 7, 11), date(2026, 7, 13), pet_count=1),
    ]
    original_order = [b.id for b in bookings]
    reversed_bookings = list(reversed(bookings))
    reversed_order = [b.id for b in reversed_bookings]

    report_a = audit_sitter_capacity(
        sitter=sitter,
        existing_bookings=bookings,
        start_date=date(2026, 7, 10),
        end_date=date(2026, 7, 14),
        requested_pets=1,
    )
    report_b = audit_sitter_capacity(
        sitter=sitter,
        existing_bookings=reversed_bookings,
        start_date=date(2026, 7, 10),
        end_date=date(2026, 7, 14),
        requested_pets=1,
    )

    assert [b.id for b in bookings] == original_order
    assert [b.id for b in reversed_bookings] == reversed_order
    assert report_a == report_b
    assert report_a.nights[2].booking_ids == ["bkg-a", "bkg-m", "bkg-z"]


@pytest.mark.grader
def test_boundary_back_to_back_and_validation() -> None:
    sitter = _sitter(max_pets=1)
    bookings = [_booking("bkg-1", date(2026, 7, 10), date(2026, 7, 12), pet_count=1)]
    report = audit_sitter_capacity(
        sitter=sitter,
        existing_bookings=bookings,
        start_date=date(2026, 7, 12),
        end_date=date(2026, 7, 14),
        requested_pets=1,
    )
    assert report.can_accommodate is True
    assert report.min_remaining_capacity == 1

    with pytest.raises(ValueError):
        audit_sitter_capacity(sitter, bookings, date(2026, 7, 12), date(2026, 7, 12), 1)
    with pytest.raises(ValueError):
        audit_sitter_capacity(sitter, bookings, date(2026, 7, 13), date(2026, 7, 12), 1)
    with pytest.raises(ValueError):
        audit_sitter_capacity(sitter, bookings, date(2026, 7, 12), date(2026, 7, 14), 0)
