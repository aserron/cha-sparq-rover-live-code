# How to Run a Drill Scenario

This repository includes **12 timed 30-minute live-coding drills** (GitHub Epic `#42`, issues `#43`–`#54`) organized across 4 tiers (`py-fundamentals`, `fastapi-fundamentals`, `fastapi-advanced`, `senior-issues`) and 3 challenge types (`bug-fix`, `feat-impl`, `senior`).

Each drill lives on an isolated branch (`drill/<tier>-<slug>`) branched off `main`. Every drill branch starts with an active defect, stubbed feature, or architectural flaw plus an objective `@pytest.mark.grader` test suite in `tests/grader/` that fails before your changes and passes once solved.

---

## Ground Rules

1. **Do not edit `tests/grader/`** — treat the grader as the interviewer's verification harness.
2. **Do not peek at `main` during the timer** — `main` contains the working baseline for several bug-fix drills. Save `git diff main` for your post-mortem.
3. **Keep baseline tests green** — passing only `-m grader` is not enough; the full `tests/` suite and `ruff` checks must pass.
4. **Practice narrating** — state assumptions, edge cases, and trade-offs out loud as you code.
5. **Keep template `drill/*` branches clean** — branch an `attempt/*` branch off the drill branch (or reset afterward) so you can replay any drill from a clean state.

---

## Step-by-Step Protocol

### 1. Pick a Scenario & Read the Brief (Before Starting the Clock)

Choose a drill from the [Drill Matrix](#drill-matrix) below and read its GitHub issue to review the premise, constraints, and target files:

```powershell
gh issue view 43
```

### 2. Create an Isolated Attempt Branch

Create a disposable attempt branch from the drill branch so the `drill/*` template branch stays untouched:

```powershell
git checkout -b attempt/py-fundamentals-date-nights drill/py-fundamentals-date-nights
```

### 3. Verify the Failing Grader (Red Baseline)

Confirm your environment is healthy and the grader fails as expected before starting the 30-minute timer:

```powershell
uv run python -m pytest -m grader -v
```

> Use `uv run python -m pytest` on Windows to ensure pytest always runs from the project `.venv`.

### 4. Run the 30-Minute Timebox

| Window | Focus |
| :--- | :--- |
| **0–5 min** | Read the failing grader output and inspect only the target files listed in the issue. Clarify invariants (status codes, rounding, date boundaries, locking). |
| **5–20 min** | Implement the fix or feature in `src/app/...`. Re-run the grader frequently for fast feedback: `uv run python -m pytest -m grader -v`. |
| **20–27 min** | Run the full test suite and linters to catch regressions and style issues. |
| **27–30 min** | Do a final diff review (`git diff`) and summarize out loud how this scales to production (e.g., PostgreSQL transactions, `FOR UPDATE`, `btree_gist`, observability). |

### 5. Full Verification

A drill is **complete** only when all three checks pass:

```powershell
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .
```

If formatting fails, fix it with:

```powershell
uv run ruff format .
```

### 6. Post-Mortem & Cleanup

Once the timer ends:

1. Review your exact changes against the drill starting point:
   ```powershell
   git diff drill/py-fundamentals-date-nights
   ```
2. Optionally compare against `main` to see how the reference baseline approached the same area:
   ```powershell
   git diff main -- src/
   ```
3. Return to `main` and delete the attempt branch (or keep it if you want to revisit your solution):
   ```powershell
   git checkout main
   git branch -D attempt/py-fundamentals-date-nights
   ```

If you worked directly on a `drill/*` branch by mistake and want to reset it cleanly:

```powershell
git checkout -- .
git clean -fd
```

---

## Drill Matrix

| # | Issue | Tier | Type | Branch | Grader Test |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 01 | `#43` | `py-fundamentals` | `bug-fix` | `drill/py-fundamentals-date-nights` | `tests/grader/test_drill_py_fundamentals_date_nights.py` |
| 02 | `#44` | `py-fundamentals` | `feat-impl` | `drill/py-fundamentals-decimal-pricing` | `tests/grader/test_drill_py_fundamentals_decimal_pricing.py` |
| 03 | `#45` | `py-fundamentals` | `senior` | `drill/py-fundamentals-capacity-ledger` | `tests/grader/test_drill_py_fundamentals_capacity_ledger.py` |
| 04 | `#46` | `fastapi-fundamentals` | `bug-fix` | `drill/fastapi-fund-error-mapping` | `tests/grader/test_drill_fastapi_fund_error_mapping.py` |
| 05 | `#47` | `fastapi-fundamentals` | `feat-impl` | `drill/fastapi-fund-sitter-search` | `tests/grader/test_drill_fastapi_fund_sitter_search.py` |
| 06 | `#48` | `fastapi-fundamentals` | `senior` | `drill/fastapi-fund-patch-contract` | `tests/grader/test_drill_fastapi_fund_patch_contract.py` |
| 07 | `#49` | `fastapi-advanced` | `bug-fix` | `drill/fastapi-adv-di-scoping` | `tests/grader/test_drill_fastapi_adv_di_scoping.py` |
| 08 | `#50` | `fastapi-advanced` | `feat-impl` | `drill/fastapi-adv-idempotency` | `tests/grader/test_drill_fastapi_adv_idempotency.py` |
| 09 | `#51` | `fastapi-advanced` | `senior` | `drill/fastapi-adv-middleware-observability` | `tests/grader/test_drill_fastapi_adv_middleware_observability.py` |
| 10 | `#52` | `senior-issues` | `bug-fix` | `drill/senior-cancel-state-leak` | `tests/grader/test_drill_senior_cancel_state_leak.py` |
| 11 | `#53` | `senior-issues` | `feat-impl` | `drill/senior-reschedule-atomic` | `tests/grader/test_drill_senior_reschedule_atomic.py` |
| 12 | `#54` | `senior-issues` | `senior` | `drill/senior-concurrent-booking-race` | `tests/grader/test_drill_senior_concurrent_booking_race.py` |

---

## Quick Command Reference

```powershell
# List all drill issues
gh issue list --label drill

# Inspect a specific drill brief
gh issue view <issue-number>

# Start a clean attempt
git checkout -b attempt/<slug> drill/<tier>-<slug>

# Run only the drill grader (fast inner loop)
uv run python -m pytest -m grader -v

# Run full test suite + lint + format check
uv run python -m pytest -v
uv run ruff check .
uv run ruff format --check .

# Inspect the live Swagger UI while debugging an endpoint
uv run fastapi dev src/app/main.py

# Clean up and return to main
git checkout main
git branch -D attempt/<slug>
```
