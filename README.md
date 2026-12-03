# Rover Boarding API — FastAPI Live Coding Practice Repo

A compact, modern **Python 3.12+/3.13 + FastAPI + Pydantic v2** practice repository modeled on a Rover-like dog boarding & sitting marketplace, built for a **30-minute backend live coding interview**.

## What This Repo Demonstrates

- **Modern FastAPI**: app factory (`create_app`), `APIRouter`, `Annotated` + `Depends` / `Header` / `Query`, explicit OpenAPI responses, sync `def` handlers for lock-backed operations, and structured domain exception handlers.
- **Pydantic v2**: `ConfigDict(extra="forbid", str_strip_whitespace=True)`, `StrEnum`, `Field`, `@field_validator` (`Decimal` quantization), and `@model_validator`.
- **Rover Domain Fundamentals**:
  - Half-open date intervals `[start_date, end_date)` supporting same-day checkout/check-in.
  - Per-night peak concurrent pet capacity checks (`409 Conflict` with exact `conflict_date`).
  - Exact monetary calculations using `decimal.Decimal` (`ROUND_HALF_UP`, zero `float`).
  - Optional `Idempotency-Key` header scoped by `(method, path, sitter_id, key)` with SHA-256 payload fingerprinting (`201 Created` -> `200 OK` + `X-Idempotent-Replay: true` -> `409 Conflict` on mismatch).
  - Clean `BookingStore` `Protocol` + thread-safe `InMemoryBookingStore` (per-sitter `threading.Lock`) with PostgreSQL / SQLite production mapping notes.

---

## Quick Start (`uv`)

### Setup

```powershell
Copy-Item .env.example .env
uv sync
```

### Run Development Server

```powershell
uv run fastapi dev src/app/main.py
```

Open interactive Swagger docs at `http://127.0.0.1:8000/docs` and health check at `http://127.0.0.1:8000/health`.

### Run Tests & Checks

```powershell
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

> **Windows note**: If Windows Application Control blocks `.venv\Scripts\pytest.exe`, use `uv run python -m pytest -v` (or `uv run python -m uvicorn app.main:app --app-dir src --reload`).

---

## Sample Requests

### Create a Booking (`201 Created`) & Idempotent Replay (`200 OK`)

**PowerShell (`pwsh`)**
```powershell
$body = @{
    sitter_id  = "sitter-1"
    owner_name = "Alex Rivera"
    start_date = "2026-06-10"
    end_date   = "2026-06-13"
    pets       = @(
        @{ name = "Biscuit"; size = "small"; weight_kg = "8.5"; vaccinated = $true }
    )
} | ConvertTo-Json -Depth 4

# First call -> 201 Created
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/bookings `
  -Headers @{ "Idempotency-Key" = "demo-key-1" } `
  -ContentType "application/json" -Body $body

# Retry with same key -> 200 OK + X-Idempotent-Replay: true
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/bookings `
  -Headers @{ "Idempotency-Key" = "demo-key-1" } `
  -ContentType "application/json" -Body $body
```

**`curl` (macOS / Linux / Git Bash)**
```bash
curl -i -X POST http://127.0.0.1:8000/bookings \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: demo-key-1" \
  -d '{
    "sitter_id": "sitter-1",
    "owner_name": "Alex Rivera",
    "start_date": "2026-06-10",
    "end_date": "2026-06-13",
    "pets": [{"name": "Biscuit", "size": "small", "weight_kg": "8.5", "vaccinated": true}]
  }'
```

---

## HTTP Status & Error Contract

All domain errors return `{"error": {"code": "...", "message": "...", "details": {...}}}`:

| Status | Meaning in This API | Examples |
| :--- | :--- | :--- |
| `200 OK` | Read success or idempotent replay (`X-Idempotent-Replay: true`) | `GET /sitters`, replayed `POST /bookings` |
| `201 Created` | New resource persisted | First `POST /bookings`, `POST /sitters` |
| `404 Not Found` | Resource ID does not exist | Unknown `sitter_id` or `booking_id` |
| `409 Conflict` | Stateful capacity or idempotency conflict | Nightly capacity exceeded (`availability_conflict`), key reused with different payload (`idempotency_conflict`) |
| `422 Unprocessable Content` | Input validation or sitter policy mismatch | `end_date <= start_date`, extra JSON fields, unvaccinated/oversized/overweight pet (`sitter_constraint_violation`) |

> Note: `GET /sitters` filters out non-matching sitters cleanly (`200 OK`) rather than raising `422`.

---

## Compact Project Layout

```text
src/app/
├── config.py                   # Pydantic Settings (platform_fee_rate: Decimal, max_booking_nights)
├── exceptions.py               # DomainError hierarchy + structured JSON exception handlers
├── schemas.py                  # Pydantic v2 models, StrEnums, Decimal quantization & date validators
├── store.py                    # BookingStore Protocol + thread-safe InMemoryBookingStore + seed data
├── dependencies.py             # Annotated Depends / Header aliases
├── main.py                     # create_app(store=...), exception handlers, router registration
├── services/
│   └── booking_service.py      # Pure Decimal pricing, per-night capacity, constraint checks, idempotency
└── routers/
    ├── health.py               # GET /health
    ├── sitters.py              # GET /sitters, GET /sitters/{id}, POST /sitters
    └── bookings.py             # POST /bookings, GET /bookings, GET /bookings/{id}
tests/
├── conftest.py                 # Isolated create_app(store=...) per test
├── test_app.py                 # / and /health smoke tests
├── test_sitters.py             # Sitter CRUD and availability/constraint filters
└── test_bookings.py            # Happy path, Decimal rounding, 409/422, idempotency, concurrency
```

---

## 30-Minute Live Coding Pacing Guide

| Window | Focus | What to Verbalize |
| :--- | :--- | :--- |
| **0–5 min** | Clarify requirements & define Pydantic v2 schemas | Half-open `[start, end)` dates, `Decimal` for money, `extra="forbid"`, `422` vs `409` boundary |
| **5–12 min** | Implement pure domain functions (`calculate_pricing`, `check_capacity`, constraints) | Why per-night occupancy beats naive overlap count; `ROUND_HALF_UP` once on combined subtotal |
| **12–20 min** | Wire `BookingStore` lock, `BookingService`, DI aliases, and thin routers | Sync `def` handlers for sync locks; scoped `Idempotency-Key` (`method + path + sitter_id + key`) |
| **20–27 min** | Write targeted `pytest` tests (`TestClient` + isolated store) | Happy path, back-to-back boundary, `409` conflict date, `Decimal` odd-cent rounding, idempotency `201`->`200`/`409` |
| **27–30 min** | Production scaling & concurrency discussion | Postgres `SELECT ... FOR UPDATE`, `btree_gist` exclusion constraint, unique idempotency table, outbox/payments |

---

## Timed Practice Drills (30 min each)

Set a 30-minute timer and branch off `main` to practice each extension:

1. **Drill #1 — Booking Cancellation & Tiered Refund Policy (`POST /bookings/{id}/cancel`)**:
   - Transition `CONFIRMED` -> `CANCELLED` (reject double-cancel with `409`), immediately free capacity on future nights, and compute a deterministic `Decimal` refund (`100%` if `>= 7` days before `start_date`, `50%` if `2–6` days, `0%` if `< 2` days).
2. **Drill #2 — Rescheduling (`PATCH /bookings/{id}`)**:
   - Allow updating `start_date`, `end_date`, or `pets` under `sitter_lock`, excluding the booking's own current pets from the capacity calculation so it doesn't conflict with itself, and recomputing `PriceBreakdown`.
3. **Drill #3 — `SqliteBookingStore`**:
   - Implement `BookingStore` backed by `sqlite3` using `BEGIN IMMEDIATE` transactions and `UNIQUE` idempotency keys, then swap it into `create_app(store=...)` and verify the entire `pytest` suite passes unchanged.
4. **Drill #4 — Sitter Blackout Dates & Holiday Pricing Multiplier**:
   - Add per-sitter blackout dates (`409`) and a `1.25x` holiday rate multiplier for specific calendar dates using `Decimal` per-night pricing.

## License

MIT (see [LICENSE](LICENSE)).
