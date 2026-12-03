"""Tests for sitter CRUD and availability/constraint filtering endpoints."""

from fastapi.testclient import TestClient


def test_list_seeded_sitters(client: TestClient) -> None:
    response = client.get("/sitters")
    assert response.status_code == 200
    sitters = response.json()
    assert len(sitters) == 3
    assert {s["id"] for s in sitters} == {"sitter-1", "sitter-2", "sitter-3"}


def test_get_sitter_by_id_and_not_found(client: TestClient) -> None:
    found = client.get("/sitters/sitter-1")
    assert found.status_code == 200
    assert found.json()["name"] == "Maya Lin"

    missing = client.get("/sitters/sitter-unknown")
    assert missing.status_code == 404
    body = missing.json()
    assert body["error"]["code"] == "not_found"


def test_create_sitter_quantizes_rates(client: TestClient) -> None:
    response = client.post(
        "/sitters",
        json={
            "name": "  Jordan Park  ",
            "nightly_rate": "62.5",
            "extra_pet_rate": "19.995",
            "max_concurrent_pets": 2,
            "allowed_pet_sizes": ["small", "small", "medium"],
            "max_pet_weight_kg": "25.0",
            "requires_vaccinated": True,
        },
    )
    assert response.status_code == 201
    sitter = response.json()
    assert sitter["name"] == "Jordan Park"
    assert sitter["nightly_rate"] == "62.50"
    assert sitter["extra_pet_rate"] == "20.00"
    assert sitter["allowed_pet_sizes"] == ["small", "medium"]


def test_filter_sitters_by_pet_size_and_vaccination_returns_200(client: TestClient) -> None:
    # Only sitter-2 accepts giant dogs
    giant_resp = client.get("/sitters", params={"pet_size": "giant"})
    assert giant_resp.status_code == 200
    assert [s["id"] for s in giant_resp.json()] == ["sitter-2"]

    # Only sitter-3 allows unvaccinated dogs
    unvax_resp = client.get("/sitters", params={"vaccinated": "false"})
    assert unvax_resp.status_code == 200
    assert [s["id"] for s in unvax_resp.json()] == ["sitter-3"]

    # Unvaccinated + giant -> empty list with 200 OK (never 422)
    none_resp = client.get("/sitters", params={"pet_size": "giant", "vaccinated": "false"})
    assert none_resp.status_code == 200
    assert none_resp.json() == []


def test_filter_sitters_excludes_fully_booked_sitter(client: TestClient) -> None:
    # sitter-3 has max_concurrent_pets = 1; book Jun 10..Jun 13
    booking_resp = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-3",
            "owner_name": "Sam",
            "start_date": "2026-06-10",
            "end_date": "2026-06-13",
            "pets": [{"name": "Milo", "size": "medium", "weight_kg": "15.0", "vaccinated": True}],
        },
    )
    assert booking_resp.status_code == 201

    # Overlapping range should exclude sitter-3
    avail_resp = client.get(
        "/sitters",
        params={"start_date": "2026-06-12", "end_date": "2026-06-14", "pet_count": 1},
    )
    assert avail_resp.status_code == 200
    assert "sitter-3" not in {s["id"] for s in avail_resp.json()}

    # Back-to-back checkout/check-in on Jun 13 should include sitter-3 again
    back_to_back = client.get(
        "/sitters",
        params={"start_date": "2026-06-13", "end_date": "2026-06-15", "pet_count": 1},
    )
    assert back_to_back.status_code == 200
    assert "sitter-3" in {s["id"] for s in back_to_back.json()}


def test_filter_sitters_invalid_date_query_returns_422(client: TestClient) -> None:
    missing_end = client.get("/sitters", params={"start_date": "2026-06-10"})
    assert missing_end.status_code == 422

    inverted = client.get("/sitters", params={"start_date": "2026-06-12", "end_date": "2026-06-12"})
    assert inverted.status_code == 422
