"""Read and validate products.csv and historical_sales.csv.   OWNER: Person A

Spec: "Student specifications: input and SQL" + "Validation and persistence".
Use the files in validation/ as test cases (see README.txt there).

Idea: do NOT stop at the first error. Collect every problem in a list of
strings like "historical_sales.csv row 2: units_sold '-1' is negative",
then write them all to validation_report.txt.

TODO
[ ] read_products(path) -> (products, errors)
      products: dict keyed by product_id -> dict of converted values
      money converted to integer CENTS (1.20 -> 120), see docs/design_note.md
      checks: unique product_id (use a set), purchase_cost > 0,
              selling_price > 0, initial_stock integer >= 0
[ ] read_sales(path, products) -> (sales, errors)
      sales: list of tuples (date, product_id, units_sold)
      checks: valid ISO date (datetime.date.fromisoformat),
              product_id exists in products, units_sold integer >= 0,
              each (date, product_id) pair at most once (use a set)
[ ] check_completeness(sales, products) -> errors
      same date window for every product, >= 30 consecutive days,
      no missing product-date pairs
[ ] write_validation_report(path, errors) -> None
      always write the file; say "VALID" or "INVALID" + list the problems
[ ] raise ValidationError (defined here) if errors is not empty,
    so main.py stops before the simulation

Tests: tests/test_validation.py
"""
