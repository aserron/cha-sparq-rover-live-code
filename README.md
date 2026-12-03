# 🐾 Rover Boarding API — FastAPI Live Coding Practice Repo

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![uv](https://img.shields.io/badge/uv-managed-DE5FE9?logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![Ruff](https://img.shields.io/badge/code%20style-ruff-D7FF64?logo=ruff&logoColor=black)](https://docs.astral.sh/ruff/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

A compact, production-minded **Python 3.12+/3.13 + FastAPI + Pydantic v2** practice repository modeled on a **Rover-like dog boarding & sitting marketplace**, complete with a **12-scenario graded 30-minute live coding drill suite**.

[🚀 Quick Start](#-quick-start-uv) · [🎯 12 Timed Drills](#-12-timed-live-coding-drills) · [📡 API Reference](#-api-reference--sample-requests) · [🚦 Error Contract](#-http-status--error-contract) · [⏱️ Pacing Guide](#️-30-minute-live-coding-pacing-guide) · [📚 Docs](#-documentation--planning-artifacts)

---

## ✨ What This Repo Demonstrates

- **⚡ Modern FastAPI**: App factory (`create_app`), modular `APIRouter`s, `Annotated` + `Depends` / `Header` / `Query`, explicit OpenAPI response schemas, sync `def` handlers for lock-backed services, and structured domain exception handlers.
- **🛡️ Strict Pydantic v2**: `ConfigDict(extra="forbid", str_strip_whitespace=True)`, `StrEnum`, `Field` bounds, `@field_validator` (`Decimal` quantization), and `@model_validator` date-range invariants.
- **📅 Half-Open Date Intervals**: `[start_date, end_date)` semantics supporting same-day check-out / check-in with zero off-by-one ambiguity.
- **📊 Per-Night Peak Capacity**: Night-by-night concurrent pet occupancy accounting (`409 Conflict` returning the exact `conflict_date`).
- **💰 Exact Financial Math**: `decimal.Decimal` with explicit `ROUND_HALF_UP` quantization to `0.01` — zero binary `float`.
- **🔁 Scoped Idempotency**: Optional `Idempotency-Key` header scoped by `(method, path, sitter_id, key)` with canonical SHA-256 payload fingerprinting (`201 Created` → `200 OK` + `X-Idempotent-Replay: true` → `409 Conflict` on mismatch).
- **🔒 Concurrency & Store Abstraction**: `BookingStore` `Protocol` + thread-safe `InMemoryBookingStore` (per-sitter `threading.Lock`) with PostgreSQL (`SELECT ... FOR UPDATE`, `btree_gist`) and SQLite (`BEGIN IMMEDIATE`) production mapping notes.

---

## 🏗️ Architecture

```mermaid
flowchart LR
    Client["🌐 HTTP Client / TestClient"] --> Routers["⚡ Thin Sync Routers\n(health, sitters, bookings)"]
    Routers -->|Annotated Depends| Service["🧠 BookingService\n(booking_service.py)"]
    Service -->|Pure functions| Domain["📐 Decimal Pricing &\nPer-Night Capacity"]
    Service -->|BookingStore Protocol| Store["🗄️ InMemoryBookingStore\n(per-sitter threading.Lock)"]
    Service -.->|DomainError| Handlers["🚨 Exception Handlers\n(404 / 409 / 422 JSON)"]
```

---

## 🚀 Quick Start (`uv`)

### 1. Setup

```powershell
Copy-Item .env.example .env
uv sync
```

### 2. Run Development Server

```powershell
uv run fastapi dev src/app/main.py
```

- Interactive OpenAPI / Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

### 3. Run Tests & Lint Checks

```powershell
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

> [!NOTE]
> **Windows Application Control:** If Windows blocks `.venv\Scripts\pytest.exe`, run `uv run python -m pytest -v` (and `uv run python -m uvicorn app.main:app --app-dir src --reload`).

---

## 🎯 12 Timed Live Coding Drills

Ready to practice under interview conditions? This repo ships with **12 isolated, graded 30-minute drills** (GitHub Epic `#42`, Issues `#43`–`#54`) across 4 tiers:

| Tier | Drills | Focus |
| :--- | :---: | :--- |
| 🐍 **`py-fundamentals`** | `01`–`03` | Half-open date intervals, exact `Decimal` surcharges, pure deterministic capacity audits |
| ⚡ **`fastapi-fundamentals`** | `04`–`06` | Domain exception mapping, paginated/sortable sitter search, strict `PATCH` contracts |
| 🔧 **`fastapi-advanced`** | `07`–`09` | DI & store scoping leaks, `Idempotency-Key` replay guard, observability middleware & uniform error envelopes |
| 🏛️ **`senior-issues`** | `10`–`12` | Cancellation state machines & capacity leaks, atomic rescheduling with rollback, concurrent race conditions |

> [!TIP]
> **Start a drill in 3 commands** — see the full **[Drill Catalog](./docs/drills/README.md)** and **[How to Run a Drill Scenario](./docs/drills/how-to-use-a-drill.md)** playbook:
> ```powershell
> git checkout -b attempt/py-fundamentals-date-nights drill/py-fundamentals-date-nights
> uv run python -m pytest -m grader -v
> # Fix in src/app/..., verify full suite + ruff, then clean up:
> git checkout main && git branch -D attempt/py-fundamentals-date-nights
> ```

<details>
<summary>🧩 Bonus Open-Ended Extension Ideas (Post-Drill Practice)</summary>

1. **Tiered Refund Policy on Cancellation (`POST /bookings/{id}/cancel`)**: Compute deterministic `Decimal` refunds (`100%` if `>= 7` days before `start_date`, `50%` if `2–6` days, `0%` if `< 2` days).
2. **`SqliteBookingStore`**: Implement `BookingStore` backed by `sqlite3` using `BEGIN IMMEDIATE` transactions and `UNIQUE` idempotency keys, swap it into `create_app(store=...)`, and run the entire `pytest` suite unchanged.
3. **Sitter Blackout Dates & Holiday Pricing Multiplier**: Add per-sitter blackout dates (`409`) and a `1.25x` holiday rate multiplier for specific calendar dates.

</details>

---

## 📡 API Reference & Sample Requests

| Method | Endpoint | Status Codes | Description |
| :---: | :--- | :--- | :--- |
| `GET` | `/health` | `200` | Service health check |
| `GET` | `/sitters` | `200`, `422` | List or filter available sitters by dates, `pet_count`, `pet_size`, `vaccinated` |
| `GET` | `/sitters/{sitter_id}` | `200`, `404` | Retrieve a single sitter profile |
| `POST` | `/sitters` | `201`, `422` | Create a new sitter profile |
| `POST` | `/bookings` | `201`, `200`, `404`, `409`, `422` | Create a booking (supports `Idempotency-Key` replay) |
| `GET` | `/bookings` | `200` | List bookings (optional `sitter_id` filter) |
| `GET` | `/bookings/{booking_id}` | `200`, `404` | Retrieve a single booking with `PriceBreakdown` |

<details>
<summary>💻 PowerShell (<code>pwsh</code>) — Create Booking (<code>201</code>) & Idempotent Replay (<code>200</code>)</summary>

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

</details>

<details>
<summary>🐚 <code>curl</code> (macOS / Linux / Git Bash)</summary>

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

</details>

---

## 🚦 HTTP Status & Error Contract

All domain errors return a uniform JSON envelope:

```json
{
  "error": {
    "code": "availability_conflict",
    "message": "Sitter exceeds capacity on 2026-06-11 (requested 2, available 1).",
    "details": { "sitter_id": "sitter-1", "conflict_date": "2026-06-11", "requested": 2, "available": 1 }
  }
}
```

| Status | Meaning | Examples |
| :---: | :--- | :--- |
| **`200 OK`** | Read success or idempotent replay (`X-Idempotent-Replay: true`) | `GET /sitters`, replayed `POST /bookings` |
| **`201 Created`** | New resource persisted | First `POST /bookings`, `POST /sitters` |
| **`404 Not Found`** | Resource ID does not exist | Unknown `sitter_id` or `booking_id` |
| **`409 Conflict`** | Stateful capacity or idempotency conflict | Nightly capacity exceeded (`availability_conflict`), key reused with different payload (`idempotency_conflict`) |
| **`422 Unprocessable`** | Schema validation or sitter policy mismatch | `end_date <= start_date`, extra JSON fields, unvaccinated/oversized/overweight pet (`sitter_constraint_violation`) |

> [!IMPORTANT]
> `GET /sitters` filters out non-matching sitters cleanly with `200 OK` rather than raising `422`. Only malformed query parameters (e.g., `start_date` without `end_date`) return `422`.

---

## 🗂️ Project Layout

```text
├── docs/
│   ├── drills/
│   │   ├── README.md                          # 12-drill catalog & quick start
│   │   ├── how-to-use-a-drill.md              # 30-minute drill protocol & git hygiene
│   │   └── 01-*.md .. 12-*.md                 # Individual enhanced drill briefs
│   └── plans/rover-boarding-api/
│       ├── implementation-plan.md             # Approved technical design document
│       └── walkthrough.md                     # Implementation summary & validation log
├── src/app/
│   ├── config.py                              # Pydantic Settings (platform_fee_rate: Decimal, max_booking_nights)
│   ├── exceptions.py                          # DomainError hierarchy + structured JSON exception handlers
│   ├── schemas.py                             # Pydantic v2 models, StrEnums, Decimal quantization & validators
│   ├── store.py                               # BookingStore Protocol + thread-safe InMemoryBookingStore + seed data
│   ├── dependencies.py                        # Annotated Depends / Header aliases
│   ├── main.py                                # create_app(store=...), exception handlers, router wiring
│   ├── services/
│   │   └── booking_service.py                 # Pure Decimal pricing, per-night capacity, constraints, idempotency
│   └── routers/
│       ├── health.py                          # GET /health
│       ├── sitters.py                         # GET /sitters, GET /sitters/{id}, POST /sitters
│       └── bookings.py                        # POST /bookings, GET /bookings, GET /bookings/{id}
└── tests/
    ├── conftest.py                            # Isolated create_app(store=...) per test
    ├── test_app.py                            # / and /health smoke tests
    ├── test_sitters.py                        # Sitter CRUD & availability/constraint filters
    └── test_bookings.py                       # Happy path, Decimal rounding, 409/422, idempotency, concurrency
```

---

## ⏱️ 30-Minute Live Coding Pacing Guide

| Window | Focus | What to Verbalize |
| :---: | :--- | :--- |
| **0–5 min** | Clarify requirements & define Pydantic v2 schemas | Half-open `[start, end)` dates, `Decimal` for money, `extra="forbid"`, `422` vs `409` boundary |
| **5–12 min** | Implement pure domain functions (`calculate_pricing`, `check_capacity`, constraints) | Why per-night occupancy beats naive overlap count; `ROUND_HALF_UP` once on combined subtotal |
| **12–20 min** | Wire `BookingStore` lock, `BookingService`, DI aliases, and thin routers | Sync `def` handlers for sync locks; scoped `Idempotency-Key` (`method + path + sitter_id + key`) |
| **20–27 min** | Write targeted `pytest` tests (`TestClient` + isolated store) | Happy path, back-to-back boundary, `409` conflict date, `Decimal` odd-cent rounding, idempotency `201`→`200`/`409` |
| **27–30 min** | Production scaling & concurrency discussion | Postgres `SELECT ... FOR UPDATE`, `btree_gist` exclusion constraint, unique idempotency table, outbox/payments |

---

## 📚 Documentation & Planning Artifacts

- 🎯 **[Drill Suite Catalog](./docs/drills/README.md)** — All 12 graded 30-minute live coding drills.
- 📖 **[How to Run a Drill Scenario](./docs/drills/how-to-use-a-drill.md)** — Branch hygiene, pacing windows, and post-mortem workflow.
- 🗺️ **[Implementation Plan](./docs/plans/rover-boarding-api/implementation-plan.md)** — Original approved architecture and design decisions.
- ✅ **[Walkthrough](./docs/plans/rover-boarding-api/walkthrough.md)** — Build summary and verification results.

---

## 📄 License

MIT — see [LICENSE](./LICENSE).
