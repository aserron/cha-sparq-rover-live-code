"""Grader tests for Drill 01: Half-Open Date Range & Night Count Off-by-One."""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.schemas import BookingCreate, PetInput, PetSize, SitterResponse
from app.services.booking_service import calculate_pricing, iter_nights, ranges_overlap


def _pet_payload(name: str = "Biscuit") -> dict[str, object]:
    return {"name": name, "size": "small", "weight_kg": "8.0", "vaccinated": True}


@pytest.mark.grader
def test_adjacent_half_open_ranges_do_not_overlap() -> None:
    assert (
        ranges_overlap(date(2026, 7, 1), date(2026, 7, 3), date(2026, 7, 3), date(2026, 7, 5))
        is False
    )
    assert (
        ranges_overlap(date(2026, 7, 3), date(2026, 7, 5), date(2026, 7, 1), date(2026, 7, 3))
        is False
    )
    assert (
        ranges_overlap(date(2026, 7, 1), date(2026, 7, 4), date(2026, 7, 3), date(2026, 7, 5))
        is True
    )


@pytest.mark.grader
def test_iter_nights_yields_exact_half_open_nights() -> None:
    three_nights = list(iter_nights(date(2026, 7, 1), date(2026, 7, 4)))
    assert three_nights == [date(2026, 7, 1), date(2026, 7, 2), date(2026, 7, 3)]

    single_night = list(iter_nights(date(2026, 7, 1), date(2026, 7, 2)))
    assert single_night == [date(2026, 7, 1)]


@pytest.mark.grader
def test_calculate_pricing_counts_exact_nights() -> None:
    sitter = SitterResponse(
        id="sitter-test",
        name="Test Sitter",
        nightly_rate=Decimal("50.00"),
        extra_pet_rate=Decimal("20.00"),
        max_concurrent_pets=2,
        allowed_pet_sizes=[PetSize.SMALL],
    )
    single = calculate_pricing(
        sitter=sitter,
        start_date=date(2026, 7, 1),
        end_date=date(2026, 7, 2),
        pet_count=1,
        fee_rate=Decimal("0.15"),
    )
    assert single.nights == 1
    assert single.base_subtotal == Decimal("50.00")
    assert single.platform_fee == Decimal("7.50")
    assert single.total == Decimal("57.50")

    three = calculate_pricing(
        sitter=sitter,
        start_date=date(2026, 7, 1),
        end_date=date(2026, 7, 4),
        pet_count=2,
        fee_rate=Decimal("0.15"),
    )
    assert three.nights == 3
    assert three.base_subtotal == Decimal("150.00")
    assert three.extra_pets_subtotal == Decimal("60.00")
    assert three.subtotal == Decimal("210.00")
    assert three.platform_fee == Decimal("31.50")
    assert three.total == Decimal("241.50")


@pytest.mark.grader
def test_same_day_start_and_end_date_rejected(client: TestClient) -> None:
    with pytest.raises(ValidationError):
        BookingCreate(
            sitter_id="sitter-3",
            owner_name="Alex",
            start_date=date(2026, 7, 1),
            end_date=date(2026, 7, 1),
            pets=[PetInput(name="Biscuit", size=PetSize.SMALL, weight_kg=Decimal("8.0"))],
        )

    resp = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-3",
            "owner_name": "Alex",
            "start_date": "2026-07-01",
            "end_date": "2026-07-01",
            "pets": [_pet_payload()],
        },
    )
    assert resp.status_code == 422


@pytest.mark.grader
def test_back_to_back_bookings_succeed_and_overlap_conflicts(client: TestClient) -> None:
    first = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-3",
            "owner_name": "Owner A",
            "start_date": "2026-07-01",
            "end_date": "2026-07-03",
            "pets": [_pet_payload("Rex")],
        },
    )
    assert first.status_code == 201

    adjacent = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-3",
            "owner_name": "Owner B",
            "start_date": "2026-07-03",
            "end_date": "2026-07-05",
            "pets": [_pet_payload("Luna")],
        },
    )
    assert adjacent.status_code == 201

    overlapping = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-3",
            "owner_name": "Owner C",
            "start_date": "2026-07-02",
            "end_date": "2026-07-04",
            "pets": [_pet_payload("Milo")],
        },
    )
    assert overlapping.status_code == 409
    assert overlapping.json()["error"]["details"]["conflict_date"] == "2026-07-02"
