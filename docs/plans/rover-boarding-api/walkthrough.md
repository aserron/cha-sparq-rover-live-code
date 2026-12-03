# Walkthrough: Rover Boarding API Practice Repository

## Summary of Changes

Implemented the complete Rover-like dog boarding & sitting FastAPI practice repository on branch `feat/rover-boarding-api`, paired 1-to-1 with GitHub Project #20 (**Rover Boarding API - Live Coding**) Epics 1–5 (`#1`–`#15` and `#19`–`#23`), and opened Pull Request [#25](https://github.com/aserron/cha-sparq-rover-live-code/pull/25) into `main`.

### Commit & Issue Sequence

1. **Epic 1 (`#1`, `#2`, `#3`)** — `8a057a7`
   - [config.py](../../../src/app/config.py): Added `platform_fee_rate: Decimal = Decimal("0.15")`, `max_booking_nights = 30`, and updated `app_name`.
   - [exceptions.py](../../../src/app/exceptions.py): Added `DomainError` hierarchy (`NotFoundError` 404, `AvailabilityConflictError` 409, `IdempotencyConflictError` 409, `SitterConstraintError` 422) and `register_exception_handlers()`.
   - [schemas.py](../../../src/app/schemas.py): Added strict Pydantic v2 models (`extra="forbid"`, `str_strip_whitespace=True`), `PetSize` / `BookingStatus` `StrEnum`s, `Decimal` quantization (`ROUND_HALF_UP`), and date range validation.
2. **Epic 2 (`#4`, `#5`)** — `45a77d5`
   - [store.py](../../../src/app/store.py): Implemented `BookingStore` `Protocol`, thread-safe `InMemoryBookingStore` with lazily allocated per-sitter `threading.Lock` instances, `with_seed_data()` (3 sitter profiles), and PostgreSQL/SQLite production mapping notes.
3. **Epic 3 (`#6`, `#7`, `#8`)** — `9c9c1cc`
   - [booking_service.py](../../../src/app/services/booking_service.py): Implemented pure `calculate_pricing` (explicit `Decimal` formula with `subtotal` and `ROUND_HALF_UP`), `validate_sitter_constraints`, `sitter_matches_filters`, half-open `[start_date, end_date)` per-night `find_capacity_conflict` / `check_capacity`, and `BookingService` with operation+sitter scoped `Idempotency-Key` SHA-256 fingerprinting.
4. **Epic 4 (`#9`, `#10`, `#11`)** — `de4c94c`
   - [dependencies.py](../../../src/app/dependencies.py): Added `StoreDep`, `BookingServiceDep`, and `IdempotencyKeyHeader` `Annotated` aliases.
   - [sitters.py](../../../src/app/routers/sitters.py): Implemented sync `def` `GET /sitters` (clean `200 OK` filtering), `GET /sitters/{id}`, and `POST /sitters` (`201 Created`).
   - [bookings.py](../../../src/app/routers/bookings.py): Implemented sync `def` `POST /bookings` (`201 Created` on create, `200 OK` + `X-Idempotent-Replay: true` on replay, explicit OpenAPI responses), `GET /bookings`, and `GET /bookings/{id}`.
   - [main.py](../../../src/app/main.py): Removed unused `Jinja2Templates` / `StaticFiles` boilerplate and wired `create_app(store=...)`, exception handlers, and routers.
5. **Epic 5 (`#12`, `#13`, `#14`, `#15`)** — `fb49162`
   - [conftest.py](../../../tests/conftest.py): Function-scoped isolated `store`, `app_instance`, and `client` fixtures.
   - [test_sitters.py](../../../tests/test_sitters.py): Seed listing, CRUD, `404`, clean `200 OK` filtering by size/vaccination/dates, and `422` invalid query checks.
   - [test_bookings.py](../../../tests/test_bookings.py): Happy path, odd-cent `ROUND_HALF_UP` `Decimal` math, back-to-back dates, exact-date per-night `409`, `422` validation & sitter constraints, scoped idempotency (`201` -> `200` replay, `409` payload mismatch, cross-sitter isolation), deterministic `threading.Barrier` race test, and concurrent `ThreadPoolExecutor` + `TestClient` HTTP race test.
   - [README.md](../../../README.md): Added `uv` quickstart (including Windows `uv run python -m pytest` note), sample requests, HTTP status contract, 30-minute pacing guide, and 4 timed practice drills.

---

## Validation Results

| Check | Command | Result |
| :--- | :--- | :--- |
| Automated tests | `uv run python -m pytest -v` | **16 passed** in 0.44s |
| Linter | `uv run ruff check .` | **All checks passed** |
| Formatter | `uv run ruff format --check .` | **19 files already formatted** |
| Pull Request | `gh pr create` | Opened [#25](https://github.com/aserron/cha-sparq-rover-live-code/pull/25) (`feat/rover-boarding-api` -> `main`) |

> Epic 6 (`#24` / Drills `#16`–`#18`) remains open in Project #20 for your 30-minute timed practice sessions once PR #25 is merged.
