# Small Business Inventory and Profit Simulator

A command-line app that runs a fictional shop with eight products. It helps answer two questions:

- When should we order more stock?
- Which ordering method makes the most money?

The app checks your data, saves it in SQLite, summarises past sales, generates future demand with NumPy, and compares two ordering policies.

Basically, it lets us make shop-management mistakes without spending real money. A useful business feature.

![Python meme: “Does your python bite?” “No, but it can hurt you in other ways.” An indentation error proves the point.](images/python-meme.jpeg)

*CHAT GPT PLEASE FIX MAKE NO MISTAKE!!! USE SEVERAL AGENTS USING SONNET 5.5 I DONE WANT TO USE FABLE I DONT WANT TO BURN THROUGH MY CREDITS* <- Professor I can do Leetcode Hards so can I get a 31/30 please 

## The storage challenge

This project uses **Extension B: storage constraint**.

Each item takes up one storage unit. If the requested orders would exceed the storage limit, the app reduces them using one of two rules:

- **Product ID order:** give priority to products with lower IDs.
- **Highest margin first:** give priority to products with the highest profit per unit.

Both rules are compared with an unlimited-storage run. Every run uses the same demand, so the comparison is fair.

Sadly, “just put it in the corridor” is not an available storage policy.

## Requirements

You need **Python 3.11 or later**. The project was tested with Python 3.12.3 and 3.13.2.

Dependencies are pinned in `requirements.txt`:

| Package | Version | Purpose |
|---|---|---|
| numpy | 2.5.4 | Generate demand and handle simulation arrays |
| pytest | 9.2.0 | Run automated tests |
| mypy | 2.4.1 | Check types during development |
| pre-commit | 4.7.0 | Run checks before commits |
| ruff | 0.17.5 | Check and format code |

SQLite, `csv`, `tomllib`, `decimal`, and `argparse` are included with Python.

## Installation

Run these commands from the project folder—the one containing `main.py`.

**macOS / Linux:**

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows PowerShell:**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Configuration

Every command needs `--config PATH`.

Use **`config/storage.toml`** for this submission. The other configuration files—`core.toml`, `promotion.toml`, and `policy_tuning.toml`—are course examples for other extensions.

Paths in the TOML file's `[files]` section are relative to the **configuration file's folder**, not the folder where you run the command.

The submission configuration uses:

| Setting | Value |
|---|---|
| Product file | `data/products.csv` |
| Sales history | `data/historical_sales.csv` |
| Database | `working/inventory.sqlite` |
| Output folder | `results/storage/` |
| Simulation length | 60 days |
| Random seed | 2026 |
| Currency | EUR |
| Holding cost | €0.02 per item per day |
| Ordering cost | €1.00 per product order |
| Fixed-quantity policy | Threshold 20; order quantity 40 |
| Order-up-to policy | Threshold 20; target stock 60 |
| Storage capacity | 300 items |
| Allocation rules | `product_id_ascending`, `unit_margin_descending` |

## Running the app

For the full demonstration, run:

```bash
python main.py --config config/storage.toml all
```

You can also run each step separately:

```bash
python main.py --config config/storage.toml validate
python main.py --config config/storage.toml import
python main.py --config config/storage.toml summary
python main.py --config config/storage.toml simulate
```

| Command | What it does |
|---|---|
| `validate` | Checks the configuration and both CSV files. Writes `validation_report.txt`. Every other command starts with this check. |
| `import` | Checks the inputs, creates the database tables if needed, and imports products and sales. Repeating an import does not create duplicates. |
| `summary` | Imports the data, prints SQL summaries, and writes `historical_summary.csv`. |
| `simulate` | Imports the data, runs all six simulations, saves the results in the database, and writes the simulation reports. |
| `all` | Runs the complete workflow. |

To limit the **best-sellers summary** to a date range:

```bash
python main.py --config config/storage.toml summary --start 2026-02-01 --end 2026-02-28
```

Without these dates, it uses the full sales history.

The app exits with:

- **`0`** when successful.
- **`1`** when something goes wrong, such as invalid data, a configuration problem, conflicting imports, or a database or file error.

Initial stock above the storage limit is rejected before importing. Error messages explain the problem, and invalid CSV records are listed in `validation_report.txt`.

## What gets simulated?

The app uses SQL `AVG` to calculate each product's historical average daily sales. It then generates a **60-day × 8-product demand array** using a Poisson distribution and the configured random seed.

All six runs use that same demand:

| Ordering policy | Scenario |
|---|---|
| `fixed_quantity` | `unconstrained` |
| `fixed_quantity` | `storage:product_id_ascending` |
| `fixed_quantity` | `storage:unit_margin_descending` |
| `order_up_to` | `unconstrained` |
| `order_up_to` | `storage:product_id_ascending` |
| `order_up_to` | `storage:unit_margin_descending` |

Using the same demand means one policy cannot win simply because it got luckier customers.

## Reproducing the submitted results

Run:

```bash
python main.py --config config/storage.toml all
```

To restart the simulation `run_id` numbering at 1, delete the database first:

```bash
rm -f working/inventory.sqlite
python main.py --config config/storage.toml all
```

The delete command above is for macOS/Linux.

The same inputs, configuration, and seed produce the same simulation numbers. Output files in `results/storage/` are rewritten each time.

To check the historical totals, compare the `by_product` section of `historical_summary.csv` with:

```text
checks/expected_historical_by_product.csv
```

## What gets replaced, skipped, or saved?

| Data | Behaviour |
|---|---|
| Output files | Replaced whenever a command writes them |
| Imported rows already in the database | Skipped if all values match |
| Imported rows that conflict with existing data | Rejected; nothing from that import is saved |
| Simulation runs | Added as new runs; earlier runs stay in the database |

A conflicting import means either:

- An existing `product_id` has a different name, category, price, cost, or initial stock.
- An existing `(date, product_id)` pair has a different `units_sold` value.

Each import runs in one transaction. If a conflict occurs, the whole import is cancelled. The database does not quietly rewrite history.

Repeated imports of the sample files leave the database at **720 sales records**.

Each simulation run gets a new `run_id`. Its policy, scenario, seed, and effective configuration are saved in `simulation_runs`. The configuration is stored as JSON, and the SQL run summary includes earlier runs too.

## Running the tests

```bash
python -m pytest
```

The tests cover:

- A small example checked by hand.
- Invalid configurations and malformed or incomplete inputs.
- Repeated imports and conflicting records.
- SQL summaries checked against the expected figures.
- Reproducible demand.
- Stock conservation.
- Orders arriving the next morning.
- Orders placed on the final day.
- Storage limits, including exactly enough space, no space, and too much initial stock.

The aim is simple: stock should follow the rules of arithmetic, even when customers do not follow a predictable shopping schedule.

## Trying invalid inputs

The `validation/` folder contains deliberately invalid examples.

Test **one invalid file at a time**, keeping the other input file valid. These examples should fail validation and must not reach the simulation.

First, copy the submission configuration:

```bash
cp config/storage.toml config/try_invalid.toml
```

Then edit one input path in the copy. For example:

```toml
historical_sales = "../validation/sales_negative_quantity.csv"
```

Run:

```bash
python main.py --config config/try_invalid.toml validate
```

The app should exit with code `1` and list the problems in `results/storage/validation_report.txt`.

| Invalid file | Path setting to change | Expected error |
|---|---|---|
| `sales_negative_quantity.csv` | `historical_sales` | Row 2 has negative sales (`-1`). The rejected row also leaves P001 missing for 2026-01-01. |
| `sales_missing_day.csv` | `historical_sales` | P001 has no record for 2026-01-01. |
| `sales_duplicate_pair.csv` | `historical_sales` | Row 722 repeats P001 for 2026-01-01. |
| `sales_unknown_product.csv` | `historical_sales` | Row 2 refers to unknown product P999. P001 is also missing for that date. |
| `products_zero_cost.csv` | `products` | Row 2 has a purchase cost of `0.00`, which must be positive. The sales file is not checked because the product catalogue is invalid. |

The invalid configuration can be tested directly because its paths are already correct relative to `validation/`:

```bash
python main.py --config validation/invalid_config.toml validate
```

Expected message:

```text
Configuration error: [simulation] days must be >= 1, got 0
```

After testing, delete `config/try_invalid.toml`. Run the valid configuration again to restore a valid validation report.

**To check repeated imports**, run this command twice without deleting the database:

```bash
python main.py --config config/storage.toml import
```

There should still be 720 historical records, with unchanged totals.

That is different from duplicate rows **inside one CSV file**, which validation rejects.

## Input files

Both CSV files must use **UTF-8**, include a header row, and follow the rules below.

### Products: `data/products.csv`

One row per product.

| Column | Format | Rule |
|---|---|---|
| `product_id` | Text, such as `P001` | Required and unique |
| `name` | Text | Required |
| `category` | Text | Required |
| `purchase_cost` | Euros, such as `1.20` | Greater than zero; at most two decimal places |
| `selling_price` | Euros | Greater than zero; at most two decimal places |
| `initial_stock` | Whole number | Zero or more; total stock must fit within storage capacity |

### Sales: `data/historical_sales.csv`

One row per product per day.

| Column | Format | Rule |
|---|---|---|
| `date` | `YYYY-MM-DD` | Must be a valid date |
| `product_id` | Text | Must exist in the product catalogue |
| `units_sold` | Whole number | Zero or more |

Each `(date, product_id)` pair must be unique.

Every product needs a record for **every day** between the first and last date. If nothing sold, enter `0`. A missing row is treated as missing data, not zero sales.

At least **30 days** are required. The sample contains 90 days, from 2026-01-01 to 2026-03-31:

**90 days × 8 products = 720 rows.**

### Money and rounding

Money is stored and calculated in **integer cents**. For example, €1.20 becomes 120 cents.

CSV money values are converted using `Decimal`. Values with more than two decimal places are rejected.

The two cost settings in the TOML file are also converted using `Decimal`, with `ROUND_HALF_UP` rounding.

Mean daily demand and fulfilment rates use floating-point numbers. Output files display money in euros with two decimal places.

## Output files

Results are written to `results/storage/`.

| File | Contents |
|---|---|
| `validation_report.txt` | `VALID`, or `INVALID` with the problems, file names, and row numbers |
| `historical_summary.csv` | SQL summaries by product, by category, and best sellers for the selected date range |
| `daily_simulation.csv` | Daily stock movements, demand, sales, lost sales, orders, and money amounts for each run and product |
| `policy_comparison.csv` | Product results and a final `SHOP` totals row for each run |
| `simulation_runs_summary.csv` | SQL summary of all saved simulation runs, including earlier runs |
| `report.txt` | Readable comparison, recommendation, assumptions, limitations, seed, and effective configuration |

In `historical_summary.csv`, the `section` column identifies the summary:

- `by_product`: units sold and revenue.
- `by_category`: revenue calculated with a SQL JOIN.
- `best_sellers`: results for the selected date range.

In `daily_simulation.csv`, opening stock is measured **before that morning's deliveries**. Each row also includes received stock, demand, units sold, lost sales, closing stock, and orders placed.

`policy_comparison.csv` includes revenue, cost of goods sold, gross profit, holding costs, ordering costs, operating result, units sold and lost, fulfilment rate, final stock, final inventory value, and outstanding orders.

The saved-run summary joins `simulation_runs` with `daily_results`.

**If a run fails**, earlier output files stay in place; only `validation_report.txt` is rewritten. Check the report before treating existing results as fresh.

Historical summaries and average demand use **all sales records in the database**. If you change the input CSV files and want a clean start, delete `working/inventory.sqlite` before importing again. Otherwise, changed existing rows are rejected as conflicts.

The database is created automatically, is not committed to git, and can be deleted when you want to reset the saved data.

## Project layout

| File or folder | Purpose |
|---|---|
| `main.py` | Command-line entry point; the only file that prints |
| `inventory/config.py` | Reads and checks the TOML configuration |
| `inventory/validation.py` | Checks CSV inputs and writes the validation report |
| `inventory/database.py` | Handles SQLite tables, imports, SQL summaries, and saved runs |
| `inventory/demand.py` | Generates Poisson demand with NumPy |
| `inventory/policies.py` | Defines the base replenishment policy and both implementations |
| `inventory/simulation.py` | Runs the daily simulation and calculates totals |
| `inventory/storage.py` | Checks capacity and allocates limited storage |
| `inventory/pipeline.py` | Runs the steps in order without printing |
| `inventory/reporting.py` | Writes CSV outputs and the text report |
| `config/storage.toml` | Submission configuration |
| `data/` | Valid sample inputs |
| `validation/` | Invalid-input examples |
| `checks/` | Expected historical figures |
| `results/storage/` | Submitted outputs |
| `working/` | Generated SQLite database |
| `tests/` | Automated tests |
| `docs/` | Design note, contributions, and AI-use statement |
| `slides/` | Presentation |
