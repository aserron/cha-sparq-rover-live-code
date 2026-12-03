# ✨ Drill 11 — Booking Modification / Reschedule with Atomic Rollback

[← Previous: Drill 10](./10-senior-cancel-state-leak.md) · [Drill Catalog](./README.md) · [Next: Drill 12 →](./12-senior-concurrent-booking-race.md)

| Field | Value |
| :--- | :--- |
| **Issue / Epic** | `#53` (Epic `#42`) |
| **Tier** | 🏛️ `senior-issues` |
| **Type** | ✨ `type-2-feat-impl` |
| **Timebox** | ⏱️ `30 minutes` |
| **Branch** | `drill/senior-reschedule-atomic` |
| **Target Files** | `src/app/schemas.py`, `src/app/services/booking_service.py`, `src/app/routers/bookings.py` |
| **Grader** | `tests/grader/test_drill_senior_reschedule_atomic.py` |

> [!TIP]
> **Start this drill cleanly:**
> ```powershell
> git checkout -b attempt/senior-reschedule-atomic drill/senior-reschedule-atomic
> uv run python -m pytest -m grader -v
> ```

---

## 📖 Premise

Pet owners frequently need to reschedule an existing booking (`PATCH /bookings/{booking_id}`) by changing `start_date`, `end_date`, and/or `pets`. Rescheduling must validate the effective date window, sitter pet constraints, and per-night capacity (**excluding the booking's own prior reservation** so shifting a stay by 1 day doesn't self-conflict), recompute `PriceBreakdown`, and commit atomically—leaving the original booking completely untouched if any check fails.

---

## 🔍 Problem Description

`BookingReschedule` and `PATCH /bookings/{booking_id}` are wired at the boundary, while `BookingService.reschedule_booking(booking_id, payload)` raises `NotImplementedError`.

---

## 🎯 Requirements & Fixtures

Implement `BookingService.reschedule_booking(self, booking_id: str, payload: BookingReschedule) -> BookingResponse`:

1. **Lookup**: Fetch booking; raise `NotFoundError` (`404`) if missing.
2. **Lock & re-read**: Acquire `self._store.sitter_lock(booking.sitter_id)` and re-read the booking inside the lock.
3. **State check**: Reject non-`CONFIRMED` bookings (e.g. `CANCELLED`) with `InvalidStateTransitionError` (`409`).
4. **Merge effective fields**:
   - `new_start = payload.start_date or booking.start_date`
   - `new_end = payload.end_date or booking.end_date`
   - `new_pets = payload.pets if payload.pets is not None else booking.pets`
5. **Effective date validation**: Ensure `new_end > new_start` and `(new_end - new_start).days <= max_booking_nights` (raise `DomainError(..., status_code=422, code="invalid_date_range")` on failure).
6. **Sitter constraints**: Call `validate_sitter_constraints(sitter, new_pets)` (`422` on violation).
7. **Self-excluding capacity check**: Call `check_capacity(...)` with:
   ```python
   existing_bookings = [
       b for b in self._store.list_bookings(sitter_id=sitter.id)
       if b.id != booking.id
   ]
   ```
   so the booking does not collide with itself (`409` if another booking overflows capacity).
8. **Atomic commit**: Recompute `pricing = calculate_pricing(...)` and persist the updated `BookingResponse` **only after** all validations succeed.

> [!IMPORTANT]
> **Atomic Rollback Invariant:** If any `409` or `422` error is raised at steps 3–7, the stored booking in `InMemoryBookingStore` must remain **byte-for-byte identical** to its pre-request state (dates, pets, pricing, status).

---

## ✅ Acceptance Checklist

- [ ] `test_reschedule_overlapping_self_shift_succeeds_and_recomputes_pricing`
- [ ] `test_reschedule_pets_recomputes_extra_pet_pricing`
- [ ] `test_reschedule_capacity_conflict_rolls_back_atomically`
- [ ] `test_reschedule_constraint_violation_rolls_back_atomically`
- [ ] `test_reschedule_invalid_effective_date_range_returns_422_without_mutation`
- [ ] `test_reschedule_cancelled_booking_returns_409_and_unknown_returns_404`

---

## 🧪 Verification Commands

```powershell
uv run python -m pytest tests/grader/test_drill_senior_reschedule_atomic.py -v
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

---

<details>
<summary>💡 Hints & Interviewer Follow-Up (open only if stuck or during post-mortem)</summary>

- **Immutable update:** Use `booking.model_copy(update={"start_date": new_start, "end_date": new_end, "pets": new_pets, "pricing": pricing})` rather than mutating fields on `booking` in place—that way an exception before `save_booking(...)` can never leave partial state in memory.
- **Production follow-up:** What if rescheduling also allows changing `sitter_id`? How do you avoid deadlocks when locking two sitters? *(Hint: Always acquire locks in a deterministic canonical order, e.g. `sorted({old_sitter_id, new_sitter_id})`.)*

</details>

---

[← Previous: Drill 10](./10-senior-cancel-state-leak.md) · [Drill Catalog](./README.md) · [Next: Drill 12 →](./12-senior-concurrent-booking-race.md)
