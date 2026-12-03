# 🐛 Drill 04 — HTTP Status Code & Domain Exception Mapping

[← Previous: Drill 03](./03-py-fundamentals-capacity-ledger.md) · [Drill Catalog](./README.md) · [Next: Drill 05 →](./05-fastapi-fund-sitter-search.md)

| Field | Value |
| :--- | :--- |
| **Issue / Epic** | `#46` (Epic `#42`) |
| **Tier** | ⚡ `fastapi-fundamentals` |
| **Type** | 🐛 `type-1-bug-fix` |
| **Timebox** | ⏱️ `30 minutes` |
| **Branch** | `drill/fastapi-fund-error-mapping` |
| **Target Files** | `src/app/exceptions.py`, `src/app/main.py` |
| **Grader** | `tests/grader/test_drill_fastapi_fund_error_mapping.py` |

> [!TIP]
> **Start this drill cleanly:**
> ```powershell
> git checkout -b attempt/fastapi-fund-error-mapping drill/fastapi-fund-error-mapping
> uv run python -m pytest -m grader -v
> ```

---

## 📖 Premise

`src/app/exceptions.py` defines the domain exception hierarchy (`DomainError`, `NotFoundError`, `AvailabilityConflictError`, `IdempotencyConflictError`, `SitterConstraintError`) and `register_exception_handlers(app)` translates domain errors into structured `ErrorResponse` JSON envelopes (`{"error": {"code": ..., "message": ..., "details": ...}}`).

---

## 🔍 Problem Description

Exception mapping in `src/app/exceptions.py` has drifted from the API contract:

1. `AvailabilityConflictError` returns HTTP `400` instead of `409 Conflict`.
2. `SitterConstraintError` returns HTTP `400` instead of `422 Unprocessable Content`.
3. `IdempotencyConflictError` no longer subclasses `DomainError`, causing an unhandled `500 Internal Server Error` when `Idempotency-Key` payload mismatches occur.
4. `domain_error_handler` returns `{"detail": exc.message, "internal_exception": repr(exc)}`, leaking internal exception representations and breaking the `{"error": {"code", "message", "details"}}` response contract.

---

## 🎯 Requirements & Fixtures

Restore the exact HTTP status codes and structured JSON error contract:

| Exception | HTTP Status | `error.code` | Required Details |
| :--- | :-: | :--- | :--- |
| `NotFoundError` | `404` | `"not_found"` | — (`GET /sitters/missing`, `GET /bookings/missing`) |
| `AvailabilityConflictError` | `409` | `"availability_conflict"` | `error.details["conflict_date"]` |
| `IdempotencyConflictError` | `409` | `"idempotency_conflict"` | — (must subclass `DomainError`) |
| `SitterConstraintError` | `422` | `"sitter_constraint_violation"` | — |

> [!WARNING]
> Response JSON must strictly match `ErrorResponse` (`{"error": {"code": ..., "message": ..., "details": ...}}`) and must **never** expose `"internal_exception"`.

---

## ✅ Acceptance Checklist

- [ ] `test_not_found_returns_404_with_structured_envelope_and_no_leak`
- [ ] `test_capacity_conflict_returns_409_with_conflict_date`
- [ ] `test_sitter_constraint_returns_422_with_structured_error`
- [ ] `test_idempotency_conflict_returns_409_not_500`

---

## 🧪 Verification Commands

```powershell
uv run python -m pytest tests/grader/test_drill_fastapi_fund_error_mapping.py -v
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

---

<details>
<summary>💡 Hints & Interviewer Follow-Up (open only if stuck or during post-mortem)</summary>

- **Why keep domain errors decoupled from FastAPI?** Services raise plain Python `DomainError` subclasses instead of `HTTPException`, keeping business logic testable without an ASGI stack.
- **Production follow-up:** How do `422` (request/policy validation) vs `409` (stateful concurrency/conflict) help API clients decide whether to retry or prompt the user?

</details>

---

[← Previous: Drill 03](./03-py-fundamentals-capacity-ledger.md) · [Drill Catalog](./README.md) · [Next: Drill 05 →](./05-fastapi-fund-sitter-search.md)
