# 🏛️ Drill 12 — Concurrent Booking Race Condition Under Contention

[← Previous: Drill 11](./11-senior-reschedule-atomic.md) · [Drill Catalog](./README.md) · **Drill 12**

| Field | Value |
| :--- | :--- |
| **Issue / Epic** | `#54` (Epic `#42`) |
| **Tier** | 🏛️ `senior-issues` |
| **Type** | 🏛️ `type-3-senior` |
| **Timebox** | ⏱️ `30 minutes` |
| **Branch** | `drill/senior-concurrent-booking-race` |
| **Target Files** | `src/app/store.py`, `src/app/services/booking_service.py` |
| **Grader** | `tests/grader/test_drill_senior_concurrent_booking_race.py` |

> [!TIP]
> **Start this drill cleanly:**
> ```powershell
> git checkout -b attempt/senior-concurrent-booking-race drill/senior-concurrent-booking-race
> uv run python -m pytest -m grader -v
> ```

---

## 📖 Premise

Under concurrent load, multiple requests frequently race for a sitter's last available boarding slot or retry the same `Idempotency-Key` simultaneously. The booking creation path must serialize critical sections **per `sitter_id`** so overselling and duplicate idempotent creations are impossible, while unrelated sitters remain unblocked.

---

## 🔍 Problem Description

Two concurrency defects introduce a deterministic **check-then-act (TOCTOU) race condition**:

1. `InMemoryBookingStore.sitter_lock` in `src/app/store.py` allocates a brand-new `threading.Lock()` on every call instead of reusing a shared per-sitter lock from `self._sitter_locks` under `self._registry_lock`.
2. `BookingService.create_booking` in `src/app/services/booking_service.py` checks idempotency and capacity *outside* `self._store.sitter_lock(payload.sitter_id)` and only acquires the lock around `save_booking`, allowing concurrent threads to all observe free capacity and oversell the sitter.

```text
Broken (TOCTOU):                      Fixed (Serialized per sitter_id):
T1: read capacity (1 free) ──┐        with sitter_lock(sitter_id):
T2: read capacity (1 free) ──┼─> 2x     1. check idempotency record
T1: save_booking() ──────────┤  OVER    2. load sitter & validate constraints
T2: save_booking() ──────────┘  BOOK    3. list_bookings + check_capacity
                                        4. save_booking + save_idempotency_record
```

---

## 🎯 Requirements & Fixtures

Resolve both store-level locking and service-level critical section scoping:

1. **`InMemoryBookingStore.sitter_lock`**:
   - Maintain a per-sitter lock map (`self._sitter_locks: dict[str, threading.Lock]`) guarded by `self._registry_lock` so all concurrent callers targeting the same `sitter_id` acquire the exact same `Lock` instance.
2. **`BookingService.create_booking`**:
   - Wrap the entire read-check-write critical section (`get_idempotency_record` / mismatch check → `get_sitter` / constraints → `list_bookings` + `check_capacity` → `save_booking` + `save_idempotency_record`) inside `with self._store.sitter_lock(payload.sitter_id):`.
3. **Deterministic Contention Scenarios** (the grader uses an `InstrumentedBookingStore` subclass injecting `0.03s` sleeps inside `list_bookings` and `get_idempotency_record` + `threading.Barrier` to force interleaving):
   - **8 concurrent threads** targeting `sitter-3` (`max_concurrent_pets=1`) → exactly `1` created, `7` `AvailabilityConflictError` (`409`).
   - **8 concurrent threads** targeting `sitter-1` (`max_concurrent_pets=2`) → exactly `2` created, `6` `AvailabilityConflictError`.
   - **6 concurrent threads** with identical `Idempotency-Key` → `1` created (`created=True`), `5` replayed (`created=False`), all returning the exact same `booking.id`.
   - **6 concurrent HTTP `TestClient` requests** against `POST /bookings` → `1` `201 Created`, `5` `409 Conflict`, zero deadlocks.

---

## ✅ Acceptance Checklist

- [ ] `test_concurrent_bookings_single_slot_never_oversell`
- [ ] `test_concurrent_bookings_multi_slot_respect_exact_capacity`
- [ ] `test_concurrent_identical_idempotency_key_creates_once_and_replays`
- [ ] `test_concurrent_http_bookings_no_oversell_or_deadlock`

---

## 🧪 Verification Commands

```powershell
uv run python -m pytest tests/grader/test_drill_senior_concurrent_booking_race.py -v
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

---

<details>
<summary>💡 Hints & Interviewer Follow-Up (open only if stuck or during post-mortem)</summary>

- **Double-check lock creation:** Inside `sitter_lock(self, sitter_id: str)`:
  ```python
  with self._registry_lock:
      lock = self._sitter_locks.setdefault(sitter_id, threading.Lock())
  with lock:
      yield
  ```
  Notice `self._registry_lock` is released *before* acquiring `lock`, so contending on `sitter-1` never blocks `sitter-2`.
- **Production follow-up:** `threading.Lock` only works within a single Python process. Across multiple Uvicorn/Kubernetes replicas, how do you enforce this? *(PostgreSQL `SELECT id FROM sitters WHERE id = $1 FOR UPDATE` inside a transaction, or `pg_advisory_xact_lock(hashtext(sitter_id))`, plus a `UNIQUE` index on `(operation, sitter_id, idempotency_key)`.)*

</details>

---

[← Previous: Drill 11](./11-senior-reschedule-atomic.md) · [Drill Catalog](./README.md) · **Drill 12**
