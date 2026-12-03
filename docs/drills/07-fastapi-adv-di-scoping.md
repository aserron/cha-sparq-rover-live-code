# 🐛 Drill 07 — Dependency Override & Lifespan/Store Scoping Leak

[← Previous: Drill 06](./06-fastapi-fund-patch-contract.md) · [Drill Catalog](./README.md) · [Next: Drill 08 →](./08-fastapi-adv-idempotency.md)

| Field | Value |
| :--- | :--- |
| **Issue / Epic** | `#49` (Epic `#42`) |
| **Tier** | 🔧 `fastapi-advanced` |
| **Type** | 🐛 `type-1-bug-fix` |
| **Timebox** | ⏱️ `30 minutes` |
| **Branch** | `drill/fastapi-adv-di-scoping` |
| **Target Files** | `src/app/main.py`, `src/app/dependencies.py` |
| **Grader** | `tests/grader/test_drill_fastapi_adv_di_scoping.py` |

> [!TIP]
> **Start this drill cleanly:**
> ```powershell
> git checkout -b attempt/fastapi-adv-di-scoping drill/fastapi-adv-di-scoping
> uv run python -m pytest -m grader -v
> ```

---

## 📖 Premise

`src/app/main.py` (`create_app`) and `src/app/dependencies.py` (`get_store`, `get_booking_service`, `get_settings`) wire repository and configuration dependencies into FastAPI routers so every test/app instance is isolated and `app.dependency_overrides` cleanly swaps stores or settings.

---

## 🔍 Problem Description

Two scoping/DI bugs cause cross-app state leakage and broken test overrides:

1. `create_app()` in `src/app/main.py` falls back to a module-level singleton `_SHARED_DEFAULT_STORE`, causing separate `create_app()` instances to share mutable bookings and sitters.
2. `get_booking_service` in `src/app/dependencies.py` calls `get_store(request)` and `get_settings()` directly instead of declaring `Depends(get_store)` and `Depends(get_settings)` in its signature, completely bypassing `app.dependency_overrides[get_store]` and `app.dependency_overrides[get_settings]`.

---

## 🎯 Requirements & Fixtures

Fix application store isolation and FastAPI dependency injection wiring:

- **Instance isolation**: Calling `app_a = create_app()` and `app_b = create_app()` must produce completely independent stores (creating a booking on `app_a` must not appear on `app_b`).
- **Store override**: Setting `app.dependency_overrides[get_store] = lambda: InMemoryBookingStore()` must cause `GET /sitters` to return `[]`.
- **Settings override**: Setting `app.dependency_overrides[get_settings] = lambda: Settings(platform_fee_rate=Decimal("0.20"))` must cause a 1-night booking for `sitter-1` (`$55.00`) to charge `platform_fee == "11.00"` (`20%`) instead of `"8.25"` (`15%`).
- **Clean teardown**: Calling `app.dependency_overrides.clear()` must cleanly restore the default store and settings.

---

## ✅ Acceptance Checklist

- [ ] `test_create_app_instances_do_not_share_store_state`
- [ ] `test_dependency_override_get_store_is_honored`
- [ ] `test_dependency_override_get_settings_is_honored`
- [ ] `test_clearing_dependency_overrides_restores_defaults`

---

## 🧪 Verification Commands

```powershell
uv run python -m pytest tests/grader/test_drill_fastapi_adv_di_scoping.py -v
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

---

<details>
<summary>💡 Hints & Interviewer Follow-Up (open only if stuck or during post-mortem)</summary>

- **Why FastAPI's DI graph matters:** `app.dependency_overrides` only intercepts callables declared via `Depends(...)` in FastAPI's dependency tree—direct Python function calls inside a dependency bypass the override table entirely.
- **Production follow-up:** How would you manage an async database connection pool (`asyncpg` / SQLAlchemy `AsyncEngine`) cleanly using FastAPI's `lifespan` context manager + `app.state`?

</details>

---

[← Previous: Drill 06](./06-fastapi-fund-patch-contract.md) · [Drill Catalog](./README.md) · [Next: Drill 08 →](./08-fastapi-adv-idempotency.md)
