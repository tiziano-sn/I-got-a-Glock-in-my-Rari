# Contribution statement

Based on the git history, plus the integration work done at the end. Every member
must also review another member's work.

| Member | Implemented | Tests | Reviewed |
|---|---|---|---|
| Matthew | `inventory/config.py`, `inventory/validation.py` (+ `validation_report.txt`), first version of `main.py`, pre-commit configuration and GitHub Actions checks (ruff, mypy, pytest) | `test_config.py`, `test_validation.py` | All members' code, plus the final review |
| Isabel | `inventory/database.py`: tables, idempotent imports with the conflict rule, SQL summaries, mean daily demand, saving runs | `test_database.py` | All members' code |
| Tiziano | `inventory/demand.py`, `inventory/policies.py` (base class + two subclasses), `inventory/simulation.py` (engine, totals, daily rows, storage hook) | `test_policies.py`, `test_simulation.py`, `conftest.py` | All members' code, plus the final review |
| Trinidad | `inventory/storage.py`: initial-stock capacity check, `allocate()` with the two allocation rules, presentation slides | `test_storage.py` | All members' code |
| Pieter | Integration: `inventory/pipeline.py`, the `import`/`summary`/`simulate`/`all` commands in `main.py`, `inventory/reporting.py`, `make_order_limiter` in `storage.py`, README and docs. | — | All members' code |
| Szonja | design note `docs/design_note.md`, AI-use statement `ai_use.md`, presentation slides, representative outputs in results | `test_pipeline.py`, `test_reporting.py` | All members' code |

We used Claude Code throughout the project, not only for the integration work; see
`ai_use.md` for details.

## Shared design decisions
- **Integer cents** for every stored and simulated amount (`1.20` → `120`). Converted
  with `Decimal`, never `float`, and shown in euros with 2 decimals only in outputs.
- **Shared data shapes**: products as a dict keyed by `product_id`, sales as
  `(date, product_id, units_sold)` tuples, and arrays with columns in
  `sorted(product_id)` order in both `demand.py` and the engine.
- **Conflicting re-import rule**: identical records are skipped. A record that exists
  with different values makes the whole import fail, and the transaction is rolled
  back. Nothing is ever overwritten.
- **Final-day orders** are recorded and charged the fixed order cost, but reported as
  outstanding orders, separate from final stock.
- **Same demand array**: one Poisson array (configured seed) is used for both policies
  and all three scenarios (unconstrained + two allocation rules).
- **Capacity enforced when ordering**: end-of-day stock + orders <= capacity, because
  every order arrives the next morning. Initial stock above capacity is rejected.
- **Output behaviour**: output files are replaced on every run. Simulation runs are
  appended to the database with a new `run_id`, seed and effective configuration.
