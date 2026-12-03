"""Grader tests for Drill 09: Middleware Correlation ID & Uniform Error Envelope."""

from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.mark.grader
def test_echoes_client_request_id_and_generates_uuid4_when_missing_or_blank(
    client: TestClient,
) -> None:
    echoed = client.get("/health", headers={"X-Request-ID": "trace-abc-999"})
    assert echoed.status_code == 200
    assert echoed.headers.get("X-Request-ID") == "trace-abc-999"

    generated = client.get("/health")
    assert generated.status_code == 200
    gen_id = generated.headers.get("X-Request-ID")
    assert gen_id is not None
    parsed = UUID(gen_id)
    assert parsed.version == 4

    blank = client.get("/health", headers={"X-Request-ID": "   "})
    assert blank.status_code == 200
    blank_id = blank.headers.get("X-Request-ID")
    assert blank_id is not None and blank_id.strip() != ""
    assert UUID(blank_id).version == 4


@pytest.mark.grader
def test_attaches_non_negative_process_time_header(client: TestClient) -> None:
    resp = client.get("/sitters")
    assert resp.status_code == 200
    raw = resp.headers.get("X-Process-Time-Ms")
    assert raw is not None
    elapsed = float(raw)
    assert elapsed >= 0.0


@pytest.mark.grader
def test_domain_404_and_409_errors_include_request_id_in_header_and_body(
    client: TestClient,
) -> None:
    missing = client.get("/sitters/does-not-exist", headers={"X-Request-ID": "req-404-test"})
    assert missing.status_code == 404
    assert missing.headers.get("X-Request-ID") == "req-404-test"
    error = missing.json()["error"]
    assert error["code"] == "not_found"
    assert error["request_id"] == "req-404-test"

    payload = {
        "sitter_id": "sitter-3",
        "owner_name": "Alex",
        "start_date": "2026-07-01",
        "end_date": "2026-07-03",
        "pets": [{"name": "Biscuit", "size": "small", "weight_kg": "8.0", "vaccinated": True}],
    }
    assert client.post("/bookings", json=payload).status_code == 201

    conflict = client.post("/bookings", json=payload, headers={"X-Request-ID": "req-409-test"})
    assert conflict.status_code == 409
    assert conflict.headers.get("X-Request-ID") == "req-409-test"
    assert conflict.json()["error"]["code"] == "availability_conflict"
    assert conflict.json()["error"]["request_id"] == "req-409-test"


@pytest.mark.grader
def test_request_validation_422_uses_uniform_error_envelope_with_request_id(
    client: TestClient,
) -> None:
    resp = client.post(
        "/bookings",
        json={"sitter_id": "sitter-1"},
        headers={"X-Request-ID": "req-val-422"},
    )
    assert resp.status_code == 422
    assert resp.headers.get("X-Request-ID") == "req-val-422"
    body = resp.json()
    assert "error" in body
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["request_id"] == "req-val-422"
    assert isinstance(body["error"]["details"]["errors"], list)


@pytest.mark.grader
def test_unhandled_500_returns_safe_envelope_with_request_id_and_no_secret_leak(
    app_instance: FastAPI,
) -> None:
    @app_instance.get("/boom-drill")
    def boom() -> None:
        raise RuntimeError("secret_db_cred_123")

    with TestClient(app_instance, raise_server_exceptions=False) as client:
        resp = client.get("/boom-drill", headers={"X-Request-ID": "req-500-safe"})
        assert resp.status_code == 500
        assert resp.headers.get("X-Request-ID") == "req-500-safe"
        assert "secret_db_cred_123" not in resp.text
        body = resp.json()
        assert body["error"]["code"] == "internal_server_error"
        assert body["error"]["request_id"] == "req-500-safe"
        assert body["error"]["details"] is None
