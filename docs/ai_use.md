# AI-use statement

## How we used AI tools

We used Claude Code throughout the project. We had already designed the structure of
the program ourselves, and Claude Code helped us divide that work among the group
members.

It helped us implement the integration and output code: `inventory/pipeline.py`, the
remaining `main.py` commands, `inventory/reporting.py`, and the adapter that connects
`storage.allocate()` to the engine. It drafted the README, a first version of the
documentation (which Szonja then checked and edited), and some of the tests.

It also wrote the settings for the automatic code checks in `pyproject.toml`: ruff for
style and common bugs, and mypy for types. These checks are separate from the unit
tests.

Some of us had never used GitHub before, and Claude Code helped them get started. We
also used it to clean up the code and to debug it.

We checked its output before accepting it. We ran the full test suite
(`python -m pytest`), ran `python main.py --config config/storage.toml all`, and
compared the historical figures with `checks/expected_historical_by_product.csv`. We
also read the generated code, so that each of us can explain it in the oral exam
without AI.

## Example we corrected or verified

While we were integrating the modules, Claude Code cross-checked their interfaces and
found a mismatch between two parts of our own code. `simulation.daily_rows()` produced
the money keys `revenue`, `cogs`, `holding_cost` and `order_cost`, but
`database.save_run()` reads `revenue_cents`, `cogs_cents`, `holding_cost_cents` and
`order_cost_cents`, the column names of `daily_results`. Each module passed its own
unit tests, yet saving a real run would have raised a `KeyError`.

We confirmed the problem by reading `_to_daily_row_tuple` in `database.py`. We then
renamed the money keys in `daily_rows()` to `*_cents` and updated
`test_daily_rows_shape` in `tests/test_simulation.py` to expect the new names. After
the change, the whole test suite passed again.
