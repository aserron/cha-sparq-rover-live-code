"""FastAPI application entrypoint and factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.config import get_settings
from app.exceptions import register_exception_handlers
from app.routers import bookings, health, sitters
from app.store import BookingStore, InMemoryBookingStore


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown lifecycle."""
    yield


_SHARED_DEFAULT_STORE = InMemoryBookingStore.with_seed_data()


def create_app(store: BookingStore | None = None) -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=__version__,
        debug=settings.debug,
        lifespan=lifespan,
    )

    application.state.store = store if store is not None else _SHARED_DEFAULT_STORE
    register_exception_handlers(application)

    if settings.cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    application.include_router(health.router)
    application.include_router(sitters.router)
    application.include_router(bookings.router)

    @application.get("/", tags=["meta"])
    async def root() -> dict[str, str]:
        """Return basic application metadata and entry endpoints."""
        return {
            "name": settings.app_name,
            "version": __version__,
            "docs": "/docs",
            "health": "/health",
        }

    return application


app = create_app()
