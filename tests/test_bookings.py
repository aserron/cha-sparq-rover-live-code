"""Tests for booking creation, Decimal pricing, capacity, idempotency, and concurrency."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.exceptions import AvailabilityConflictError
from app.schemas import BookingCreate, PetInput, PetSize, SitterResponse
from app.services.booking_service import BookingService, calculate_pricing
from app.store import InMemoryBookingStore


def _pet(
    name: str = "Biscuit",
    size: str = "small",
    weight_kg: str = "8.5",
    vaccinated: bool = True,
) -> dict[str, object]:
    return {
        "name": name,
        "size": size,
        "weight_kg": weight_kg,
        "vaccinated": vaccinated,
    }


def test_create_and_fetch_booking_happy_path(client: TestClient) -> None:
    # sitter-1: nightly_rate=55.00, extra_pet_rate=25.00, 3 nights, 2 pets
    # base = 165.00, extra = 75.00, subtotal = 240.00, fee (15%) = 36.00, total = 276.00
    response = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-1",
            "owner_name": "Alex Rivera",
            "start_date": "2026-06-10",
            "end_date": "2026-06-13",
            "pets": [_pet("Biscuit"), _pet("Mochi", weight_kg="6.25")],
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "confirmed"
    assert data["pricing"] == {
        "nights": 3,
        "pet_count": 2,
        "base_subtotal": "165.00",
        "extra_pets_subtotal": "75.00",
        "subtotal": "240.00",
        "platform_fee": "36.00",
        "total": "276.00",
        "currency": "USD",
    }

    fetched = client.get(f"/bookings/{data['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == data["id"]

    listed = client.get("/bookings", params={"sitter_id": "sitter-1"})
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_decimal_pricing_round_half_up_odd_cents() -> None:
    # 1 night @ 33.33, 1 pet, 15% fee -> 33.33 * 0.15 = 4.9995 -> 5.00 (ROUND_HALF_UP)
    sitter = SitterResponse(
        id="sitter-odd",
        name="Odd Cents",
        nightly_rate=Decimal("33.33"),
        extra_pet_rate=Decimal("10.00"),
        max_concurrent_pets=2,
        allowed_pet_sizes=[PetSize.SMALL],
    )
    pricing = calculate_pricing(
        sitter=sitter,
        start_date=date(2026, 7, 1),
        end_date=date(2026, 7, 2),
        pet_count=1,
        fee_rate=Decimal("0.15"),
    )
    assert pricing.base_subtotal == Decimal("33.33")
    assert pricing.extra_pets_subtotal == Decimal("0.00")
    assert pricing.subtotal == Decimal("33.33")
    assert pricing.platform_fee == Decimal("5.00")
    assert pricing.total == Decimal("38.33")


def test_half_open_back_to_back_dates_succeed(client: TestClient) -> None:
    # sitter-3 has max_concurrent_pets = 1
    first = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-3",
            "owner_name": "Owner A",
            "start_date": "2026-06-01",
            "end_date": "2026-06-04",
            "pets": [_pet("Rex", size="medium", weight_kg="18.0")],
        },
    )
    assert first.status_code == 201

    # Starts on Jun 4 (same day first checks out) -> must succeed
    second = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-3",
            "owner_name": "Owner B",
            "start_date": "2026-06-04",
            "end_date": "2026-06-06",
            "pets": [_pet("Luna", size="medium", weight_kg="16.0")],
        },
    )
    assert second.status_code == 201


def test_per_night_capacity_conflict_returns_409_with_exact_date(client: TestClient) -> None:
    # sitter-1 has max_concurrent_pets = 2
    # Booking 1: 1 pet on Jun 10..Jun 12
    r1 = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-1",
            "owner_name": "Owner 1",
            "start_date": "2026-06-10",
            "end_date": "2026-06-12",
            "pets": [_pet("Dog 1")],
        },
    )
    assert r1.status_code == 201

    # Booking 2: 1 pet on Jun 11..Jun 14 -> Jun 11 now has 2/2 pets (allowed)
    r2 = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-1",
            "owner_name": "Owner 2",
            "start_date": "2026-06-11",
            "end_date": "2026-06-14",
            "pets": [_pet("Dog 2")],
        },
    )
    assert r2.status_code == 201

    # Booking 3: 1 pet on Jun 10..Jun 13 -> Jun 10 has 1/2, but Jun 11 has 2/2 -> 409 on 2026-06-11
    r3 = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-1",
            "owner_name": "Owner 3",
            "start_date": "2026-06-10",
            "end_date": "2026-06-13",
            "pets": [_pet("Dog 3")],
        },
    )
    assert r3.status_code == 409
    error = r3.json()["error"]
    assert error["code"] == "availability_conflict"
    assert error["details"]["conflict_date"] == "2026-06-11"
    assert error["details"]["available"] == 0


def test_validation_and_sitter_constraints_return_422(client: TestClient) -> None:
    # end_date <= start_date
    bad_dates = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-1",
            "owner_name": "Alex",
            "start_date": "2026-06-10",
            "end_date": "2026-06-10",
            "pets": [_pet()],
        },
    )
    assert bad_dates.status_code == 422

    # Extra forbidden field
    extra_field = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-1",
            "owner_name": "Alex",
            "start_date": "2026-06-10",
            "end_date": "2026-06-12",
            "pets": [_pet()],
            "unexpected": True,
        },
    )
    assert extra_field.status_code == 422

    # Unvaccinated pet for sitter-1 (requires_vaccinated=True)
    unvax = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-1",
            "owner_name": "Alex",
            "start_date": "2026-06-10",
            "end_date": "2026-06-12",
            "pets": [_pet(vaccinated=False)],
        },
    )
    assert unvax.status_code == 422
    assert unvax.json()["error"]["code"] == "sitter_constraint_violation"

    # Oversized pet for sitter-1 (only small/medium)
    oversized = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-1",
            "owner_name": "Alex",
            "start_date": "2026-06-10",
            "end_date": "2026-06-12",
            "pets": [_pet(size="large", weight_kg="18.0")],
        },
    )
    assert oversized.status_code == 422
    assert oversized.json()["error"]["code"] == "sitter_constraint_violation"

    # Overweight pet for sitter-1 (max 20.00 kg)
    overweight = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-1",
            "owner_name": "Alex",
            "start_date": "2026-06-10",
            "end_date": "2026-06-12",
            "pets": [_pet(size="medium", weight_kg="25.0")],
        },
    )
    assert overweight.status_code == 422
    assert overweight.json()["error"]["code"] == "sitter_constraint_violation"


def test_scoped_idempotency_replay_200_conflict_409_and_cross_sitter_isolation(
    client: TestClient,
) -> None:
    payload = {
        "sitter_id": "sitter-3",  # max_concurrent_pets = 1
        "owner_name": "Alex Rivera",
        "start_date": "2026-07-01",
        "end_date": "2026-07-03",
        "pets": [_pet("Biscuit")],
    }
    headers = {"Idempotency-Key": "req-abc-123"}

    # First call -> 201 Created
    first = client.post("/bookings", json=payload, headers=headers)
    assert first.status_code == 201
    assert "X-Idempotent-Replay" not in first.headers

    # Identical retry -> 200 OK replay with same booking ID (does not double-book capacity!)
    replay = client.post("/bookings", json=payload, headers=headers)
    assert replay.status_code == 200
    assert replay.headers["X-Idempotent-Replay"] == "true"
    assert replay.json()["id"] == first.json()["id"]

    # Same key + same sitter + different payload -> 409 Conflict
    mutated = {**payload, "end_date": "2026-07-04"}
    conflict = client.post("/bookings", json=mutated, headers=headers)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "idempotency_conflict"

    # Same key + different sitter -> independent 201 Created (scoped by sitter_id)
    other_sitter_payload = {**payload, "sitter_id": "sitter-2"}
    other_sitter = client.post("/bookings", json=other_sitter_payload, headers=headers)
    assert other_sitter.status_code == 201
    assert other_sitter.json()["id"] != first.json()["id"]


def test_concurrent_service_bookings_prevent_overbooking_deterministically() -> None:
    """Service-level race test using a Barrier to force simultaneous lock contention."""
    store = InMemoryBookingStore.with_seed_data()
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


def test_concurrent_http_bookings_via_testclient_no_deadlock(app_instance: FastAPI) -> None:
    """HTTP-level race test verifying sync def endpoints + per-sitter lock do not deadlock."""
    workers = 6

    def post_booking(idx: int) -> int:
        with TestClient(app_instance) as local_client:
            resp = local_client.post(
                "/bookings",
                json={
                    "sitter_id": "sitter-3",  # max_concurrent_pets = 1
                    "owner_name": f"HTTP Owner {idx}",
                    "start_date": "2026-09-10",
                    "end_date": "2026-09-12",
                    "pets": [_pet(f"Pup {idx}")],
                },
            )
            return resp.status_code

    with ThreadPoolExecutor(max_workers=workers) as executor:
        statuses = list(executor.map(post_booking, range(workers)))

    assert statuses.count(201) == 1
    assert statuses.count(409) == workers - 1
