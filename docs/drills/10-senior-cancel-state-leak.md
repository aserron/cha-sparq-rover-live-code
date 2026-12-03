# 🐛 Drill 10 — Booking Cancellation Capacity Release & State Machine Bug

[← Previous: Drill 09](./09-fastapi-adv-middleware-observability.md) · [Drill Catalog](./README.md) · [Next: Drill 11 →](./11-senior-reschedule-atomic.md)

| Field | Value |
| :--- | :--- |
| **Issue / Epic** | `#52` (Epic `#42`) |
| **Tier** | 🏛️ `senior-issues` |
| **Type** | 🐛 `type-1-bug-fix` |
| **Timebox** | ⏱️ `30 minutes` |
| **Branch** | `drill/senior-cancel-state-leak` |
| **Target Files** | `src/app/services/booking_service.py`, `src/app/routers/bookings.py` |
| **Grader** | `tests/grader/test_drill_senior_cancel_state_leak.py` |

> [!TIP]
> **Start this drill cleanly:**
> ```powershell
> git checkout -b attempt/senior-cancel-state-leak drill/senior-cancel-state-leak
> uv run python -m pytest -m grader -v
> ```

---

## 📖 Premise

Booking cancellations (`POST /bookings/{booking_id}/cancel`) must follow a strict lifecycle state machine and immediately release the booking's nightly pet capacity for future bookings and sitter searches.

```mermaid
stateDiagram-v2
    [*] --> CONFIRMED
    CONFIRMED --> CANCELLED : POST /bookings/{id}/cancel (200 OK, frees capacity)
    CONFIRMED --> COMPLETED
    CANCELLED --> CANCELLED : cancel -> 409 invalid_state_transition
    COMPLETED --> COMPLETED : cancel -> 409 invalid_state_transition
```

---

## 🔍 Problem Description

Two related defects exist in cancellation and capacity accounting:

1. `find_capacity_conflict` in `src/app/services/booking_service.py` counts **all** bookings regardless of `status`, so cancelled bookings continue blocking sitter capacity forever.
2. `BookingService.cancel_booking(booking_id)` mutates `status` to `CANCELLED` without acquiring `self._store.sitter_lock(booking.sitter_id)` and without enforcing state-machine transitions—allowing double-cancellations and cancelling `COMPLETED` bookings instead of raising `InvalidStateTransitionError` (`409`).

---

## 🎯 Requirements & Fixtures

Fix both the capacity leak and the cancellation state machine:

- **Valid transition**: `POST /bookings/{booking_id}/cancel` on a `CONFIRMED` booking returns `200 OK` with `status == "cancelled"`.
- **Immediate capacity release**: Once cancelled, another client can immediately book the freed dates on `sitter-3` (`max_concurrent_pets=1`) and `GET /sitters` includes `sitter-3` for those dates again.
- **Double-cancel guard**: Cancelling an already `CANCELLED` booking returns `409 Conflict` with `error.code == "invalid_state_transition"`.
- **Completed guard**: Cancelling a `COMPLETED` booking returns `409 Conflict` with `error.code == "invalid_state_transition"` and leaves its stored status as `"completed"`.
- **Missing booking**: Cancelling an unknown `booking_id` returns `404 Not Found` (`not_found`).
- **TOCTOU safety**: State transition and persistence in `cancel_booking` must execute under `self._store.sitter_lock(booking.sitter_id)` and **re-read the booking inside the lock** before validating its status.

---

## ✅ Acceptance Checklist

- [ ] `test_cancel_confirmed_booking_transitions_to_cancelled`
- [ ] `test_cancel_releases_capacity_for_new_bookings_and_sitter_search`
- [ ] `test_double_cancel_returns_409_invalid_state_transition`
- [ ] `test_cancel_completed_booking_returns_409_and_preserves_status`
- [ ] `test_cancel_unknown_booking_returns_404`

---

## 🧪 Verification Commands

```powershell
uv run python -m pytest tests/grader/test_drill_senior_cancel_state_leak.py -v
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

---

<details>
<summary>💡 Hints & Interviewer Follow-Up (open only if stuck or during post-mortem)</summary>

- **TOCTOU pattern:** Read `booking` once to discover `booking.sitter_id` (404 if missing), acquire `with self._store.sitter_lock(booking.sitter_id):`, then re-fetch `current = self._store.get_booking(booking_id)` inside the lock before checking `current.status != BookingStatus.CONFIRMED`.
- **Production follow-up:** In SQL, how can you implement this state transition atomically without even holding a sitter-wide lock? *(Hint: `UPDATE bookings SET status = 'cancelled' WHERE id = $1 AND status = 'confirmed' RETURNING *` — if 0 rows affected, inspect current status to distinguish `404` vs `409`.)*

</details>

---

[← Previous: Drill 09](./09-fastapi-adv-middleware-observability.md) · [Drill Catalog](./README.md) · [Next: Drill 11 →](./11-senior-reschedule-atomic.md)
