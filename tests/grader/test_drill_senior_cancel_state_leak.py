"""Grader tests for Drill 10: Booking Cancellation Capacity Release & State Machine."""

import pytest
from fastapi.testclient import TestClient

from app.schemas import BookingStatus
from app.store import InMemoryBookingStore


def _booking_payload(owner_name: str = "Alex Rivera") -> dict[str, object]:
    return {
        "sitter_id": "sitter-3",
        "owner_name": owner_name,
        "start_date": "2026-07-10",
        "end_date": "2026-07-13",
        "pets": [{"name": "Biscuit", "size": "small", "weight_kg": "8.0", "vaccinated": True}],
    }


@pytest.mark.grader
def test_cancel_confirmed_booking_transitions_to_cancelled(client: TestClient) -> None:
    created = client.post("/bookings", json=_booking_payload())
    assert created.status_code == 201
    booking_id = created.json()["id"]

    cancelled = client.post(f"/bookings/{booking_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    fetched = client.get(f"/bookings/{booking_id}")
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "cancelled"


@pytest.mark.grader
def test_cancel_releases_capacity_for_new_bookings_and_sitter_search(client: TestClient) -> None:
    first = client.post("/bookings", json=_booking_payload("Owner 1"))
    assert first.status_code == 201
    booking_id = first.json()["id"]

    # While confirmed, sitter-3 is unavailable for Jul 10..Jul 13
    search_before = client.get(
        "/sitters",
        params={"start_date": "2026-07-10", "end_date": "2026-07-13", "pet_count": 1},
    )
    assert "sitter-3" not in {s["id"] for s in search_before.json()}

    assert client.post(f"/bookings/{booking_id}/cancel").status_code == 200

    # After cancellation, sitter-3 is available again and can accept a new booking
    search_after = client.get(
        "/sitters",
        params={"start_date": "2026-07-10", "end_date": "2026-07-13", "pet_count": 1},
    )
    assert "sitter-3" in {s["id"] for s in search_after.json()}

    rebooked = client.post("/bookings", json=_booking_payload("Owner 2"))
    assert rebooked.status_code == 201


@pytest.mark.grader
def test_double_cancel_returns_409_invalid_state_transition(client: TestClient) -> None:
    created = client.post("/bookings", json=_booking_payload())
    booking_id = created.json()["id"]

    assert client.post(f"/bookings/{booking_id}/cancel").status_code == 200

    second_cancel = client.post(f"/bookings/{booking_id}/cancel")
    assert second_cancel.status_code == 409
    assert second_cancel.json()["error"]["code"] == "invalid_state_transition"


@pytest.mark.grader
def test_cancel_completed_booking_returns_409_and_preserves_status(
    client: TestClient,
    store: InMemoryBookingStore,
) -> None:
    created = client.post("/bookings", json=_booking_payload())
    booking_id = created.json()["id"]

    stored = store.get_booking(booking_id)
    assert stored is not None
    store.save_booking(stored.model_copy(update={"status": BookingStatus.COMPLETED}))

    resp = client.post(f"/bookings/{booking_id}/cancel")
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "invalid_state_transition"

    after = store.get_booking(booking_id)
    assert after is not None
    assert after.status == BookingStatus.COMPLETED


@pytest.mark.grader
def test_cancel_unknown_booking_returns_404(client: TestClient) -> None:
    resp = client.post("/bookings/bkg-does-not-exist/cancel")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"
