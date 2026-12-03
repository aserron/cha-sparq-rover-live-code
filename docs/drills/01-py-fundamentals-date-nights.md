# 🐛 Drill 01 — Half-Open Date Range & Night Count Off-by-One

[← Drill Catalog](./README.md) · **Drill 01** · [Next: Drill 02 →](./02-py-fundamentals-decimal-pricing.md)

| Field | Value |
| :--- | :--- |
| **Issue / Epic** | `#43` (Epic `#42`) |
| **Tier** | 🐍 `py-fundamentals` |
| **Type** | 🐛 `type-1-bug-fix` |
| **Timebox** | ⏱️ `30 minutes` |
| **Branch** | `drill/py-fundamentals-date-nights` |
| **Target Files** | `src/app/services/booking_service.py`, `src/app/schemas.py` |
| **Grader** | `tests/grader/test_drill_py_fundamentals_date_nights.py` |

> [!TIP]
> **Start this drill cleanly:**
> ```powershell
> git checkout -b attempt/py-fundamentals-date-nights drill/py-fundamentals-date-nights
> uv run python -m pytest -m grader -v
> ```

---

## 📖 Premise

In the Rover dog boarding marketplace, every stay is modeled as a **half-open date interval `[start_date, end_date)`** where drop-off occurs on `start_date` (**inclusive**) and pick-up occurs on `end_date` (**exclusive**).

Because check-out and check-in can happen on the same calendar day, back-to-back stays must **not** collide, and the number of nights billed must equal `(end_date - start_date).days`.

```text
July:   1     2     3     4     5
Stay A: [===========)              -> nights: Jul 1, Jul 2  (2 nights)
Stay B:             [===========)  -> nights: Jul 3, Jul 4  (2 nights, NO conflict)
Stay C:       [===========)        -> overlaps Stay A on Jul 2 (409 Conflict)
```

---

## 🔍 Problem Description

Off-by-one boundary defects were introduced across date-interval helpers and schema validation:

1. `ranges_overlap(start_a, end_a, start_b, end_b)` treats intervals as closed `[start, end]`, causing adjacent stays sharing a checkout/checkin boundary date to falsely collide.
2. `iter_nights(start_date, end_date)` yields `end_date` as an occupied night.
3. `calculate_pricing(...)` overcounts `nights` by `+1`.
4. `find_capacity_conflict(...)` checks `booking.start_date <= night <= booking.end_date`, counting checkout day as occupied.
5. `BookingCreate.validate_date_range` allows zero-night stays (`end_date == start_date`) instead of rejecting them with `422`.

---

## 🎯 Requirements & Fixtures

Restore exact half-open `[start_date, end_date)` semantics across the domain layer and schema validator:

- **Seeded sitter**: `sitter-3` — Hannah Patel (`max_concurrent_pets=1`, `nightly_rate=45.00`, `extra_pet_rate=20.00`, `allowed_pet_sizes=["small", "medium", "large"]`, `max_pet_weight_kg=40.00`, `requires_vaccinated=False`).
- **Adjacent stays**: `[2026-07-01, 2026-07-03)` and `[2026-07-03, 2026-07-05)` must both succeed (`201 Created`) on `sitter-3`.
- **Overlapping stay**: `[2026-07-02, 2026-07-04)` against `[2026-07-01, 2026-07-03)` must return `409 Conflict` with `error.details.conflict_date == "2026-07-02"`.
- **Single-night stay**: `[2026-07-01, 2026-07-02)` has `nights == 1`, and `iter_nights` yields `[date(2026, 7, 1)]`.
- **Zero-night stay**: `start_date == end_date` (`2026-07-01` to `2026-07-01`) must fail `BookingCreate` validation and return `422` via `POST /bookings`.

---

## ✅ Acceptance Checklist

- [ ] `test_adjacent_half_open_ranges_do_not_overlap`
- [ ] `test_iter_nights_yields_exact_half_open_nights`
- [ ] `test_calculate_pricing_counts_exact_nights`
- [ ] `test_same_day_start_and_end_date_rejected`
- [ ] `test_back_to_back_bookings_succeed_and_overlap_conflicts`

---

## 🧪 Verification Commands

```powershell
uv run python -m pytest tests/grader/test_drill_py_fundamentals_date_nights.py -v
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

---

<details>
<summary>💡 Hints & Interviewer Follow-Up (open only if stuck or during post-mortem)</summary>

- **Half-open overlap formula:** Two half-open intervals `[a, b)` and `[c, d)` overlap if and only if `a < d and c < b`.
- **Production follow-up:** In PostgreSQL, how would you enforce half-open date ranges natively at the database layer? *(Hint: `daterange(start_date, end_date, '[)')` with `&&` and a `btree_gist` exclusion constraint.)*

</details>

---

[← Drill Catalog](./README.md) · **Drill 01** · [Next: Drill 02 →](./02-py-fundamentals-decimal-pricing.md)
