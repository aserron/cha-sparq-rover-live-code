"""Grader tests for Drill 11: Booking Modification / Reschedule with Atomic Rollback."""

import pytest
from fastapi.testclient import TestClient

from app.schemas import BookingStatus
from app.store import InMemoryBookingStore


def _pet(
    name: str = "Biscuit",
    size: str = "small",
    weight_kg: str = "8.0",
    vaccinated: bool = True,
) -> dict[str, object]:
    return {
        "name": name,
        "size": size,
        "weight_kg": weight_kg,
        "vaccinated": vaccinated,
    }


@pytest.mark.grader
def test_reschedule_overlapping_self_shift_succeeds_and_recomputes_pricing(
    client: TestClient,
) -> None:
    # sitter-3 has max_concurrent_pets=1, nightly_rate=45.00
    created = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-3",
            "owner_name": "Alex Rivera",
            "start_date": "2026-07-10",
            "end_date": "2026-07-13",
            "pets": [_pet("Biscuit")],
        },
    )
    assert created.status_code == 201
    booking_id = created.json()["id"]

    # Shift to overlapping window [Jul 11, Jul 15) (4 nights) -> must NOT conflict with self
    # 4 * 45.00 = 180.00, 15% fee = 27.00, total = 207.00
    patched = client.patch(
        f"/bookings/{booking_id}",
        json={"start_date": "2026-07-11", "end_date": "2026-07-15"},
    )
    assert patched.status_code == 200
    body = patched.json()
    assert body["start_date"] == "2026-07-11"
    assert body["end_date"] == "2026-07-15"
    assert body["pricing"]["nights"] == 4
    assert body["pricing"]["base_subtotal"] == "180.00"
    assert body["pricing"]["platform_fee"] == "27.00"
    assert body["pricing"]["total"] == "207.00"


@pytest.mark.grader
def test_reschedule_pets_recomputes_extra_pet_pricing(client: TestClient) -> None:
    # sitter-1: nightly_rate=55.00, extra_pet_rate=25.00, max_concurrent_pets=2
    created = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-1",
            "owner_name": "Alex Rivera",
            "start_date": "2026-07-10",
            "end_date": "2026-07-12",
            "pets": [_pet("Biscuit")],
        },
    )
    assert created.status_code == 201
    booking_id = created.json()["id"]

    # 2 pets for 2 nights: base=110.00, extra=50.00, subtotal=160.00, fee=24.00, total=184.00
    patched = client.patch(
        f"/bookings/{booking_id}",
        json={"pets": [_pet("Biscuit"), _pet("Mochi")]},
    )
    assert patched.status_code == 200
    pricing = patched.json()["pricing"]
    assert pricing["pet_count"] == 2
    assert pricing["base_subtotal"] == "110.00"
    assert pricing["extra_pets_subtotal"] == "50.00"
    assert pricing["subtotal"] == "160.00"
    assert pricing["platform_fee"] == "24.00"
    assert pricing["total"] == "184.00"


@pytest.mark.grader
def test_reschedule_capacity_conflict_rolls_back_atomically(client: TestClient) -> None:
    # sitter-3 has max_concurrent_pets = 1
    b1 = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-3",
            "owner_name": "Owner 1",
            "start_date": "2026-08-01",
            "end_date": "2026-08-03",
            "pets": [_pet("Rex")],
        },
    ).json()
    client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-3",
            "owner_name": "Owner 2",
            "start_date": "2026-08-05",
            "end_date": "2026-08-08",
            "pets": [_pet("Luna")],
        },
    )

    conflict = client.patch(
        f"/bookings/{b1['id']}",
        json={"start_date": "2026-08-04", "end_date": "2026-08-07"},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "availability_conflict"

    # Original booking must remain completely unchanged
    after = client.get(f"/bookings/{b1['id']}").json()
    assert after == b1


@pytest.mark.grader
def test_reschedule_constraint_violation_rolls_back_atomically(client: TestClient) -> None:
    created = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-1",
            "owner_name": "Alex",
            "start_date": "2026-08-10",
            "end_date": "2026-08-12",
            "pets": [_pet("Biscuit")],
        },
    ).json()

    # sitter-1 rejects large/unvaccinated pets
    invalid = client.patch(
        f"/bookings/{created['id']}",
        json={"pets": [_pet("Biscuit", size="large", weight_kg="18.0")]},
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "sitter_constraint_violation"

    after = client.get(f"/bookings/{created['id']}").json()
    assert after == created


@pytest.mark.grader
def test_reschedule_invalid_effective_date_range_returns_422_without_mutation(
    client: TestClient,
) -> None:
    created = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-1",
            "owner_name": "Alex",
            "start_date": "2026-08-10",
            "end_date": "2026-08-12",
            "pets": [_pet("Biscuit")],
        },
    ).json()

    # Only end_date moved on or before existing start_date (2026-08-10)
    bad = client.patch(f"/bookings/{created['id']}", json={"end_date": "2026-08-10"})
    assert bad.status_code == 422

    after = client.get(f"/bookings/{created['id']}").json()
    assert after == created


@pytest.mark.grader
def test_reschedule_cancelled_booking_returns_409_and_unknown_returns_404(
    client: TestClient,
    store: InMemoryBookingStore,
) -> None:
    created = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-1",
            "owner_name": "Alex",
            "start_date": "2026-09-01",
            "end_date": "2026-09-03",
            "pets": [_pet("Biscuit")],
        },
    ).json()
    stored = store.get_booking(created["id"])
    assert stored is not None
    store.save_booking(stored.model_copy(update={"status": BookingStatus.CANCELLED}))

    cancelled_resp = client.patch(
        f"/bookings/{created['id']}",
        json={"end_date": "2026-09-04"},
    )
    assert cancelled_resp.status_code == 409
    assert cancelled_resp.json()["error"]["code"] == "invalid_state_transition"

    unknown_resp = client.patch("/bookings/bkg-missing", json={"end_date": "2026-09-04"})
    assert unknown_resp.status_code == 404
    assert unknown_resp.json()["error"]["code"] == "not_found"
