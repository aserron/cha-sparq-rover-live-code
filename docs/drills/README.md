# 🐾 Rover FastAPI — 30-Minute Live Coding Drill Suite

Welcome to the **Rover Boarding API** timed practice suite (Epic `#42`, Issues `#43`–`#54`).  
This directory contains **12 self-contained, 30-minute backend engineering drills** built on Python 3.12+/3.13, FastAPI, Pydantic v2, `uv`, `pytest`, and `ruff`.

> [!IMPORTANT]
> **New here?** Read the full [How to Run a Drill Scenario](./how-to-use-a-drill.md) playbook first for git branch hygiene, pacing windows, and post-mortem steps.

---

## 🎯 Why This Suite Exists

Live coding interviews rarely fail because of syntax—they fail under time pressure on **boundary conditions, financial precision, API contract discipline, DI scoping, and concurrency**.

Every drill in this suite mirrors a realistic Rover dog-boarding engineering task:
- **Isolated branch (`drill/<tier>-<slug>`)** branched cleanly off `main`.
- **Real starting defect or unimplemented stub** — never pre-solved.
- **Objective `@pytest.mark.grader` suite** in `tests/grader/` that starts **red** and turns **green** only when every invariant holds.
- **Zero-regression bar** — both the drill grader and the full baseline test suite + `ruff` must pass.

---

## 🧭 Difficulty Tiers & Challenge Types

| Tier | Focus Area |
| :--- | :--- |
| 🐍 **`py-fundamentals`** | Half-open date intervals, exact `Decimal` (`ROUND_HALF_UP`), pure immutable domain audits |
| ⚡ **`fastapi-fundamentals`** | Domain exception mapping, paginated/sortable search routes, strict Pydantic v2 `PATCH` contracts |
| 🔧 **`fastapi-advanced`** | App/store DI isolation & overrides, scoped `Idempotency-Key` replay, observability middleware & uniform error envelopes |
| 🏛️ **`senior-issues`** | Cancellation state machines & capacity leaks, atomic rescheduling with rollback, per-sitter concurrency race conditions |

| Icon | Type | What You Do |
| :---: | :--- | :--- |
| 🐛 | `bug-fix` | Diagnose and fix subtle production defects in existing code |
| ✨ | `feat-impl` | Implement a stubbed domain or API feature to an exact contract |
| 🏛️ | `senior` | Resolve cross-cutting architectural, contract, or concurrency flaws |

---

## 📋 Drill Catalog

| # | Drill | Tier | Type | Issue | Branch |
| :-: | :--- | :--- | :---: | :-: | :--- |
| **01** | [Half-Open Date Range & Night Count Off-by-One](./01-py-fundamentals-date-nights.md) | 🐍 `py-fundamentals` | 🐛 `bug-fix` | `#43` | `drill/py-fundamentals-date-nights` |
| **02** | [Exact Decimal Fee & Surcharge Breakdown](./02-py-fundamentals-decimal-pricing.md) | 🐍 `py-fundamentals` | ✨ `feat-impl` | `#44` | `drill/py-fundamentals-decimal-pricing` |
| **03** | [Deterministic Conflict & Capacity Audit on Overlapping Stays](./03-py-fundamentals-capacity-ledger.md) | 🐍 `py-fundamentals` | 🏛️ `senior` | `#45` | `drill/py-fundamentals-capacity-ledger` |
| **04** | [HTTP Status Code & Domain Exception Mapping](./04-fastapi-fund-error-mapping.md) | ⚡ `fastapi-fundamentals` | 🐛 `bug-fix` | `#46` | `drill/fastapi-fund-error-mapping` |
| **05** | [Sitter Availability & Filtering Endpoint](./05-fastapi-fund-sitter-search.md) | ⚡ `fastapi-fundamentals` | ✨ `feat-impl` | `#47` | `drill/fastapi-fund-sitter-search` |
| **06** | [Request Validation, Partial Updates & Contract Backward Compatibility](./06-fastapi-fund-patch-contract.md) | ⚡ `fastapi-fundamentals` | 🏛️ `senior` | `#48` | `drill/fastapi-fund-patch-contract` |
| **07** | [Dependency Override & Lifespan/Store Scoping Leak](./07-fastapi-adv-di-scoping.md) | 🔧 `fastapi-advanced` | 🐛 `bug-fix` | `#49` | `drill/fastapi-adv-di-scoping` |
| **08** | [Idempotency-Key Replay & Payload Mismatch Guard](./08-fastapi-adv-idempotency.md) | 🔧 `fastapi-advanced` | ✨ `feat-impl` | `#50` | `drill/fastapi-adv-idempotency` |
| **09** | [Middleware Correlation ID, Error Envelope & Async Timeout Discipline](./09-fastapi-adv-middleware-observability.md) | 🔧 `fastapi-advanced` | 🏛️ `senior` | `#51` | `drill/fastapi-adv-middleware-observability` |
| **10** | [Booking Cancellation Capacity Release & State Machine Bug](./10-senior-cancel-state-leak.md) | 🏛️ `senior-issues` | 🐛 `bug-fix` | `#52` | `drill/senior-cancel-state-leak` |
| **11** | [Booking Modification / Reschedule with Atomic Rollback](./11-senior-reschedule-atomic.md) | 🏛️ `senior-issues` | ✨ `feat-impl` | `#53` | `drill/senior-reschedule-atomic` |
| **12** | [Concurrent Booking Race Condition Under Contention](./12-senior-concurrent-booking-race.md) | 🏛️ `senior-issues` | 🏛️ `senior` | `#54` | `drill/senior-concurrent-booking-race` |

---

## ⚡ 60-Second Quick Start

```powershell
# 1. Start a disposable attempt branch from a drill template
git checkout -b attempt/py-fundamentals-date-nights drill/py-fundamentals-date-nights

# 2. Confirm the grader fails before starting your 30-minute timer
uv run python -m pytest -m grader -v

# 3. Implement your solution in src/app/... and verify everything passes
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .

# 4. Return to main and clean up your attempt branch
git checkout main
git branch -D attempt/py-fundamentals-date-nights
```

> [!TIP]
> **Recommended progression:** Go top-to-bottom (`01` → `12`) to build momentum, or pick one drill per tier (`01`, `05`, `08`, `12`) for a balanced mock interview loop.
