"""Shared pytest fixtures providing isolated app and store instances per test."""

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import create_app
from app.store import InMemoryBookingStore


@pytest.fixture
def store() -> InMemoryBookingStore:
    """Return a fresh seeded InMemoryBookingStore for a single test."""
    return InMemoryBookingStore.with_seed_data()


@pytest.fixture
def app_instance(store: InMemoryBookingStore) -> FastAPI:
    """Return a fresh FastAPI application bound to an isolated store."""
    return create_app(store=store)


@pytest.fixture
def client(app_instance: FastAPI) -> Iterator[TestClient]:
    """Return a TestClient scoped to a single test with zero shared state."""
    with TestClient(app_instance) as test_client:
        yield test_client
