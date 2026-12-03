# 🏛️ Drill 03 — Deterministic Conflict & Capacity Audit on Overlapping Stays

[← Previous: Drill 02](./02-py-fundamentals-decimal-pricing.md) · [Drill Catalog](./README.md) · [Next: Drill 04 →](./04-fastapi-fund-error-mapping.md)

| Field | Value |
| :--- | :--- |
| **Issue / Epic** | `#45` (Epic `#42`) |
| **Tier** | 🐍 `py-fundamentals` |
| **Type** | 🏛️ `type-3-senior` |
| **Timebox** | ⏱️ `30 minutes` |
| **Branch** | `drill/py-fundamentals-capacity-ledger` |
| **Target Files** | `src/app/schemas.py`, `src/app/services/booking_service.py` |
| **Grader** | `tests/grader/test_drill_py_fundamentals_capacity_ledger.py` |

> [!TIP]
> **Start this drill cleanly:**
> ```powershell
> git checkout -b attempt/py-fundamentals-capacity-ledger drill/py-fundamentals-capacity-ledger
> uv run python -m pytest -m grader -v
> ```

---

## 📖 Premise

A sitter has a finite nightly capacity (`max_concurrent_pets`) over any requested date window `[start_date, end_date)`. Operations and availability tooling need a **pure, deterministic domain audit function** that reports per-night occupancy, contributing booking IDs, remaining capacity, and every conflicting date without mutating caller inputs or depending on input ordering.

---

## 🔍 Problem Description

`NightlyOccupancy`, `CapacityAuditReport`, and a flawed `audit_sitter_capacity(...)` exist in the codebase with multiple subtle production defects:

1. Mutates `existing_bookings` in-place via `.sort(...)`.
2. Fails to filter out `CANCELLED` bookings or bookings belonging to other `sitter_id`s.
3. Preserves unsorted input order in `booking_ids` instead of deterministic lexicographical ordering.
4. Stops auditing on the first overloaded night instead of reporting all nights and all `conflict_dates` in `[start_date, end_date)`.
5. Allows negative `remaining_capacity` when existing bookings exceed `max_concurrent_pets` and omits validation for `end_date <= start_date` or `requested_pets < 1`.

---

## 🎯 Requirements & Fixtures

Fix `audit_sitter_capacity(sitter, existing_bookings, start_date, end_date, requested_pets=1) -> CapacityAuditReport`:

- **Validation**: Raise `ValueError` if `end_date <= start_date` or `requested_pets < 1`.
- **Filtering**: Consider only bookings where:
  - `booking.sitter_id == sitter.id`
  - `booking.status == BookingStatus.CONFIRMED`
  - `booking.start_date <= night < booking.end_date`
- **Per-night calculation** (for every `night` in chronological order across `[start_date, end_date)`):
  - `occupied_pets`: sum of `len(b.pets)` for matching bookings on `night`.
  - `remaining_capacity`: `max(0, sitter.max_concurrent_pets - occupied_pets)`.
  - `booking_ids`: `sorted(b.id for b in matching_bookings)`.
  - `exceeds_capacity`: `occupied_pets + requested_pets > sitter.max_concurrent_pets`.
- **Summary fields**:
  - `conflict_dates`: chronological list of nights where `exceeds_capacity` is `True`.
  - `can_accommodate`: `len(conflict_dates) == 0`.
  - `min_remaining_capacity`: `min(n.remaining_capacity for n in nights)`.
- **Immutability & Determinism**: Never mutate `existing_bookings`; passing `bookings` or `list(reversed(bookings))` must produce identical reports.

---

## ✅ Acceptance Checklist

- [ ] `test_audits_all_nights_and_reports_every_conflict_date`
- [ ] `test_ignores_cancelled_and_other_sitter_bookings`
- [ ] `test_does_not_mutate_input_list_and_is_order_independent`
- [ ] `test_boundary_back_to_back_and_validation`

---

## 🧪 Verification Commands

```powershell
uv run python -m pytest tests/grader/test_drill_py_fundamentals_capacity_ledger.py -v
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

---

<details>
<summary>💡 Hints & Interviewer Follow-Up (open only if stuck or during post-mortem)</summary>

- **Pre-filtering optimization:** Filter `existing_bookings` once to active, overlapping bookings for `sitter.id` before iterating nights—clean $O(B + N \cdot B_{\text{active}})$ without touching the input list.
- **Production follow-up:** When does a per-night sweep-line (`+k` on `start_date`, `-k` on `end_date`) outperform iterating every calendar night? *(When windows span months/years rather than ≤ 30 nights.)*

</details>

---

[← Previous: Drill 02](./02-py-fundamentals-decimal-pricing.md) · [Drill Catalog](./README.md) · [Next: Drill 04 →](./04-fastapi-fund-error-mapping.md)
