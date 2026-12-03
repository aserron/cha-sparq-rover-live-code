"""Grader tests for Drill 04: HTTP Status Code & Domain Exception Mapping."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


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
def test_not_found_returns_404_with_structured_envelope_and_no_leak(
    app_instance: FastAPI,
) -> None:
    with TestClient(app_instance, raise_server_exceptions=False) as client:
        sitter_resp = client.get("/sitters/missing-sitter")
        assert sitter_resp.status_code == 404
        body = sitter_resp.json()
        assert "internal_exception" not in body
        assert body["error"]["code"] == "not_found"
        assert body["error"]["details"]["sitter_id"] == "missing-sitter"

        booking_resp = client.get("/bookings/missing-booking")
        assert booking_resp.status_code == 404
        assert booking_resp.json()["error"]["code"] == "not_found"


@pytest.mark.grader
def test_capacity_conflict_returns_409_with_conflict_date(app_instance: FastAPI) -> None:
    with TestClient(app_instance, raise_server_exceptions=False) as client:
        first = client.post(
            "/bookings",
            json={
                "sitter_id": "sitter-3",
                "owner_name": "Alex",
                "start_date": "2026-06-10",
                "end_date": "2026-06-12",
                "pets": [_pet("Rex")],
            },
        )
        assert first.status_code == 201

        second = client.post(
            "/bookings",
            json={
                "sitter_id": "sitter-3",
                "owner_name": "Jordan",
                "start_date": "2026-06-11",
                "end_date": "2026-06-13",
                "pets": [_pet("Luna")],
            },
        )
        assert second.status_code == 409
        error = second.json()["error"]
        assert error["code"] == "availability_conflict"
        assert error["details"]["conflict_date"] == "2026-06-11"


@pytest.mark.grader
def test_sitter_constraint_returns_422_with_structured_error(app_instance: FastAPI) -> None:
    with TestClient(app_instance, raise_server_exceptions=False) as client:
        resp = client.post(
            "/bookings",
            json={
                "sitter_id": "sitter-1",
                "owner_name": "Alex",
                "start_date": "2026-06-10",
                "end_date": "2026-06-12",
                "pets": [_pet("Duke", size="large", weight_kg="15.0")],
            },
        )
        assert resp.status_code == 422
        error = resp.json()["error"]
        assert error["code"] == "sitter_constraint_violation"


@pytest.mark.grader
def test_idempotency_conflict_returns_409_not_500(app_instance: FastAPI) -> None:
    payload = {
        "sitter_id": "sitter-1",
        "owner_name": "Alex",
        "start_date": "2026-07-01",
        "end_date": "2026-07-03",
        "pets": [_pet("Biscuit")],
    }
    headers = {"Idempotency-Key": "drill-err-map-key"}
    with TestClient(app_instance, raise_server_exceptions=False) as client:
        first = client.post("/bookings", json=payload, headers=headers)
        assert first.status_code == 201

        conflict = client.post(
            "/bookings",
            json={**payload, "end_date": "2026-07-04"},
            headers=headers,
        )
        assert conflict.status_code == 409
        assert conflict.json()["error"]["code"] == "idempotency_conflict"
