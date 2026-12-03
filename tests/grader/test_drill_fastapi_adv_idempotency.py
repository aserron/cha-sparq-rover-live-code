"""Grader tests for Drill 08: Idempotency-Key Replay & Payload Mismatch Guard."""

import pytest
from fastapi.testclient import TestClient


def _payload(
    *,
    sitter_id: str = "sitter-3",
    end_date: str = "2026-07-03",
    weight_kg: str = "8.5",
) -> dict[str, object]:
    return {
        "sitter_id": sitter_id,
        "owner_name": "Alex Rivera",
        "start_date": "2026-07-01",
        "end_date": end_date,
        "pets": [
            {
                "name": "Biscuit",
                "size": "small",
                "weight_kg": weight_kg,
                "vaccinated": True,
            }
        ],
    }


@pytest.mark.grader
def test_first_request_201_and_identical_replay_200_without_double_booking(
    client: TestClient,
) -> None:
    headers = {"Idempotency-Key": "idem-replay-1"}
    first = client.post("/bookings", json=_payload(), headers=headers)
    assert first.status_code == 201
    assert "X-Idempotent-Replay" not in first.headers

    replay = client.post("/bookings", json=_payload(), headers=headers)
    assert replay.status_code == 200
    assert replay.headers.get("X-Idempotent-Replay") == "true"
    assert replay.json()["id"] == first.json()["id"]
    assert len(client.get("/bookings", params={"sitter_id": "sitter-3"}).json()) == 1


@pytest.mark.grader
def test_reused_key_with_different_payload_returns_409_conflict(client: TestClient) -> None:
    headers = {"Idempotency-Key": "idem-mismatch-1"}
    first = client.post("/bookings", json=_payload(), headers=headers)
    assert first.status_code == 201

    conflict = client.post(
        "/bookings",
        json=_payload(end_date="2026-07-04"),
        headers=headers,
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "idempotency_conflict"


@pytest.mark.grader
def test_same_key_across_different_sitters_is_isolated(client: TestClient) -> None:
    headers = {"Idempotency-Key": "shared-client-key"}
    first = client.post("/bookings", json=_payload(sitter_id="sitter-3"), headers=headers)
    assert first.status_code == 201

    second = client.post("/bookings", json=_payload(sitter_id="sitter-2"), headers=headers)
    assert second.status_code == 201
    assert second.json()["id"] != first.json()["id"]


@pytest.mark.grader
def test_canonical_payload_normalization_allows_equivalent_decimal_and_key_order_replay(
    client: TestClient,
) -> None:
    headers = {"Idempotency-Key": "idem-canonical-1"}
    first = client.post("/bookings", json=_payload(weight_kg="8.5"), headers=headers)
    assert first.status_code == 201

    # Reordered keys and equivalent weight_kg="8.50" should replay cleanly
    reordered = {
        "pets": [
            {
                "vaccinated": True,
                "weight_kg": "8.50",
                "size": "small",
                "name": "Biscuit",
            }
        ],
        "end_date": "2026-07-03",
        "start_date": "2026-07-01",
        "owner_name": "Alex Rivera",
        "sitter_id": "sitter-3",
    }
    replay = client.post("/bookings", json=reordered, headers=headers)
    assert replay.status_code == 200
    assert replay.headers.get("X-Idempotent-Replay") == "true"
    assert replay.json()["id"] == first.json()["id"]


@pytest.mark.grader
def test_request_without_idempotency_key_creates_normally(client: TestClient) -> None:
    first = client.post("/bookings", json=_payload(sitter_id="sitter-2"))
    second = client.post("/bookings", json=_payload(sitter_id="sitter-2"))
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
