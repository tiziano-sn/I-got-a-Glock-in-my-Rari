# Small Business Inventory and Profitability Simulator

A command-line application for a fictional shop with eight products. It
validates a product catalogue and a daily sales history, stores them in SQLite,
summarises the history with SQL, generates future demand with NumPy (Poisson),
and simulates two replenishment policies (fixed quantity and order up to).

Selected extension: **B, storage constraint.** Total stock is limited to a
configured number of storage units (one unit per item). When the orders a
policy wants to place do not fit, they are cut down using an allocation rule.
Two rules are compared against an unconstrained run, all on the same
generated demand.

## Requirements

- Python **3.11 or later** (`tomllib` is in the standard library from 3.11).
  Tested with Python 3.12.3 and 3.13.2.
- Dependencies, pinned in `requirements.txt`:

| Package | Version | Used for |
|---|---|---|
| numpy | 2.5.4 | demand generation and the simulation arrays |
| pytest | 9.2.0 | automated tests |
| mypy | 2.4.1 | type checking (development only) |
| pre-commit | 4.7.0 | commit checks (development only) |
| ruff | 0.17.5 | lint and formatting (development only) |

SQLite, `csv`, `tomllib`, `decimal` and `argparse` come from the standard library.

## Installation

Run these commands from the project folder (the folder that contains `main.py`).

macOS / Linux:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows (PowerShell):

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Selecting a configuration file

Every command takes `--config PATH`. Use **`config/storage.toml`**: this is our
submission configuration. The other files in `config/` (`core.toml`,
`promotion.toml`, `policy_tuning.toml`) are the course's sample schemas for the
other extensions and are not used by this submission.

Relative paths in the `[files]` section are resolved against the folder of the
TOML file, not the folder you run from. With `config/storage.toml`:

| Setting | Value |
|---|---|
| products | `data/products.csv` |
| historical sales | `data/historical_sales.csv` |
| database | `working/inventory.sqlite` |
| output folder | `results/storage/` |
| simulation | 60 days, seed 2026, EUR |
| costs | holding €0.02 per unit per day, €1.00 fixed per product order |
| fixed quantity policy | threshold 20, quantity 40 |
| order-up-to policy | threshold 20, target 60 |
| storage | capacity 300 units; rules `product_id_ascending`, `unit_margin_descending` |

## Commands

```bash
python main.py --config config/storage.toml validate
python main.py --config config/storage.toml import
python main.py --config config/storage.toml summary
python main.py --config config/storage.toml simulate
python main.py --config config/storage.toml all

# optional: limit the best-sellers summary to a date range
python main.py --config config/storage.toml summary --start 2026-02-01 --end 2026-02-28
```

| Command | What it does |
|---|---|
| `validate` | Checks the configuration and both CSV files, and writes `validation_report.txt`. Every other command runs this step first. |
| `import` | Validates, creates the database tables if needed (this initialises the database) and imports products and sales. Importing again does not duplicate anything (see below). |
| `summary` | Import, then the SQL summaries: prints them and writes `historical_summary.csv`. `--start`/`--end` (YYYY-MM-DD) set the best-sellers date range; the default is the whole history. |
| `simulate` | Import, then all simulation runs. Saves each run in the database and writes `daily_simulation.csv`, `policy_comparison.csv`, `report.txt` and `simulation_runs_summary.csv` (the SQL summary of all saved runs). |
| `all` | Everything above in one go: the full demonstration. |

Exit codes: `0` on success, `1` on a configuration error, invalid input, initial
stock above the storage capacity (checked before importing), a conflicting
re-import, a database error or a file error. The message explains what went wrong. For invalid CSV input,
`validation_report.txt` lists every problem.

### What the simulation runs

One Poisson demand array (60 days × 8 products) is generated with the
configured seed. The mean for each product is the historical daily mean,
computed with SQL `AVG`. Six runs then use this **same** array:

| policy | scenario |
|---|---|
| fixed_quantity | `unconstrained` |
| fixed_quantity | `storage:product_id_ascending` |
| fixed_quantity | `storage:unit_margin_descending` |
| order_up_to | `unconstrained` |
| order_up_to | `storage:product_id_ascending` |
| order_up_to | `storage:unit_margin_descending` |

## Reproducing the submitted outputs

```bash
rm -f working/inventory.sqlite        # optional: start from a fresh database
python main.py --config config/storage.toml all
```

The same inputs, configuration and seed always give the same numbers. Deleting
the database first is only needed to restart the `run_id` numbering at 1. The
output files in `results/storage/` are rewritten on every run anyway. To check
the historical figures, compare `historical_summary.csv` (section `by_product`)
with `checks/expected_historical_by_product.csv`.

### Replace or append?

- **Output files** in `results/storage/` are **replaced** every time a command
  writes them.
- **Imports** never duplicate data. Rows identical to ones already in the
  database are skipped, so the sample data stays at 720 sales records after
  any number of imports. If a row already exists with **different** values
  (same `product_id` with another name/category/price/cost/stock, or the same
  `(date, product_id)` with another `units_sold`), the import stops with an
  error. Because it runs in one transaction, **nothing** from that import is
  saved. The database is never silently overwritten.
- **Simulation runs** are **appended**. Each run gets a new `run_id` in the
  `simulation_runs` table, together with its policy, scenario, seed and the
  effective configuration as JSON. Earlier runs stay in the database, and the
  SQL run summary lists all of them.

## Running the tests

```bash
python -m pytest
```

The tests cover a small hand-calculated example, invalid configuration,
malformed and incomplete input, repeated imports and conflicting records, the
SQL summaries against `checks/expected_historical_by_product.csv`, reproducible
demand, stock conservation, next-morning arrival of orders, final-day orders,
and the storage boundaries (free space exactly equal to the request, zero free
space, initial stock above capacity).

## Trying the invalid-input examples (`validation/`)

Try each file **on its own**, with the valid counterpart for the other file.
Do not combine several invalid files. None of them may lead to a simulation.

For a CSV example, copy the submission config and change one path, for example:

```bash
cp config/storage.toml config/try_invalid.toml
# edit config/try_invalid.toml, e.g.:
#   historical_sales = "../validation/sales_negative_quantity.csv"
python main.py --config config/try_invalid.toml validate
```

The program exits with code 1 and `results/storage/validation_report.txt`
lists the problems:

| File (path to change) | Expected result |
|---|---|
| `sales_negative_quantity.csv` (`historical_sales`) | row 2: `units_sold '-1' is negative`, plus the missing P001 record for 2026-01-01 that this causes |
| `sales_missing_day.csv` (`historical_sales`) | `missing record for P001 on 2026-01-01` (incomplete history) |
| `sales_duplicate_pair.csv` (`historical_sales`) | row 722: `duplicate record for P001 on 2026-01-01` |
| `sales_unknown_product.csv` (`historical_sales`) | row 2: `unknown product 'P999'`, plus the resulting missing P001 record |
| `products_zero_cost.csv` (`products`) | row 2: `purchase_cost '0.00' must be positive`. The sales file is not checked because the catalogue is invalid. |

The invalid configuration is used directly, because its paths are valid
relative to `validation/`:

```bash
python main.py --config validation/invalid_config.toml validate
# Configuration error: [simulation] days must be >= 1, got 0
```

Delete `config/try_invalid.toml` afterwards. Run the valid configuration again
to restore a valid `validation_report.txt`.

**Repeated-import check:** run `python main.py --config config/storage.toml import`
twice without deleting the database. There are still 720 historical records
and the totals are unchanged. This is different from `sales_duplicate_pair.csv`,
which is a duplicate *inside one file* and is rejected by validation.

## Input files (CSV, UTF-8, header row required)

**`data/products.csv`**: one row per product.

| Column | Type / unit | Rule |
|---|---|---|
| `product_id` | text, e.g. `P001` | unique, non-empty |
| `name` | text | non-empty |
| `category` | text | non-empty |
| `purchase_cost` | euros, at most 2 decimals, e.g. `1.20` | > 0 |
| `selling_price` | euros, at most 2 decimals | > 0 |
| `initial_stock` | whole units | >= 0; total must not exceed storage capacity |

**`data/historical_sales.csv`**: one row per product per day.

| Column | Type / unit | Rule |
|---|---|---|
| `date` | `YYYY-MM-DD` (ISO date) | valid date |
| `product_id` | text | must exist in the catalogue |
| `units_sold` | whole units | >= 0 |

Each `(date, product_id)` pair may appear only once. Every product needs a row
for every day between the first and last date, with explicit zeros: a missing
row is an error, not zero sales. At least 30 days are required. The sample has
90 days (2026-01-01 to 2026-03-31) × 8 products = 720 rows.

**Money and rounding.** Euro amounts in the CSV files are converted to
**integer cents** with `Decimal` (`1.20` → `120`). Amounts with more than two
decimals are rejected, not rounded. The two cost settings in the TOML file
(euros) are converted to integer cents with `Decimal` and `ROUND_HALF_UP`.
All stored and simulated amounts are integer cents. Averages (mean daily
demand, fulfilment rate) are floats, and output files show money in euros with
two decimals.

## Output files (`results/storage/`)

| File | Content |
|---|---|
| `validation_report.txt` | `VALID`, or `INVALID` with every problem (file name and row number) |
| `historical_summary.csv` | SQL summaries of the history. The `section` column says which summary a row belongs to: `by_product` (units, revenue), `by_category` (revenue via a JOIN), `best_sellers` (in a date range) |
| `daily_simulation.csv` | one row per run, scenario, policy, day and product: opening stock (before that morning's deliveries), received, demand, sold, lost, closing stock, ordered, and the money amounts |
| `policy_comparison.csv` | for every run (scenario, policy): one row per product and a final `SHOP` row with the shop totals: revenue, cost of goods sold, gross profit, holding and ordering costs, operating result, units sold/lost, fulfilment rate, final stock, final inventory value, outstanding orders |
| `simulation_runs_summary.csv` | SQL summary (`simulation_runs` JOIN `daily_results`) of every run saved in the database so far, including earlier runs |
| `report.txt` | readable policy comparison, recommendation, assumptions, limitations, seed and effective configuration |

If a run fails (for example invalid input), output files from an earlier
successful run are left in place; only `validation_report.txt` is rewritten.
Summaries and mean demand use every sales row stored in the database, so after
changing `data/*.csv` delete `working/inventory.sqlite` first (a changed row is
otherwise rejected as a conflicting re-import).

The database `working/inventory.sqlite` is created automatically. It is not
committed to git and can be deleted at any time.

## Project layout

```
main.py                  command-line entry point (the only file that prints)
inventory/
  config.py              read + validate the TOML configuration
  validation.py          read + validate the CSV files, write validation_report.txt
  database.py            SQLite tables, imports, SQL summaries, saving runs
  demand.py              Poisson demand array with NumPy
  policies.py            ReplenishmentPolicy base class + two subclasses
  simulation.py          the day-by-day engine and totals
  storage.py             extension B: capacity check and allocation rules
  pipeline.py            runs the steps in order (no printing)
  reporting.py           writes the CSV outputs and report.txt
config/storage.toml      submission configuration (others: course samples)
data/                    valid sample input
validation/              invalid-input examples
checks/                  expected historical figures for checking
results/storage/         submitted outputs
working/                 SQLite database (generated)
tests/                   pytest tests
docs/                    design note, contributions, AI-use statement
slides/                  presentation
```
