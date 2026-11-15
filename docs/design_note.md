# Design note (short: 1-2 pages)

## Architecture
<!-- One line per module: what it does. Why calculations are separate from main.py. -->
- `main.py`: the commands. It only calls functions and prints results; it catches
  `ConfigError`, `ValidationError` and `OSError` and turns them into a clear message
  and exit code 1. No calculations live here.
- `inventory/config.py`: reads the TOML file and checks every setting (existence, type,
  allowed value). Relative paths are resolved against the TOML file's folder, so the
  program works from any working directory. Returns one clean configuration dictionary.
- `inventory/validation.py`: reads both CSV files, converts the values and collects
  **every** problem (with file name and row number) instead of stopping at the first,
  so the user can fix everything at once. Always writes `validation_report.txt`.

## Inheritance
<!-- ReplenishmentPolicy -> FixedQuantityPolicy, OrderUpToPolicy. Why the engine needs only order_quantity(). -->

## Python types we chose
<!-- dict for products keyed by id, list/tuple for sales rows, set for duplicate checks. Why. -->
- **dict** for products, keyed by `product_id`: we always look products up by id.
- **list of tuples** `(date, product_id, units_sold)` for sales: an ordered collection of
  fixed records that are never changed after validation.
- **set** for `seen_ids` and `seen_pairs`: only "seen before or not" matters, and checking
  membership in a set is instant, which makes duplicate detection simple.

## Money and rounding
<!-- Integer cents for stored amounts; averages as float, rounded to 2 decimals when printed. -->
- Prices and costs are converted to **integer cents** during validation (`"1.20"` -> `120`)
  using `Decimal`, not `float`: `float("1.20") * 100` is `119.999...`, which would be wrong.
- Amounts with more than 2 decimals are rejected rather than silently rounded.

## Input validation rules
- Products: unique non-empty id, non-empty name and category, positive purchase cost and
  selling price, whole-number initial stock >= 0.
- Sales: valid `YYYY-MM-DD` date, known product, whole-number `units_sold` >= 0, each
  (date, product) pair at most once.
- Completeness: every product has a row for every day between the first and last date
  (missing rows are errors, never treated as zero), and at least 30 days of history.
- If the catalogue is invalid, the sales file is not checked: every sale of a rejected
  product would otherwise also appear as an "unknown product".

## Database structure
<!-- 4 tables, keys, constraints; repeated import + conflicting records rule. -->

## Storage extension (B)
<!-- Capacity rule, the two allocation rules, what we compare. -->

## Modelling assumptions
<!-- Historical sales = demand; Poisson; constant prices; next-morning delivery; final-day orders. -->

## Limitations
<!-- At least two. -->

## Output behaviour
<!-- Re-running replaces output files; each simulation run gets a new run_id in the database. -->
- `validation_report.txt` is written on every run (also when the input is valid) and
  replaces the previous one.
