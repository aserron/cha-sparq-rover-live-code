# 🏛️ Drill 09 — Middleware Correlation ID, Error Envelope & Async Timeout Discipline

[← Previous: Drill 08](./08-fastapi-adv-idempotency.md) · [Drill Catalog](./README.md) · [Next: Drill 10 →](./10-senior-cancel-state-leak.md)

| Field | Value |
| :--- | :--- |
| **Issue / Epic** | `#51` (Epic `#42`) |
| **Tier** | 🔧 `fastapi-advanced` |
| **Type** | 🏛️ `type-3-senior` |
| **Timebox** | ⏱️ `30 minutes` |
| **Branch** | `drill/fastapi-adv-middleware-observability` |
| **Target Files** | `src/app/exceptions.py`, `src/app/main.py` |
| **Grader** | `tests/grader/test_drill_fastapi_adv_middleware_observability.py` |

> [!TIP]
> **Start this drill cleanly:**
> ```powershell
> git checkout -b attempt/fastapi-adv-middleware-observability drill/fastapi-adv-middleware-observability
> uv run python -m pytest -m grader -v
> ```

---

## 📖 Premise

Production FastAPI services need consistent request correlation (`X-Request-ID`), latency timing (`X-Process-Time-Ms`), and a uniform structured `ErrorResponse` envelope across **every** outcome—including domain errors (`404`/`409`/`422`), FastAPI `RequestValidationError` (`422`), and unexpected internal exceptions (`500`)—without leaking internal stack traces or secrets.

---

## 🔍 Problem Description

The observability middleware in `src/app/main.py` and exception handlers in `src/app/exceptions.py` have several gaps:

1. Middleware ignores incoming non-empty `X-Request-ID` headers, always overwrites with a static `"req-static"`, does not store `request.state.request_id`, and omits `X-Process-Time-Ms`.
2. `domain_error_handler` does not populate `ErrorDetail.request_id`.
3. `RequestValidationError` falls back to FastAPI's default `{"detail": [...]}` payload instead of `ErrorResponse(error=ErrorDetail(code="validation_error", ...))` with `request_id`.
4. Unhandled `Exception`s bypass `X-Request-ID` propagation and lack a safe `500` `ErrorResponse` envelope (`code="internal_server_error"`).

---

## 🎯 Requirements & Fixtures

Fix middleware correlation and uniform error handling:

### 1. Correlation ID & Timing Middleware
- Read incoming `X-Request-ID`; if present and non-blank after `.strip()`, reuse it; otherwise generate a valid UUID4 string (`str(uuid4())`).
- Store it on `request.state.request_id`.
- Measure elapsed time with `time.perf_counter()` and set both `X-Request-ID` and `X-Process-Time-Ms` (non-negative numeric string) on every response.
- Ensure unhandled exceptions still return a safe `500` JSON response with the `X-Request-ID` header intact.

### 2. Uniform Error Envelopes (`ErrorResponse`)

| Failure Source | Status | `error.code` | `error.details` | `error.request_id` & `X-Request-ID` |
| :--- | :-: | :--- | :--- | :-: |
| `DomainError` | `exc.status_code` | `exc.code` | `exc.details` | Populated from `request.state.request_id` |
| `RequestValidationError` | `422` | `"validation_error"` | `{"errors": exc.errors()}` | Populated from `request.state.request_id` |
| Unhandled `Exception` | `500` | `"internal_server_error"` | `None` *(no secret/trace leak!)* | Populated from `request.state.request_id` |

> [!CAUTION]
> Never include `str(exc)` or `repr(exc)` in the `500` response body—internal exceptions can contain database URLs, tokens, or stack details.

---

## ✅ Acceptance Checklist

- [ ] `test_echoes_client_request_id_and_generates_uuid4_when_missing_or_blank`
- [ ] `test_attaches_non_negative_process_time_header`
- [ ] `test_domain_404_and_409_errors_include_request_id_in_header_and_body`
- [ ] `test_request_validation_422_uses_uniform_error_envelope_with_request_id`
- [ ] `test_unhandled_500_returns_safe_envelope_with_request_id_and_no_secret_leak`

---

## 🧪 Verification Commands

```powershell
uv run python -m pytest tests/grader/test_drill_fastapi_adv_middleware_observability.py -v
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

---

<details>
<summary>💡 Hints & Interviewer Follow-Up (open only if stuck or during post-mortem)</summary>

- **Starlette middleware & `500` trap:** In Starlette/FastAPI, `ServerErrorMiddleware` sits *outside* user middleware, so an unhandled `Exception` bubbling out of `call_next` can bypass your response header mutation unless you catch `Exception` inside the middleware (or attach headers in an `Exception` handler and set `request.state.request_id` before `call_next`). Also watch out for `jsonable_encoder(exc.errors())` if a Pydantic validation error contains non-JSON-serializable `ctx` values.
- **Production follow-up:** Why is pure ASGI middleware preferred over `BaseHTTPMiddleware` for streaming responses and high-throughput services, and how would you propagate `request_id` into structured logs using `contextvars.ContextVar`?

</details>

---

[← Previous: Drill 08](./08-fastapi-adv-idempotency.md) · [Drill Catalog](./README.md) · [Next: Drill 10 →](./10-senior-cancel-state-leak.md)
