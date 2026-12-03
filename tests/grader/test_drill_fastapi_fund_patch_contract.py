"""Grader tests for Drill 06: Request Validation, Partial Updates & Contract Compatibility."""

import pytest
from fastapi.testclient import TestClient


@pytest.mark.grader
def test_patch_preserves_omitted_fields_and_quantizes_decimals(client: TestClient) -> None:
    resp = client.patch(
        "/sitters/sitter-1",
        json={
            "name": "  Maya Lin-Updated  ",
            "nightly_rate": "61.245",
            "allowed_pet_sizes": ["small", "small", "large"],
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == "sitter-1"
    assert body["name"] == "Maya Lin-Updated"
    assert body["nightly_rate"] == "61.25"
    assert body["extra_pet_rate"] == "25.00"
    assert body["max_concurrent_pets"] == 2
    assert body["allowed_pet_sizes"] == ["small", "large"]
    assert body["max_pet_weight_kg"] == "20.00"
    assert body["requires_vaccinated"] is True


@pytest.mark.grader
def test_patch_explicit_null_clears_nullable_max_pet_weight_kg(client: TestClient) -> None:
    resp = client.patch("/sitters/sitter-1", json={"max_pet_weight_kg": None})
    assert resp.status_code == 200
    assert resp.json()["max_pet_weight_kg"] is None

    fetched = client.get("/sitters/sitter-1")
    assert fetched.status_code == 200
    assert fetched.json()["max_pet_weight_kg"] is None


@pytest.mark.grader
def test_patch_explicit_null_on_required_fields_returns_422(client: TestClient) -> None:
    for field in (
        "name",
        "nightly_rate",
        "extra_pet_rate",
        "max_concurrent_pets",
        "allowed_pet_sizes",
        "requires_vaccinated",
    ):
        resp = client.patch("/sitters/sitter-1", json={field: None})
        assert resp.status_code == 422, f"Expected 422 for {field}=null, got {resp.status_code}"


@pytest.mark.grader
def test_patch_extra_unknown_field_returns_422(client: TestClient) -> None:
    resp = client.patch("/sitters/sitter-1", json={"unknown_flag": True})
    assert resp.status_code == 422


@pytest.mark.grader
def test_patch_enforces_effective_extra_pet_rate_le_nightly_rate(client: TestClient) -> None:
    # sitter-1 has nightly_rate=55.00, extra_pet_rate=25.00
    too_high_extra = client.patch("/sitters/sitter-1", json={"extra_pet_rate": "60.00"})
    assert too_high_extra.status_code == 422

    too_low_nightly = client.patch("/sitters/sitter-1", json={"nightly_rate": "20.00"})
    assert too_low_nightly.status_code == 422

    # Ensure failed PATCH did not mutate persisted state
    fetched = client.get("/sitters/sitter-1")
    assert fetched.status_code == 200
    assert fetched.json()["nightly_rate"] == "55.00"
    assert fetched.json()["extra_pet_rate"] == "25.00"


@pytest.mark.grader
def test_patch_unknown_sitter_returns_404(client: TestClient) -> None:
    resp = client.patch("/sitters/sitter-missing", json={"name": "Nobody"})
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"
