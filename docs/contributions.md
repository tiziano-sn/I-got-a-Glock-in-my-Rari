# Contribution statement

The "Implemented" and "Tests" columns follow the git history on GitHub, including the
commits on the `integration-pipeline` branch that were squash-merged as PR #6. Code
review was done mostly by Matthew and Tiziano, often by reading and approving pull
requests rather than committing changes, so the "Reviewed" column also lists reviews
that left no commit.

| Member | Implemented | Tests | Reviewed |
|---|---|---|---|
| Matthew | Project skeleton (PR #1). `inventory/config.py`, `inventory/validation.py` (+ `validation_report.txt`) and the first version of `main.py` (PR #2). Pre-commit configuration and GitHub Actions checks (ruff, mypy, pytest). Fixes so CI passes in `database.py`, `policies.py` and `reporting.py` (PRs #10, #11), Windows report paths in `reporting.py`, comments in `config.py` and `demand.py` | `test_config.py`, `test_validation.py`; comments and docstrings in `conftest.py`, `test_config.py`, `test_database.py`, `test_pipeline.py` | Reviewed and merged PRs #7–#22: Trinidad's `test_reporting.py` and `test_simulation.py` changes (#9, #12, #14), Szonja's changes to `policies.py`, `reporting.py`, `test_policies.py`, `test_storage.py` (#14), Isabel's README changes (#19, #21). Final review of the whole repository |
| Isabel | `inventory/database.py`: tables, idempotent imports with the conflict rule, SQL summaries, mean daily demand, saving runs (PR #3). First input-loading script (`load.py`, later replaced by `main.py`), and the data, config and validation files in the repository. README changes (PRs #19, #21) | `test_database.py` | Pieter's README rewrite (PR #21) |
| Tiziano | `inventory/demand.py`, `inventory/policies.py` (base class + two subclasses), `inventory/simulation.py` (engine, totals, daily rows, storage hook) (PR #5). Moved the ruff and mypy settings into `pyproject.toml` | `test_policies.py`, `test_simulation.py`, `conftest.py` | Matthew's `config.py`, `validation.py` and `main.py` (merged PR #2). Trinidad's `storage.py` (PR #4). Pieter's integration work: `pipeline.py`, `reporting.py`, the `main.py` commands and the storage limiter (squash-merged PR #6). Final review of the whole repository |
| Trinidad | `inventory/storage.py`: initial-stock capacity check, `allocate()` with the two allocation rules (PR #4). Docstrings in `database.py` | `test_storage.py`; comments in `test_reporting.py` and `test_simulation.py` (PRs #9, #12, #14) | Isabel's `database.py`, Pieter's `test_reporting.py`, Tiziano's `test_simulation.py` (the files she commented and refined) |
| Pieter | Integration on the `integration-pipeline` branch, squash-merged by Tiziano as PR #6: `inventory/pipeline.py`, the `import`/`summary`/`simulate`/`all` commands in `main.py`, `inventory/reporting.py`, `make_order_limiter` in `storage.py`, the `*_cents` key fix in `simulation.daily_rows()`, and removal of redundant code (`load.py`, simpler `database.py` save functions, `storage.ALLOCATION_RULES`). He wrote this with Claude Code, then directed, checked and adapted it (see `ai_use.md`). README rewrite. Added the specification PDF | `test_pipeline.py`, `test_reporting.py`, extended `test_storage.py` (PR #6) | The interfaces of every module while integrating them in PR #6 (`config`, `database`, `storage`, `simulation`, `validation`) |
| Szonja | Architectural choices and pipeline design. Explanatory comments and clearer docstrings in `inventory/policies.py` and `inventory/reporting.py` (merged in PR #14) | Comments in `test_policies.py` and `test_storage.py` (PR #14) | Tiziano's `policies.py`, Pieter's `reporting.py`, and the tests for policies and storage: her `CHECK` notes in those files mark edge cases and assumptions to verify |

Presentation slides: see `docs/slides.pdf`.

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
