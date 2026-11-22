# Design note (extension B: storage constraint)

## Architecture
Every calculation lives in the `inventory/` package. `main.py` only handles the
command line, so each part can be tested without it and reused elsewhere.

- `main.py`: the commands. It only calls functions and prints results; it catches
  `ConfigError`, `ValidationError`, `sqlite3.Error`, `ValueError` (conflicting
  re-import, initial stock above capacity, bad date) and `OSError` and turns them
  into a clear message and exit code 1. No calculations live here.
- `inventory/config.py`: reads the TOML file and checks every setting (existence, type,
  allowed value). Relative paths are resolved against the TOML file's folder, so the
  program works from any working directory. Returns one clean configuration dictionary.
- `inventory/validation.py`: reads both CSV files, converts the values and collects
  **every** problem (with file name and row number) instead of stopping at the first,
  so the user can fix everything at once. Always writes `validation_report.txt`.
- `inventory/database.py`: all SQL. It creates the tables, imports in transactions,
  provides the four required summaries plus the historical summary by product, and
  computes mean daily demand with `AVG`. It also saves runs. Every query uses `?`
  placeholders.
- `inventory/demand.py`: `generate_demand(means, days, seed)` returns a
  `(days, n_products)` NumPy Poisson array. Columns follow `sorted(product_id)`.
- `inventory/policies.py`: the replenishment policy classes (see Inheritance).
- `inventory/simulation.py`: `run_simulation` is the single engine for every policy
  and scenario. `summarise` gives per-product and shop totals. `daily_rows` flattens
  the arrays into rows whose money keys end in `_cents`.
- `inventory/storage.py`: the capacity check and the allocation rules.
  `make_order_limiter` adapts `allocate()` to the engine's `limit_orders` hook.
- `inventory/pipeline.py`: runs the steps in order and does no printing. It converts
  config euros to cents, imports, runs the summaries, builds one demand array, runs
  and saves all scenarios, and writes the outputs.
- `inventory/reporting.py`: writes `historical_summary.csv`, `daily_simulation.csv`,
  `policy_comparison.csv` and `report.txt`. Money is shown in euros with 2 decimals.

## Inheritance
`ReplenishmentPolicy` (base) owns the rule that is the same for every policy: order
only when end-of-day stock is **strictly below** `threshold`. Its public method
`order_quantity(stock)` returns `np.where(stock < threshold, self._quantity_when_below(stock), 0)`.
Each subclass only decides *how much* to order:
- `FixedQuantityPolicy._quantity_when_below` returns `quantity` (>= 1).
- `OrderUpToPolicy._quantity_when_below` returns `target - stock` (`target >= threshold`).

The engine calls only `policy.order_quantity(stock)`, the common interface, on the
whole stock array (one entry per product). It never checks which subclass it has,
so there is one simulation loop and no copied code per policy. A new policy only
needs a new subclass. Parameters are validated in the constructors, and the trigger
logic exists in one place.

## Python types we chose
- **dict** for products, keyed by `product_id`: we always look products up by id.
- **list of tuples** `(date, product_id, units_sold)` for sales: an ordered collection of
  fixed records that are never changed after validation.
- **set** for `seen_ids` and `seen_pairs`: only "seen before or not" matters, and checking
  membership in a set is instant, which makes duplicate detection simple.
- A **dataclass** `SimulationResult` holds the daily arrays of one run under clear names.
- **dicts keyed by column name** are what `database.py` imports and saves (products,
  sales and daily rows), so a record is never written to the wrong column by position.

## Money and rounding
- Prices and costs are converted to **integer cents** during validation (`"1.20"` -> `120`)
  using `Decimal`, not `float`: `float("1.20") * 100` is `119.999...`, which would be wrong.
- Amounts with more than 2 decimals are rejected rather than silently rounded.
- The TOML cost settings (euros, e.g. `0.02`) are converted to integer cents with
  `Decimal` and `ROUND_HALF_UP` before simulating.
- Means and fulfilment rates are floats. They are only rounded when written to output.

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
Four related tables (created with `CREATE TABLE IF NOT EXISTS`, foreign keys switched on):
- `products(product_id TEXT PK, name, category, purchase_cost_cents > 0,
  selling_price_cents > 0, initial_stock >= 0)`
- `historical_sales(date, product_id FK→products, units_sold >= 0, PK (date, product_id))`.
  The composite key makes a duplicate pair impossible.
- `simulation_runs(run_id INTEGER PK, created_at DEFAULT CURRENT_TIMESTAMP, policy,
  scenario, seed >= 0, config_json)`: the effective configuration and seed for each run.
- `daily_results(run_id FK→simulation_runs, day > 0, product_id FK→products, opening_stock,
  received, demand, sold, lost, closing_stock, ordered, revenue_cents, cogs_cents,
  holding_cost_cents, order_cost_cents, PK (run_id, day, product_id))`. All values are
  `>= 0`, and two `CHECK`s enforce `sold + lost = demand` and
  `closing_stock = opening_stock + received - sold`.

**Repeated and conflicting imports.** `import_products` and `import_sales` each run in
one transaction. For every row they first `SELECT` the existing record. If there is none,
the row is inserted. If an identical one exists, it is skipped, so a second import inserts
0 rows and the 720 sales stay 720. If the record exists with **different** values (any
product field, or `units_sold` for the same date and product), a `ValueError` is raised.
The transaction is then rolled back, so **nothing from that import is stored**. We chose
to reject rather than overwrite, because silently changing history would change every
summary and earlier saved run without anyone noticing.

## Storage extension (B)
One item = one storage unit, `capacity_units = 300`. Right after validation and
before anything is imported, `check_initial_stock` rejects a catalogue whose total initial stock exceeds capacity
(the sample has 270). Orders arrive the next morning before anything is sold, so
capacity is enforced **when ordering**: end-of-day total stock + total ordered <= capacity.
`allocate()` computes free space. If all requests fit, they are unchanged. Otherwise the
free space is handed out greedily in rule order, and a product may receive less than it
asked for, or 0:
- `product_id_ascending`: P001 first, then P002, ...
- `unit_margin_descending`: highest `selling_price - purchase_cost` first. Ties are
  broken by product id.

For each policy we compare `unconstrained` with `storage:product_id_ascending` and
`storage:unit_margin_descending`. All six runs use the same demand array, so differences
come only from the policy and the rule.

## NumPy usage
Demand is one `rng.poisson(lam, size=(days, n_products))` call with
`np.random.default_rng(seed)`. In the engine, each day is a vector operation over all
products (`np.minimum` for sales, `policy.order_quantity` with `np.where`). Money is
computed afterwards for all days at once: for example, `sold * selling_price` broadcasts
a price row over the `(days, n_products)` array. Totals use `sum(axis=0)`. The engine
loops over days only, because each day depends on the previous day's stock.

## Modelling assumptions
- Historical sales equal historical demand (the shop had no stock shortages).
- Future daily demand per product is Poisson with the historical daily mean. This gives
  non-negative whole counts that vary around that average, independent across days and
  products.
- Prices and costs stay constant. Unmet demand is lost for good (no backorders).
- Daily order: receive yesterday's orders, sell `min(demand, stock)`, record lost sales,
  charge holding cost on end-of-day stock, then place orders for the next morning.
- Each product with a positive order pays the fixed order cost once that day. A zero
  quantity means no order and no cost.
- Final-day orders are recorded and charged, but never arrive. They are reported as
  `outstanding_order`, separate from `final_stock`. Final inventory value (stock at
  purchase cost) is reported separately and is not subtracted as cost of goods sold.

## Limitations
1. Results come from **one** demand path (one seed). Another seed could rank the
   policies or rules differently, and we report no spread or confidence interval.
2. Demand has no trend, weekday pattern or seasonality, and products are independent.
   The constant Poisson mean is a strong simplification of real shop sales.
3. Greedy allocation can starve products late in the order (high ids or low margins).
   A product that gets only a few units still pays the full €1.00 order cost, and the
   rules ignore how urgently each product needs stock.
4. Policy parameters (threshold, quantity, target) are shared by all products, although
   demand differs a lot between products.
5. Holding cost is a modelling cost rounded to whole cents per unit per day. There is no
   lead time beyond one night and no supplier limit.

## Output behaviour
- `validation_report.txt` is written on every run (also when the input is valid) and
  replaces the previous one.
- `historical_summary.csv`, `daily_simulation.csv`, `policy_comparison.csv` and
  `report.txt` in `results/storage/` are **replaced** on every run.
- Imports never add duplicates (see above).
- Every simulation run is **appended** to `simulation_runs` with a new `run_id`, its
  scenario, policy, seed and effective configuration (JSON). Its daily rows go into
  `daily_results`. Re-running therefore adds new runs with identical numbers, and the
  run summary query shows the full history.
