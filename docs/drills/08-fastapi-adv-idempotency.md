# ✨ Drill 08 — Idempotency-Key Replay & Payload Mismatch Guard

[← Previous: Drill 07](./07-fastapi-adv-di-scoping.md) · [Drill Catalog](./README.md) · [Next: Drill 09 →](./09-fastapi-adv-middleware-observability.md)

| Field | Value |
| :--- | :--- |
| **Issue / Epic** | `#50` (Epic `#42`) |
| **Tier** | 🔧 `fastapi-advanced` |
| **Type** | ✨ `type-2-feat-impl` |
| **Timebox** | ⏱️ `30 minutes` |
| **Branch** | `drill/fastapi-adv-idempotency` |
| **Target Files** | `src/app/services/booking_service.py`, `src/app/routers/bookings.py` |
| **Grader** | `tests/grader/test_drill_fastapi_adv_idempotency.py` |

> [!TIP]
> **Start this drill cleanly:**
> ```powershell
> git checkout -b attempt/fastapi-adv-idempotency drill/fastapi-adv-idempotency
> uv run python -m pytest -m grader -v
> ```

---

## 📖 Premise

Network timeouts and client retries on `POST /bookings` must be safe:
- Retrying an **identical** request with the same `Idempotency-Key` returns the original booking (`200 OK` + `X-Idempotent-Replay: true`) without double-booking capacity or creating duplicates.
- Reusing the same key with a **different** payload for the same sitter fails with `409 Conflict` (`idempotency_conflict`).

---

## 🔍 Problem Description

The contract primitives (`IdempotencyConflictError`, `IdempotencyRecord`, `BookingStore.get_idempotency_record` / `save_idempotency_record`, and `IdempotencyKeyHeader`) exist, but idempotency handling is unimplemented in the booking flow:

- `build_idempotency_scope_key` and `fingerprint_booking_payload` in `src/app/services/booking_service.py` raise `NotImplementedError`.
- `BookingService.create_booking` ignores `idempotency_key` and creates duplicate bookings on retry.
- `POST /bookings` in `src/app/routers/bookings.py` always returns `201 Created` without setting `200 OK` or `X-Idempotent-Replay: true` on replay.

---

## 🎯 Requirements & Fixtures

Implement scoped idempotency end-to-end:

1. **Scope key**: `build_idempotency_scope_key(operation, sitter_id, raw_key)` scopes keys by `(operation, sitter_id, raw_key)` (e.g., `f"{operation}:{sitter_id}:{raw_key}"`) so the same `Idempotency-Key` on `sitter-1` vs `sitter-2` does not collide.
2. **Canonical payload fingerprint**: `fingerprint_booking_payload(payload)` produces a deterministic SHA-256 hex digest of `payload.model_dump(mode="json")` with `sort_keys=True` and compact separators so equivalent JSON payloads (different key order, or `"8.5"` vs `"8.50"` quantized `weight_kg`) match, while any semantic change (`end_date`, `owner_name`, `pets`) produces a distinct digest.
3. **Atomic service check**: Under `self._store.sitter_lock(payload.sitter_id)`:
   - Look up `scoped_key`.
   - If present and `record.payload_hash != payload_hash` → raise `IdempotencyConflictError` (`409`).
   - If present and hashes match → return `(existing_booking, False)`.
   - Otherwise create & save the booking, persist `IdempotencyRecord(payload_hash=payload_hash, booking_id=booking.id)`, and return `(booking, True)`.
4. **Router replay response**: When `created` is `False`, set `response.status_code = status.HTTP_200_OK` and `response.headers["X-Idempotent-Replay"] = "true"`.

| Scenario | HTTP Status | `X-Idempotent-Replay` | Side Effect |
| :--- | :-: | :-: | :--- |
| First request with key `K` | `201 Created` | *(absent)* | Creates booking, reserves capacity |
| Retry with key `K`, identical payload | `200 OK` | `"true"` | Returns original booking, no extra capacity used |
| Retry with key `K`, different payload (same sitter) | `409 Conflict` | *(absent)* | Raises `idempotency_conflict` |
| Key `K` on a different sitter | `201 Created` | *(absent)* | Isolated — creates independent booking |
| No `Idempotency-Key` header | `201 Created` | *(absent)* | Normal booking creation |

---

## ✅ Acceptance Checklist

- [ ] `test_first_request_201_and_identical_replay_200_without_double_booking`
- [ ] `test_reused_key_with_different_payload_returns_409_conflict`
- [ ] `test_same_key_across_different_sitters_is_isolated`
- [ ] `test_canonical_payload_normalization_allows_equivalent_decimal_and_key_order_replay`
- [ ] `test_request_without_idempotency_key_creates_normally`

---

## 🧪 Verification Commands

```powershell
uv run python -m pytest tests/grader/test_drill_fastapi_adv_idempotency.py -v
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

---

<details>
<summary>💡 Hints & Interviewer Follow-Up (open only if stuck or during post-mortem)</summary>

- **Canonical JSON hashing:** `json.dumps(payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":")).encode("utf-8")` hashed with `hashlib.sha256(...).hexdigest()`.
- **Production follow-up:** How long should idempotency keys be retained (TTL, e.g. 24h), and how do you handle an in-flight concurrent duplicate request in PostgreSQL (e.g., `INSERT ... ON CONFLICT DO NOTHING` + `409` or wait)?

</details>

---

[← Previous: Drill 07](./07-fastapi-adv-di-scoping.md) · [Drill Catalog](./README.md) · [Next: Drill 09 →](./09-fastapi-adv-middleware-observability.md)
