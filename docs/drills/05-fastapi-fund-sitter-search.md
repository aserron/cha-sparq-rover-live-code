# ✨ Drill 05 — Sitter Availability & Filtering Endpoint

[← Previous: Drill 04](./04-fastapi-fund-error-mapping.md) · [Drill Catalog](./README.md) · [Next: Drill 06 →](./06-fastapi-fund-patch-contract.md)

| Field | Value |
| :--- | :--- |
| **Issue / Epic** | `#47` (Epic `#42`) |
| **Tier** | ⚡ `fastapi-fundamentals` |
| **Type** | ✨ `type-2-feat-impl` |
| **Timebox** | ⏱️ `30 minutes` |
| **Branch** | `drill/fastapi-fund-sitter-search` |
| **Target Files** | `src/app/schemas.py`, `src/app/services/booking_service.py`, `src/app/routers/sitters.py` |
| **Grader** | `tests/grader/test_drill_fastapi_fund_sitter_search.py` |

> [!TIP]
> **Start this drill cleanly:**
> ```powershell
> git checkout -b attempt/fastapi-fund-sitter-search drill/fastapi-fund-sitter-search
> uv run python -m pytest -m grader -v
> ```

---

## 📖 Premise

Pet owners searching the Rover marketplace need a paginated, sortable sitter search endpoint (`GET /sitters/search`) that filters sitters by date-range capacity `[start_date, end_date)`, pet count, pet size, vaccination policy, and maximum nightly rate.

---

## 🔍 Problem Description

`SitterSearchResponse` is defined in `src/app/schemas.py` and `BookingService.search_sitters(...)` is stubbed in `src/app/services/booking_service.py` with `NotImplementedError`, while the `GET /sitters/search` route is not yet wired in `src/app/routers/sitters.py`.

> [!WARNING]
> **Route Ordering Trap:** Because `src/app/routers/sitters.py` defines `GET /sitters/{sitter_id}`, `GET /sitters/search` **must** be registered **before** `GET /sitters/{sitter_id}`—otherwise FastAPI will match `"search"` as a `sitter_id` and return `404`.

---

## 🎯 Requirements & Fixtures

Implement `BookingService.search_sitters` and `GET /sitters/search`:

### Query Parameters

| Parameter | Type / Constraint | Behavior |
| :--- | :--- | :--- |
| `start_date`, `end_date` | `date \| None = None` | Must either both be omitted or both provided with `end_date > start_date` (otherwise `422`) |
| `pet_count` | `int = Query(1, ge=1, le=10)` | Filters sitters with enough per-night capacity (or `max_concurrent_pets >= pet_count`) |
| `pet_size` | `PetSize \| None = None` | Filters sitters supporting the requested size |
| `max_nightly_rate` | `Decimal \| None = Query(None, gt=0)` | Keeps sitters with `nightly_rate <= max_nightly_rate` |
| `vaccinated` | `bool \| None = None` | `false` excludes sitters with `requires_vaccinated=True` |
| `sort_by` | `Literal["nightly_rate", "max_concurrent_pets", "name"] = "nightly_rate"` | Primary sort key |
| `limit` | `int = Query(10, ge=1, le=50)` | Page size |
| `offset` | `int = Query(0, ge=0)` | Pagination offset |

### Sorting & Pagination Contract
- **Deterministic tie-breaking** by `sitter.id` ascending (e.g., `sort_by="nightly_rate"` sorts by `(s.nightly_rate, s.id)`).
- `total` reflects total matching sitters **before** slicing `[offset : offset + limit]`.
- Return `SitterSearchResponse(items=..., total=..., limit=..., offset=...)`.

### Seeded Sitters Reference

| Sitter ID | Name | Nightly Rate | Max Pets | Allowed Sizes | Requires Vaccinated |
| :--- | :--- | :---: | :-: | :--- | :-: |
| `sitter-3` | Hannah Patel | `$45.00` | `1` | `small`, `medium`, `large` | `False` |
| `sitter-1` | Maya Lin | `$55.00` | `2` | `small`, `medium` | `True` |
| `sitter-2` | Carlos Mendez | `$70.00` | `4` | `small`, `medium`, `large`, `giant` | `True` |

---

## ✅ Acceptance Checklist

- [ ] `test_default_search_sorted_by_nightly_rate`
- [ ] `test_search_filters_rate_size_vaccination_and_pet_count`
- [ ] `test_search_filters_availability_over_half_open_window`
- [ ] `test_search_pagination_and_sorting`
- [ ] `test_search_rejects_invalid_query_params_with_422`
- [ ] `test_get_sitter_by_id_still_works`

---

## 🧪 Verification Commands

```powershell
uv run python -m pytest tests/grader/test_drill_fastapi_fund_sitter_search.py -v
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

---

<details>
<summary>💡 Hints & Interviewer Follow-Up (open only if stuck or during post-mortem)</summary>

- **Clean filtering vs `422`:** A sitter failing a filter predicate (rate, size, vaccination, capacity) is simply excluded from `items` (`200 OK`); only malformed query parameters (e.g. `start_date` without `end_date`, `limit=0`, `max_nightly_rate=-5`) return `422`.
- **Production follow-up:** Why does `OFFSET` pagination degrade on large result sets, and how would you switch to keyset/cursor pagination while preserving `(nightly_rate, id)` ordering?

</details>

---

[← Previous: Drill 04](./04-fastapi-fund-error-mapping.md) · [Drill Catalog](./README.md) · [Next: Drill 06 →](./06-fastapi-fund-patch-contract.md)
