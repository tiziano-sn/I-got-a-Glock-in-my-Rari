# AI-use statement

## How we used AI tools
- **Claude Code** (Anthropic) was used during integration to review the existing
  modules against the course specification. It checked, among other things, the daily
  event order, the strict below-threshold trigger, the same demand array for all
  policies, and the reporting of final-day orders.
- It helped implement the integration and output code (`inventory/pipeline.py`, the
  remaining `main.py` commands, `inventory/reporting.py`, and the adapter that connects
  `storage.allocate()` to the engine), and drafted the README, this documentation and
  some tests.
- It was also used to write the settings for the automatic code checks in
  `pyproject.toml`: the ruff settings (style and common-bug checks) and the mypy
  settings (type checks). This is separate from the unit tests.
- We did not accept the output unchecked. We ran the full test suite
  (`python -m pytest`), ran `python main.py --config config/storage.toml all`, and
  compared the historical figures with `checks/expected_historical_by_product.csv`.
  We also read the generated code so that every member can explain it without AI in
  the oral exam.

## Example we corrected or verified
During integration, the AI's cross-check of the module interfaces found a mismatch
between two parts of our own code. `simulation.daily_rows()` produced money keys
`revenue`, `cogs`, `holding_cost` and `order_cost`, while `database.save_run()` reads
`revenue_cents`, `cogs_cents`, `holding_cost_cents` and `order_cost_cents` (the column
names of `daily_results`). The unit tests of both modules passed on their own, but
saving a real run would have raised a `KeyError`. We checked this by reading
`_to_daily_row_tuple` in `database.py`. We then fixed it by renaming the money keys in
`daily_rows()` to `*_cents`, and updated `test_daily_rows_shape` in
`tests/test_simulation.py` to expect the new keys. After the change, the whole suite
passed again.

## Individual members
<!-- Each member who used AI tools for their own part: add one or two sentences on
     what you used it for and one output you corrected or verified. -->
- Szonja: Used Claude to review the early module plans against the specification, which flagged risks such as float-to-cents rounding and SQLite connection handling.
