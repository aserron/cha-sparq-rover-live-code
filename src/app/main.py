"""FastAPI application entrypoint and factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import RequestResponseEndpoint

from app import __version__
from app.config import get_settings
from app.exceptions import register_exception_handlers
from app.routers import bookings, health, sitters
from app.store import BookingStore, InMemoryBookingStore


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown lifecycle."""
    yield


def create_app(store: BookingStore | None = None) -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=__version__,
        debug=settings.debug,
        lifespan=lifespan,
    )

    application.state.store = store if store is not None else InMemoryBookingStore.with_seed_data()
    register_exception_handlers(application)

    @application.middleware("http")
    async def request_context_middleware(
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        """Starter middleware that hardcodes X-Request-ID and skips timing/state."""
        response = await call_next(request)
        response.headers["X-Request-ID"] = "req-static"
        return response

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
