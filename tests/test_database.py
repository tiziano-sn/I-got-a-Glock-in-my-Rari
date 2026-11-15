"""Tests for inventory/database.py.              OWNER: Person B

Use a temporary database (pytest's tmp_path), never working/inventory.sqlite.
[ ] importing historical_sales.csv twice still gives 720 rows, same totals
[ ] units/revenue by product match checks/expected_historical_by_product.csv
[ ] revenue by category, best sellers in a date range
[ ] empty date range -> empty result, not a crash (zero-activity case)
[ ] a saved run can be read back in the runs summary
"""
