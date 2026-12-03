"""Grader tests for Drill 07: Dependency Override & Lifespan/Store Scoping Leak."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.dependencies import get_store
from app.main import create_app
from app.store import InMemoryBookingStore


def _booking_payload() -> dict[str, object]:
    return {
        "sitter_id": "sitter-1",
        "owner_name": "Alex Rivera",
        "start_date": "2026-06-10",
        "end_date": "2026-06-11",
        "pets": [{"name": "Biscuit", "size": "small", "weight_kg": "8.0", "vaccinated": True}],
    }


@pytest.mark.grader
def test_create_app_instances_do_not_share_store_state() -> None:
    app_a = create_app()
    app_b = create_app()

    with TestClient(app_a) as client_a, TestClient(app_b) as client_b:
        created = client_a.post("/bookings", json=_booking_payload())
        assert created.status_code == 201

        assert len(client_a.get("/bookings").json()) == 1
        assert client_b.get("/bookings").json() == []


@pytest.mark.grader
def test_dependency_override_get_store_is_honored() -> None:
    app = create_app()
    empty_store = InMemoryBookingStore()
    app.dependency_overrides[get_store] = lambda: empty_store

    with TestClient(app) as client:
        resp = client.get("/sitters")
        assert resp.status_code == 200
        assert resp.json() == []


@pytest.mark.grader
def test_dependency_override_get_settings_is_honored() -> None:
    app = create_app(store=InMemoryBookingStore.with_seed_data())
    app.dependency_overrides[get_settings] = lambda: Settings(platform_fee_rate=Decimal("0.20"))

    with TestClient(app) as client:
        # sitter-1 nightly_rate=55.00, 1 night -> 20% fee = 11.00, total = 66.00
        resp = client.post("/bookings", json=_booking_payload())
        assert resp.status_code == 201
        pricing = resp.json()["pricing"]
        assert pricing["platform_fee"] == "11.00"
        assert pricing["total"] == "66.00"


@pytest.mark.grader
def test_clearing_dependency_overrides_restores_defaults() -> None:
    app = create_app(store=InMemoryBookingStore.with_seed_data())
    app.dependency_overrides[get_store] = lambda: InMemoryBookingStore()
    app.dependency_overrides[get_settings] = lambda: Settings(platform_fee_rate=Decimal("0.25"))

    with TestClient(app) as client:
        assert client.get("/sitters").json() == []

        app.dependency_overrides.clear()

        sitters = client.get("/sitters").json()
        assert len(sitters) == 3

        booking = client.post("/bookings", json=_booking_payload())
        assert booking.status_code == 201
        # Default 15% of 55.00 = 8.25
        assert booking.json()["pricing"]["platform_fee"] == "8.25"
