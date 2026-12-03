# 🏛️ Drill 06 — Request Validation, Partial Updates & Contract Backward Compatibility

[← Previous: Drill 05](./05-fastapi-fund-sitter-search.md) · [Drill Catalog](./README.md) · [Next: Drill 07 →](./07-fastapi-adv-di-scoping.md)

| Field | Value |
| :--- | :--- |
| **Issue / Epic** | `#48` (Epic `#42`) |
| **Tier** | ⚡ `fastapi-fundamentals` |
| **Type** | 🏛️ `type-3-senior` |
| **Timebox** | ⏱️ `30 minutes` |
| **Branch** | `drill/fastapi-fund-patch-contract` |
| **Target Files** | `src/app/schemas.py`, `src/app/services/booking_service.py`, `src/app/routers/sitters.py` |
| **Grader** | `tests/grader/test_drill_fastapi_fund_patch_contract.py` |

> [!TIP]
> **Start this drill cleanly:**
> ```powershell
> git checkout -b attempt/fastapi-fund-patch-contract drill/fastapi-fund-patch-contract
> uv run python -m pytest -m grader -v
> ```

---

## 📖 Premise

Updating a sitter profile via `PATCH /sitters/{sitter_id}` requires strict partial-update semantics in Pydantic v2:
- **Omitted fields** preserve existing values.
- **Explicit `null`** clears nullable fields (`max_pet_weight_kg`) while rejecting `null` on non-nullable fields with `422`.
- **Unknown extra keys** are rejected (`422`).
- **Cross-field invariants** must hold against the merged post-patch state.

---

## 🔍 Problem Description

A naive `SitterUpdate` schema and `BookingService.update_sitter` + `PATCH /sitters/{sitter_id}` endpoint have been added with contract bugs:

1. `SitterUpdate` lacks `ConfigDict(extra="forbid", str_strip_whitespace=True)`, field constraints, `Decimal` quantization (`0.01`, `ROUND_HALF_UP`), and `allowed_pet_sizes` deduplication.
2. `BookingService.update_sitter` uses `payload.model_dump(exclude_none=True)` instead of `exclude_unset=True`, silently ignoring `{"max_pet_weight_kg": null}` and failing to reject explicit `null` on required fields (`name`, `nightly_rate`, `extra_pet_rate`, `max_concurrent_pets`, `allowed_pet_sizes`, `requires_vaccinated`).
3. Cross-field invariant `effective_extra_pet_rate <= effective_nightly_rate` is never enforced.

---

## 🎯 Requirements & Fixtures

Fix `SitterUpdate` and `BookingService.update_sitter` to satisfy the `PATCH /sitters/{sitter_id}` contract:

1. **Omitted vs Explicit `null`**:
   - Use `payload.model_dump(exclude_unset=True)` so only fields present in the JSON body are applied.
   - `{"max_pet_weight_kg": null}` must set `sitter.max_pet_weight_kg = None`.
   - Explicit `null` on `name`, `nightly_rate`, `extra_pet_rate`, `max_concurrent_pets`, `allowed_pet_sizes`, or `requires_vaccinated` must return `422`.
2. **Strict Schema & Quantization**:
   - Reject extra unknown fields with `422` (`extra="forbid"`).
   - Quantize `nightly_rate`, `extra_pet_rate`, and `max_pet_weight_kg` (when non-null) to `Decimal("0.01")` using `ROUND_HALF_UP`.
   - Enforce the same bounds as `SitterCreate`:
     - `0 < nightly_rate <= 10000`
     - `0 <= extra_pet_rate <= 10000`
     - `1 <= max_concurrent_pets <= 20`
     - `0 < max_pet_weight_kg <= 120` (when non-null)
     - `allowed_pet_sizes` non-empty and deduplicated
3. **Cross-Field Invariant & Errors**:
   - After merging updates with existing sitter values, if `updated.extra_pet_rate > updated.nightly_rate`, reject with `422` (`DomainError(..., status_code=422)` or `SitterConstraintError` / validation error).
   - Unknown `sitter_id` returns `404` (`NotFoundError`).

---

## ✅ Acceptance Checklist

- [ ] `test_patch_preserves_omitted_fields_and_quantizes_decimals`
- [ ] `test_patch_explicit_null_clears_nullable_max_pet_weight_kg`
- [ ] `test_patch_explicit_null_on_required_fields_returns_422`
- [ ] `test_patch_extra_unknown_field_returns_422`
- [ ] `test_patch_enforces_effective_extra_pet_rate_le_nightly_rate`
- [ ] `test_patch_unknown_sitter_returns_404`

---

## 🧪 Verification Commands

```powershell
uv run python -m pytest tests/grader/test_drill_fastapi_fund_patch_contract.py -v
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

---

<details>
<summary>💡 Hints & Interviewer Follow-Up (open only if stuck or during post-mortem)</summary>

- **`exclude_unset=True` trick:** Check `payload.model_fields_set` (or `updates = payload.model_dump(exclude_unset=True)`): if any non-nullable field is in `updates` with value `None`, raise a `422` error (or enforce it in a `@model_validator` using `self.model_fields_set`).
- **Production follow-up:** How do `PATCH` (RFC 7396 JSON Merge Patch) and `PUT` (full replacement) differ when evolving public APIs without breaking older clients?

</details>

---

[← Previous: Drill 05](./05-fastapi-fund-sitter-search.md) · [Drill Catalog](./README.md) · [Next: Drill 07 →](./07-fastapi-adv-di-scoping.md)
