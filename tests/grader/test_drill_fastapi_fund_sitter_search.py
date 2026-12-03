"""Grader tests for Drill 05: Sitter Availability & Filtering Endpoint."""

import pytest
from fastapi.testclient import TestClient


@pytest.mark.grader
def test_default_search_sorted_by_nightly_rate(client: TestClient) -> None:
    resp = client.get("/sitters/search")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 3
    assert body["limit"] == 10
    assert body["offset"] == 0
    # Seeded rates: sitter-3 ($45), sitter-1 ($55), sitter-2 ($70)
    assert [s["id"] for s in body["items"]] == ["sitter-3", "sitter-1", "sitter-2"]


@pytest.mark.grader
def test_search_filters_rate_size_vaccination_and_pet_count(client: TestClient) -> None:
    by_rate = client.get("/sitters/search", params={"max_nightly_rate": "55.00"})
    assert by_rate.status_code == 200
    assert [s["id"] for s in by_rate.json()["items"]] == ["sitter-3", "sitter-1"]

    by_size_and_vax = client.get(
        "/sitters/search",
        params={"pet_size": "large", "vaccinated": "true"},
    )
    assert by_size_and_vax.status_code == 200
    assert [s["id"] for s in by_size_and_vax.json()["items"]] == ["sitter-3", "sitter-2"]

    by_count = client.get("/sitters/search", params={"pet_count": 3})
    assert by_count.status_code == 200
    assert [s["id"] for s in by_count.json()["items"]] == ["sitter-2"]


@pytest.mark.grader
def test_search_filters_availability_over_half_open_window(client: TestClient) -> None:
    booking = client.post(
        "/bookings",
        json={
            "sitter_id": "sitter-3",
            "owner_name": "Sam",
            "start_date": "2026-07-10",
            "end_date": "2026-07-13",
            "pets": [{"name": "Milo", "size": "medium", "weight_kg": "15.0", "vaccinated": True}],
        },
    )
    assert booking.status_code == 201

    overlapping = client.get(
        "/sitters/search",
        params={"start_date": "2026-07-11", "end_date": "2026-07-14", "pet_count": 1},
    )
    assert overlapping.status_code == 200
    assert [s["id"] for s in overlapping.json()["items"]] == ["sitter-1", "sitter-2"]

    back_to_back = client.get(
        "/sitters/search",
        params={"start_date": "2026-07-13", "end_date": "2026-07-15", "pet_count": 1},
    )
    assert back_to_back.status_code == 200
    assert [s["id"] for s in back_to_back.json()["items"]] == ["sitter-3", "sitter-1", "sitter-2"]


@pytest.mark.grader
def test_search_pagination_and_sorting(client: TestClient) -> None:
    paged = client.get(
        "/sitters/search",
        params={"sort_by": "nightly_rate", "limit": 1, "offset": 1},
    )
    assert paged.status_code == 200
    body = paged.json()
    assert body["total"] == 3
    assert body["limit"] == 1
    assert body["offset"] == 1
    assert [s["id"] for s in body["items"]] == ["sitter-1"]

    by_name = client.get("/sitters/search", params={"sort_by": "name"})
    assert by_name.status_code == 200
    # Carlos Mendez (sitter-2), Hannah Patel (sitter-3), Maya Lin (sitter-1)
    assert [s["id"] for s in by_name.json()["items"]] == ["sitter-2", "sitter-3", "sitter-1"]

    by_capacity = client.get("/sitters/search", params={"sort_by": "max_concurrent_pets"})
    assert by_capacity.status_code == 200
    assert [s["id"] for s in by_capacity.json()["items"]] == ["sitter-3", "sitter-1", "sitter-2"]


@pytest.mark.grader
def test_search_rejects_invalid_query_params_with_422(client: TestClient) -> None:
    invalid_cases = [
        {"start_date": "2026-07-10"},
        {"end_date": "2026-07-12"},
        {"start_date": "2026-07-12", "end_date": "2026-07-12"},
        {"start_date": "2026-07-14", "end_date": "2026-07-12"},
        {"limit": 0},
        {"limit": 51},
        {"offset": -1},
        {"max_nightly_rate": "0"},
        {"sort_by": "invalid_column"},
    ]
    for params in invalid_cases:
        resp = client.get("/sitters/search", params=params)
        assert resp.status_code == 422, f"Expected 422 for params={params}, got {resp.status_code}"


@pytest.mark.grader
def test_get_sitter_by_id_still_works(client: TestClient) -> None:
    resp = client.get("/sitters/sitter-1")
    assert resp.status_code == 200
    assert resp.json()["id"] == "sitter-1"
