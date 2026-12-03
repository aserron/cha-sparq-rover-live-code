# ✨ Drill 02 — Exact Decimal Fee & Surcharge Breakdown

[← Previous: Drill 01](./01-py-fundamentals-date-nights.md) · [Drill Catalog](./README.md) · [Next: Drill 03 →](./03-py-fundamentals-capacity-ledger.md)

| Field | Value |
| :--- | :--- |
| **Issue / Epic** | `#44` (Epic `#42`) |
| **Tier** | 🐍 `py-fundamentals` |
| **Type** | ✨ `type-2-feat-impl` |
| **Timebox** | ⏱️ `30 minutes` |
| **Branch** | `drill/py-fundamentals-decimal-pricing` |
| **Target Files** | `src/app/schemas.py`, `src/app/services/booking_service.py` |
| **Grader** | `tests/grader/test_drill_py_fundamentals_decimal_pricing.py` |

> [!TIP]
> **Start this drill cleanly:**
> ```powershell
> git checkout -b attempt/py-fundamentals-decimal-pricing drill/py-fundamentals-decimal-pricing
> uv run python -m pytest -m grader -v
> ```

---

## 📖 Premise

Booking quotes in the Rover marketplace must compute nightly boarding rates, extra-dog charges, holiday night surcharges, and platform service fees using exact `decimal.Decimal` arithmetic with explicit `ROUND_HALF_UP` quantization to 2 decimal places (`0.01`)—**never** binary `float`.

---

## 🔍 Problem Description

`DetailedPriceQuote` has been added to `src/app/schemas.py`, and `calculate_detailed_quote(...)` is stubbed with `NotImplementedError` in `src/app/services/booking_service.py`. Implement `calculate_detailed_quote` to satisfy the exact financial specification below.

---

## 🎯 Requirements & Fixtures

### Function Signature

```python
def calculate_detailed_quote(
    sitter: SitterResponse,
    start_date: date,
    end_date: date,
    pet_count: int,
    fee_rate: Decimal,
    *,
    holiday_dates: frozenset[date] = frozenset(),
    holiday_surcharge_rate: Decimal = Decimal("0.25"),
) -> DetailedPriceQuote:
```

### Specification & Invariants

1. **Strict `Decimal` enforcement**: Raise `TypeError` if `fee_rate` or `holiday_surcharge_rate` is not an instance of `Decimal` (e.g., passing a `float` like `0.15`).
2. **Input validation**: Raise `ValueError` if `end_date <= start_date`, `pet_count < 1`, `fee_rate < Decimal("0")`, or `holiday_surcharge_rate < Decimal("0")`.
3. **Half-open holiday counting**:
   - `nights = (end_date - start_date).days`
   - `holiday_nights = sum(1 for d in iter_nights(start_date, end_date) if d in holiday_dates)` (pickup `end_date` is excluded).
4. **Itemized calculation** — quantize every monetary output with `q(x) = x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)`:
   ```python
   extra_pets = max(0, pet_count - 1)
   base_subtotal = q(sitter.nightly_rate * nights)
   extra_pets_subtotal = q(sitter.extra_pet_rate * extra_pets * nights)
   holiday_surcharge = q(
       (sitter.nightly_rate + sitter.extra_pet_rate * extra_pets)
       * holiday_nights
       * holiday_surcharge_rate
   )
   subtotal = q(base_subtotal + extra_pets_subtotal + holiday_surcharge)
   platform_fee = q(subtotal * fee_rate)
   total = q(subtotal + platform_fee)
   ```

> [!IMPORTANT]
> **Edge cases verified by the grader:**
> - **Half-cent boundary (`ROUND_HALF_UP` vs Python's default `ROUND_HALF_EVEN`)**: `nightly_rate=Decimal("1.00")`, 1 night, 1 pet, `fee_rate=Decimal("0.025")` → `platform_fee == Decimal("0.03")`.
> - **Repeating decimal product**: `nightly_rate=Decimal("33.33")`, 1 night, 1 pet, `fee_rate=Decimal("0.15")` → `platform_fee == Decimal("5.00")`, `total == Decimal("38.33")`.
> - **Checkout on a holiday**: `[2026-07-03, 2026-07-06)` with `holiday_dates={2026-07-04, 2026-07-06}` counts `holiday_nights == 1`.

---

## ✅ Acceptance Checklist

- [ ] `test_standard_quote_without_holidays`
- [ ] `test_holiday_surcharge_respects_half_open_checkout_boundary`
- [ ] `test_round_half_up_half_cent_and_repeating_decimals`
- [ ] `test_rejects_invalid_inputs_and_floats`

---

## 🧪 Verification Commands

```powershell
uv run python -m pytest tests/grader/test_drill_py_fundamentals_decimal_pricing.py -v
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

---

<details>
<summary>💡 Hints & Interviewer Follow-Up (open only if stuck or during post-mortem)</summary>

- **Why `isinstance(x, Decimal)` matters:** In Python, `Decimal("1.00") * 0.15` raises `TypeError`, whereas comparisons or accidental `float` conversions can slip through silently if not validated up front.
- **Production follow-up:** How should money be stored in PostgreSQL (`NUMERIC(10, 2)` vs integer minor units like `cents`) and serialized over JSON (string vs number)?

</details>

---

[← Previous: Drill 01](./01-py-fundamentals-date-nights.md) · [Drill Catalog](./README.md) · [Next: Drill 03 →](./03-py-fundamentals-capacity-ledger.md)
