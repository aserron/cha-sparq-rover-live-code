# Implementation Plan: Modern FastAPI Interview Practice Repo (Rover Domain)

## Goal Description
Refine the existing `uv`-managed FastAPI starter (`src/app/`) into a compact, realistic **Rover-like dog boarding & sitting** practice repository tailored for a **30-minute backend live coding interview**.

The repository will demonstrate modern FastAPI and Python 3.12+/3.13 fundamentals without over-engineering:
- **Pydantic v2**: `BaseModel`, `ConfigDict`, `Field`, `@field_validator`, `@model_validator`, `StrEnum`, and exact `Decimal` handling.
- **Modern FastAPI**: app factory (`create_app`), `APIRouter`, `Annotated` + `Depends` / `Header` / `Query`, explicit status codes (`200`, `201`, `404`, `409`, `422`), sync `def` handlers for sync/lock-backed services, and structured domain exception handlers.
- **Core Domain Logic**:
  - Sitters with nightly rate, extra-pet rate, max concurrent pet capacity, max pet weight, allowed pet sizes, and vaccination requirements.
  - Half-open date range `[start_date, end_date)` overlap & **per-night peak capacity** checks (allowing back-to-back check-out/check-in on the same date, rejecting overbooking with `409 Conflict`).
  - Exact monetary calculations using `decimal.Decimal` (`ROUND_HALF_UP`, never `float`) with an explicit, documented formula.
  - Optional `Idempotency-Key` header (strictly enforced whenever provided) scoped by `(method, path, sitter_id, key)` with canonical payload SHA-256 fingerprinting: `201 Created` on first creation, `200 OK` + `X-Idempotent-Replay: true` on identical replay, and `409 Conflict` on payload mismatch.
  - `BookingStore` protocol with a thread-safe in-memory implementation (per-sitter lock) plus concise architectural notes on PostgreSQL (`SELECT ... FOR UPDATE`, `btree_gist` constraints, unique scoped idempotency keys) and SQLite (`BEGIN IMMEDIATE`).
- **Testing & Interview Ergonomics**: isolated `pytest` fixtures via fresh `create_app(store=...)`, deterministic concurrency tests (both `threading.Barrier` service-level and concurrent HTTP-level), and a `README.md` with `uv` commands, a 30-minute pacing checklist, and timed follow-up drills (starting with Drill #1: booking cancellation & refund policy).

---

## Confirmed Design Decisions

> [!NOTE]
> - **Workspace layout**: Keep `src/app/` so `pyproject.toml`, `uv`, `pytest`, and `ruff` work out of the box; remove unused `Jinja2Templates` / `StaticFiles` setup from `src/app/main.py`.
> - **`Idempotency-Key` header**: Optional on `POST /bookings`, strictly enforced whenever provided.
> - **Cancellation endpoint**: Left out of the base codebase and documented as **Drill #1** in `README.md` (status transition to `CANCELLED`, freeing future capacity, and tiered `Decimal` refund rules).
> - **HTTP status semantics**:
>   - `422 Unprocessable Entity`: Pydantic schema validation errors and sitter policy/constraint mismatches (`SitterConstraintError` — size, weight, vaccination). `GET /sitters` filters non-matching sitters cleanly without raising `422`.
>   - `409 Conflict`: Stateful capacity/overbooking conflicts (`AvailabilityConflictError`) and idempotency key payload mismatches (`IdempotencyConflictError`).
>   - `201 Created` vs `200 OK`: `POST /bookings` returns `201` on initial creation and `200` + `X-Idempotent-Replay: true` on idempotent replay.

---

## Proposed Architecture & Directory Tree

```text
src/app/
├── __init__.py                 # Package version (existing)
├── config.py                   # [MODIFY] Add platform_fee_rate (Decimal) & max_booking_nights
├── exceptions.py               # [NEW] Domain exceptions + structured FastAPI exception handlers
├── schemas.py                  # [NEW] Pydantic v2 models, StrEnums, field & model validators
├── store.py                    # [NEW] BookingStore Protocol + thread-safe InMemoryBookingStore + seed data
├── dependencies.py             # [NEW] Annotated Depends/Header aliases & app.state store wiring
├── main.py                     # [MODIFY] Wire store init, exception handlers, sitters & bookings routers
├── services/
│   ├── __init__.py             # [NEW]
│   └── booking_service.py      # [NEW] Pure pricing, per-night capacity, constraint checks, scoped idempotency
└── routers/
    ├── __init__.py             # (existing)
    ├── health.py               # (existing)
    ├── sitters.py              # [NEW] GET /sitters (clean filtering), GET /sitters/{id}, POST /sitters
    └── bookings.py             # [NEW] POST /bookings (201 create / 200 replay), GET /bookings, GET /bookings/{id}

tests/
├── __init__.py                 # (existing)
├── conftest.py                 # [NEW] Isolated create_app() + fresh seeded store per test
├── test_app.py                 # (existing) Smoke tests for / and /health
├── test_sitters.py             # [NEW] Sitter CRUD and date/capacity/constraint filtering
└── test_bookings.py            # [NEW] Happy path, per-night overlap 409, back-to-back dates, 422, Decimal math, scoped idempotency, concurrency
```

```mermaid
flowchart LR
    Client["HTTP Client / TestClient"] --> Routers["Thin Sync Routers\n(sitters.py, bookings.py)"]
    Routers -->|Annotated Depends| Service["BookingService\n(booking_service.py)"]
    Service -->|Pure functions| Pricing["Decimal Pricing &\nPer-Night Capacity"]
    Service -->|BookingStore Protocol| Store["InMemoryBookingStore\n(per-sitter Lock)"]
    Service -.->|Domain Exceptions| Handlers["Exception Handlers\n(404 / 409 / 422 JSON)"]
```

---

## Proposed Changes

### Configuration & Domain Errors

#### [MODIFY] [config.py](../../../src/app/config.py)
- Add `platform_fee_rate: Decimal = Decimal("0.15")` and `max_booking_nights: int = 30` to `Settings`.
- Update default `app_name` to `"Rover Boarding API"`.

#### [NEW] [exceptions.py](../../../src/app/exceptions.py)
- Define lightweight domain exceptions decoupled from HTTP:
  - `DomainError(Exception)` with `code: str`, `message: str`, `status_code: int`, `details: dict[str, Any] | None`.
  - `NotFoundError` (`404`)
  - `AvailabilityConflictError` (`409`) — includes conflicting date, requested pets, and available capacity in `details`
  - `IdempotencyConflictError` (`409`) — when a scoped `Idempotency-Key` is reused with a different request payload
  - `SitterConstraintError` (`422`) — when a pet violates sitter weight, size, or vaccination policy
- Provide `register_exception_handlers(app: FastAPI) -> None` returning a consistent JSON structure:
  ```json
  {
    "error": {
      "code": "availability_conflict",
      "message": "Sitter exceeds capacity on 2026-06-11 (requested 2, available 1).",
      "details": {"sitter_id": "sitter-1", "conflict_date": "2026-06-11", "requested": 2, "available": 1}
    }
  }
  ```

---

### Schemas & Validation (Pydantic v2)

#### [NEW] [schemas.py](../../../src/app/schemas.py)
- `PetSize(StrEnum)`: `SMALL = "small"`, `MEDIUM = "medium"`, `LARGE = "large"`, `GIANT = "giant"`.
- `BookingStatus(StrEnum)`: `CONFIRMED = "confirmed"`, `CANCELLED = "cancelled"`.
- `PetInput(BaseModel)`: `name: str`, `size: PetSize`, `weight_kg: Decimal = Field(gt=0, le=120)`, `vaccinated: bool = True` with `ConfigDict(extra="forbid", str_strip_whitespace=True)`.
- `SitterCreate(BaseModel)` & `SitterResponse(BaseModel)`:
  - `id: str`, `name: str`, `nightly_rate: Decimal`, `extra_pet_rate: Decimal`, `max_concurrent_pets: int = Field(ge=1, le=20)`, `allowed_pet_sizes: list[PetSize]`, `max_pet_weight_kg: Decimal | None = None`, `requires_vaccinated: bool = True`.
  - `@field_validator` to quantize monetary rates to 2 decimal places (`ROUND_HALF_UP`) and reject non-positive `nightly_rate` or negative `extra_pet_rate`.
- `PriceBreakdown(BaseModel)`:
  - `nights: int`, `pet_count: int`, `base_subtotal: Decimal`, `extra_pets_subtotal: Decimal`, `subtotal: Decimal`, `platform_fee: Decimal`, `total: Decimal`, `currency: Literal["USD"] = "USD"`.
- `BookingCreate(BaseModel)`:
  - `sitter_id: str`, `owner_name: str`, `start_date: date`, `end_date: date`, `pets: list[PetInput] = Field(min_length=1, max_length=10)`.
  - `@model_validator(mode="after")` ensuring `end_date > start_date` and `(end_date - start_date).days <= 30`.
- `BookingResponse(BaseModel)`:
  - `id: str`, `sitter_id: str`, `owner_name: str`, `start_date: date`, `end_date: date`, `pets: list[PetInput]`, `status: BookingStatus`, `pricing: PriceBreakdown`, `created_at: datetime`.

---

### Persistence & Concurrency Abstraction

#### [NEW] [store.py](../../../src/app/store.py)
- Define `IdempotencyRecord(dataclass(frozen=True))`: `payload_hash: str`, `booking_id: str`.
- Define `BookingStore(Protocol)`:
  - `sitter_lock(self, sitter_id: str) -> AbstractContextManager[None]`
  - `get_sitter(self, sitter_id: str) -> SitterResponse | None`
  - `list_sitters(self) -> list[SitterResponse]`
  - `create_sitter(self, sitter: SitterResponse) -> SitterResponse`
  - `list_bookings(self, *, sitter_id: str | None = None) -> list[BookingResponse]`
  - `get_booking(self, booking_id: str) -> BookingResponse | None`
  - `save_booking(self, booking: BookingResponse) -> BookingResponse`
  - `get_idempotency_record(self, scoped_key: str) -> IdempotencyRecord | None`
  - `save_idempotency_record(self, scoped_key: str, record: IdempotencyRecord) -> None`
- Implement `InMemoryBookingStore`:
  - Uses a `threading.Lock` guard to lazily allocate per-sitter `threading.Lock` instances (`_sitter_locks[sitter_id]`) so concurrent requests for the same sitter serialize cleanly without blocking unrelated sitters.
  - Provides `with_seed_data()` with 3 realistic sitters (small-dogs-only apartment sitter, large-yard high-capacity sitter, flexible sitter) for immediate `/docs` exploration and tests.
  - Includes concise docstring notes explaining the production mapping:
    - **PostgreSQL**: `SELECT id FROM sitters WHERE id = $1 FOR UPDATE` inside a transaction, `UNIQUE (method, path, sitter_id, idempotency_key)` constraint, and `EXCLUDE USING gist` for single-slot exclusivity.
    - **SQLite**: `BEGIN IMMEDIATE` transaction to serialize writers.

---

### Domain Service Layer

#### [NEW] [booking_service.py](../../../src/app/services/booking_service.py)
- Pure helper functions (easy to unit-test in isolation):
  - `ranges_overlap(start_a: date, end_a: date, start_b: date, end_b: date) -> bool`:
    `start_a < end_b and start_b < end_a` (half-open `[start, end)`).
  - `iter_nights(start_date: date, end_date: date) -> Iterator[date]`: yields each night `d` where `start_date <= d < end_date`.
  - `calculate_pricing(sitter: SitterResponse, start_date: date, end_date: date, pet_count: int, fee_rate: Decimal) -> PriceBreakdown`:
    Explicit formula documented in docstring:
    ```python
    nights = (end_date - start_date).days
    extra_pets = max(0, pet_count - 1)
    base_subtotal = (sitter.nightly_rate * nights).quantize(CENTS, rounding=ROUND_HALF_UP)
    extra_pets_subtotal = (sitter.extra_pet_rate * extra_pets * nights).quantize(
        CENTS, rounding=ROUND_HALF_UP
    )
    subtotal = base_subtotal + extra_pets_subtotal
    platform_fee = (subtotal * fee_rate).quantize(CENTS, rounding=ROUND_HALF_UP)
    total = (subtotal + platform_fee).quantize(CENTS, rounding=ROUND_HALF_UP)
    ```
  - `validate_sitter_constraints(sitter: SitterResponse, pets: list[PetInput]) -> None`:
    checks vaccination requirement, allowed sizes, and max weight per pet; raises `SitterConstraintError` (`422`) on violation.
  - `sitter_matches_filters(sitter: SitterResponse, *, pet_size: PetSize | None, vaccinated: bool | None) -> bool`:
    pure boolean predicate used by `GET /sitters` so non-matching sitters are excluded cleanly without raising `422`.
  - `find_capacity_conflict(sitter: SitterResponse, existing_bookings: list[BookingResponse], start_date: date, end_date: date, requested_pets: int) -> tuple[date, int] | None`:
    computes per-night occupancy across all `CONFIRMED` bookings overlapping `[start_date, end_date)` and returns `(conflict_date, available_slots)` if any night exceeds `sitter.max_concurrent_pets` (reused by both `create_booking` and `list_available_sitters`).
  - `build_idempotency_scope_key(operation: str, sitter_id: str, raw_key: str) -> str`:
    returns `f"{operation}:{sitter_id}:{raw_key}"` (e.g., `POST:/bookings:sitter-1:<key>`) to prevent cross-sitter or cross-endpoint collisions.
  - `fingerprint_booking_payload(payload: BookingCreate) -> str`:
    canonical JSON SHA-256 digest of the full `BookingCreate` payload.
- `BookingService`:
  - `create_booking(payload: BookingCreate, *, idempotency_key: str | None = None, operation: str = "POST:/bookings") -> tuple[BookingResponse, bool]`:
    1. Compute `scoped_key` and `payload_hash` when `idempotency_key` is provided.
    2. Acquire `store.sitter_lock(payload.sitter_id)`:
       - Check scoped idempotency record inside the critical section:
         - If present and `record.payload_hash == payload_hash`: return `(existing_booking, False)`.
         - If present and `record.payload_hash != payload_hash`: raise `IdempotencyConflictError` (`409`).
       - Load sitter (`404` if missing).
       - Validate sitter pet constraints (`422` if violated).
       - Check per-night capacity (`409` if overbooked).
       - Compute `PriceBreakdown`, persist booking, save scoped idempotency record, and return `(booking, True)`.
  - `list_available_sitters(start_date, end_date, pet_count, pet_size, vaccinated)`: filters sitters cleanly using `sitter_matches_filters` and `find_capacity_conflict is None`.

---

### Dependencies, Routers & App Wiring

> [!NOTE]
> **Sync `def` endpoints for lock-backed operations**
> Route handlers in `sitters.py` and `bookings.py` will be defined as synchronous `def` functions (not `async def`). FastAPI automatically executes sync `def` handlers in AnyIO's worker threadpool, so acquiring `threading.Lock` per `sitter_id` inside `InMemoryBookingStore` never blocks the ASGI event loop or deadlocks under Starlette's `TestClient` portal thread.

#### [NEW] [dependencies.py](../../../src/app/dependencies.py)
- `get_store(request: Request) -> BookingStore` reading from `request.app.state.store`.
- `get_booking_service(store: Annotated[BookingStore, Depends(get_store)], settings: Annotated[Settings, Depends(get_settings)]) -> BookingService`.
- Reusable `Annotated` aliases:
  - `BookingServiceDep = Annotated[BookingService, Depends(get_booking_service)]`
  - `IdempotencyKeyHeader = Annotated[str | None, Header(alias="Idempotency-Key", min_length=1, max_length=128)]`

#### [NEW] [sitters.py](../../../src/app/routers/sitters.py)
- `GET /sitters` — optional query params `start_date`, `end_date`, `pet_count` (default `1`), `pet_size`, `vaccinated`. Validates only query param pairing (`start_date` and `end_date` must be provided together with `end_date > start_date`, returning `422` otherwise) and filters non-matching sitters cleanly.
- `GET /sitters/{sitter_id}` — `200` or `404`.
- `POST /sitters` — `201 Created`.

#### [NEW] [bookings.py](../../../src/app/routers/bookings.py)
- `POST /bookings` — default `status_code=status.HTTP_201_CREATED`, documents `200` (idempotent replay), `404`, `409`, `422` in `responses`.
  - Passes `operation=f"{request.method}:{request.url.path}"` to `service.create_booking(...)`.
  - When `created is False`: sets `response.status_code = status.HTTP_200_OK` and `response.headers["X-Idempotent-Replay"] = "true"`.
- `GET /bookings` — optional `sitter_id` filter.
- `GET /bookings/{booking_id}` — `200` or `404`.

#### [MODIFY] [main.py](../../../src/app/main.py)
- Remove unused `Jinja2Templates` / `StaticFiles` setup.
- Initialize `application.state.store = store or InMemoryBookingStore.with_seed_data()` in `create_app(store: BookingStore | None = None)`.
- Call `register_exception_handlers(application)`.
- Include `health.router`, `sitters.router`, and `bookings.router`.

---

### Tests & Documentation

#### [NEW] [conftest.py](../../../tests/conftest.py)
- `app_instance` and `client` fixtures creating a fresh `create_app(store=InMemoryBookingStore.with_seed_data())` and `TestClient` per test so tests never leak state.

#### [NEW] [test_sitters.py](../../../tests/test_sitters.py)
- List seeded sitters, create a sitter (`201`), get missing sitter (`404`).
- Filter available sitters by date range, `pet_count`, `pet_size`, and `vaccinated` — verify non-matching sitters are excluded with `200 OK` (never `422`), while invalid date query params return `422`.

#### [NEW] [test_bookings.py](../../../tests/test_bookings.py)
- **Happy path**: `201 Created`, persisted and retrievable via `GET /bookings/{id}`.
- **Date range edge cases**:
  - Back-to-back bookings `[Jun 1, Jun 4)` and `[Jun 4, Jun 6)` succeed (half-open range).
  - Overlapping bookings within capacity succeed; exceeding `max_concurrent_pets` on a single overlapping night returns `409 Conflict` with structured error details.
  - Non-overlapping bookings on different dates succeed.
- **Validation & Constraints (`422`)**:
  - `end_date <= start_date`, stay > 30 nights, empty pets list, negative/zero weight, extra unexpected fields.
  - Unvaccinated pet or oversized/overweight pet rejected for constrained sitter with `422` (`sitter_constraint_violation`).
- **Monetary accuracy (`Decimal`)**:
  - Exact calculation of `base_subtotal`, `extra_pets_subtotal`, `subtotal`, `platform_fee` (15% applied once to combined subtotal), and `total` with `ROUND_HALF_UP` (including odd-cent rounding cases like `Decimal("33.33") * Decimal("0.15") = Decimal("5.00")`).
- **Scoped Idempotency**:
  - Same `Idempotency-Key` + same sitter + identical payload: first call returns `201 Created`, replay returns `200 OK` with `X-Idempotent-Replay: true`, same booking ID, and does not consume extra capacity.
  - Same `Idempotency-Key` + same sitter + different payload returns `409 Conflict` (`idempotency_conflict`).
  - Same `Idempotency-Key` + different sitter creates an independent `201 Created` booking (no cross-sitter collision).
- **Concurrency**:
  - **Service-level test** with `ThreadPoolExecutor` + `threading.Barrier` forcing N threads to contend for the final capacity slot simultaneously -> exactly 1 booking succeeds, N-1 raise `AvailabilityConflictError`.
  - **HTTP-level test** with `ThreadPoolExecutor` issuing concurrent `POST /bookings` via `TestClient` against sync `def` endpoints -> verifies no deadlock/event-loop contention and exactly 1 `201` + N-1 `409` responses.

#### [MODIFY] [README.md](../../../README.md)
- Quick `uv` commands (`uv sync`, `uv run fastapi dev src/app/main.py`, `uv run pytest`, `uv run ruff check .`).
- Sample PowerShell (`Invoke-RestMethod`) & `curl` requests showing `201` creation and `200` idempotent replay.
- Error & status code convention table (`422` input/policy constraints vs `409` state/capacity/idempotency conflicts vs `404`).
- **30-Minute Live Coding Pacing Guide** (min 0–5 requirements/schemas, 5–12 domain logic, 12–20 routes/DI/errors, 20–27 tests, 27–30 concurrency/DB scaling discussion).
- **Timed Practice Drills** (30 min each):
  1. `POST /bookings/{id}/cancel` with status transition to `CANCELLED`, freeing future capacity, and tiered `Decimal` refund policy.
  2. `PATCH /bookings/{id}` rescheduling without double-counting the booking's own pets.
  3. SQLite-backed `BookingStore` implementation (`BEGIN IMMEDIATE`).
  4. Sitter blackout dates / custom holiday pricing multiplier.

---

## Verification Plan

### Automated Tests
After implementation, run the full check suite with `uv`:
```powershell
uv run pytest -v
uv run ruff check .
uv run ruff format --check .
```
All tests in `tests/test_app.py`, `tests/test_sitters.py`, and `tests/test_bookings.py` must pass, and `ruff` must report zero lint/format issues.

### Manual Verification
1. Start the dev server with `uv run fastapi dev src/app/main.py`.
2. Open `http://127.0.0.1:8000/docs` and verify OpenAPI schemas, status codes (`200`, `201`, `404`, `409`, `422`), and `Idempotency-Key` header documentation.
3. Submit a booking twice with the same `Idempotency-Key` and confirm the first returns `201` and the second returns `200` with `X-Idempotent-Replay: true` and the same booking ID.
