"""Everything SQLite: tables, imports, summaries, saved runs.   OWNER: Person B

Spec: "Validation and persistence" + "Required SQL summaries".
Rules: always use "?" placeholders (parameterised queries), open connections
with `with`, and wrap each import/save in a transaction.

TODO
[ ] create_tables(connection)
      products(product_id TEXT PRIMARY KEY, name, category,
               purchase_cost_cents INTEGER CHECK > 0, selling_price_cents ...,
               initial_stock INTEGER CHECK >= 0)
      historical_sales(date, product_id REFERENCES products,
               units_sold INTEGER CHECK >= 0, PRIMARY KEY (date, product_id))
      simulation_runs(run_id INTEGER PRIMARY KEY, created_at, policy,
               scenario, seed, config_json)        <- stores effective config
      daily_results(run_id REFERENCES simulation_runs, day, product_id,
               opening_stock, received, demand, sold, lost, closing_stock,
               ordered, revenue_cents, cogs_cents, holding_cost_cents,
               order_cost_cents, PRIMARY KEY (run_id, day, product_id))
[ ] import_products(connection, products)
[ ] import_sales(connection, sales)
      importing the same file twice must NOT duplicate rows (720 rows stay 720).
      Decide + document what happens if a row exists with a DIFFERENT value
      (e.g. reject the whole import, or overwrite). Write it in design_note.md.
[ ] SQL summaries (return lists of tuples):
      units_and_revenue_by_product(connection)
      revenue_by_category(connection)            <- must use a JOIN
      best_sellers(connection, start_date, end_date)
      simulation_runs_summary(connection)
[ ] mean_daily_demand(connection) -> dict product_id -> float
      (AVG in SQL; used by demand.py)
[ ] save_run(connection, run_info, daily_rows) -> run_id

Check your numbers against checks/expected_historical_by_product.csv.
Tests: tests/test_database.py
"""
