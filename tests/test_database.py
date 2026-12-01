"""test_database.py saves the shop's data in a SQL database
and checks that the summaries match the expected values. It also checks that
the import functions handle duplicate and conflicting rows correctly. It uses a
temporary database for testing.
"""

import csv
import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest

from inventory.database import (
    best_sellers,
    create_tables,
    historical_summary_by_product,
    import_products,
    import_sales,
    mean_daily_demand,
    revenue_by_category,
    save_run,
    simulation_runs_summary,
    units_and_revenue_by_product,
)


def test_create_tables(tmp_path: Path) -> None:
    """this creates a temporary database from scratch
    and checks that the four tables exist."""
    db_file = tmp_path / "test.sqlite"
    with sqlite3.connect(db_file) as conn:
        create_tables(conn)
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
    assert tables == {
        "products",
        "historical_sales",
        "simulation_runs",
        "daily_results",
    }


def test_import_sales_twice_stays_720_and_rejects_conflict(tmp_path: Path) -> None:
    """using the same data would add nothing to the project. So this function
    generates 720 rows of sales data for 2 products over 360 days
    (same as the official database)."""
    db_file = tmp_path / "test.sqlite"
    products = [
        {
            "product_id": "P001",
            "name": "Notebook",
            "category": "Stationery",
            "purchase_cost_cents": 120,
            "selling_price_cents": 250,
            "initial_stock": 40,
        },
        {
            "product_id": "P002",
            "name": "Pen",
            "category": "Stationery",
            "purchase_cost_cents": 30,
            "selling_price_cents": 80,
            "initial_stock": 100,
        },
    ]
    # 2 products x 360 days = 720 rows
    sales_720 = [
        {
            "date": f"2026-{(day // 30) + 1:02d}-{(day % 30) + 1:02d}",
            "product_id": pid,
            "units_sold": (day + idx) % 10,
        }
        for day in range(360)
        for idx, pid in enumerate(["P001", "P002"])
    ]

    with sqlite3.connect(db_file) as conn:
        create_tables(conn)
        assert import_products(conn, products) == 2

        # First import inserts 720 rows
        assert import_sales(conn, sales_720) == 720
        assert (
            conn.execute("SELECT COUNT(*) FROM historical_sales").fetchone()[0] == 720
        )

        # Second identical import inserts 0 rows and keeps total at 720
        assert import_sales(conn, sales_720) == 0
        assert (
            conn.execute("SELECT COUNT(*) FROM historical_sales").fetchone()[0] == 720
        )

        # Conflicting value rejects the whole import and rolls back new rows
        conflicting_batch = [
            {"date": "2027-01-01", "product_id": "P001", "units_sold": 5},
            {"date": "2026-01-01", "product_id": "P001", "units_sold": 999},
        ]
        with pytest.raises(ValueError):
            import_sales(conn, conflicting_batch)

        # 2027-01-01 was rolled back, so count is still 720
        assert (
            conn.execute("SELECT COUNT(*) FROM historical_sales").fetchone()[0] == 720
        )


def test_sql_summaries_and_empty_date_range(tmp_path: Path) -> None:
    db_file = tmp_path / "test.sqlite"
    products = [
        {
            "product_id": "P001",
            "name": "Notebook",
            "category": "Stationery",
            "purchase_cost_cents": 120,
            "selling_price_cents": 250,
            "initial_stock": 40,
        },
        {
            "product_id": "P002",
            "name": "Pen",
            "category": "Office",
            "purchase_cost_cents": 30,
            "selling_price_cents": 80,
            "initial_stock": 100,
        },
    ]
    sales = [
        {"date": "2026-01-01", "product_id": "P001", "units_sold": 8},
        {"date": "2026-01-01", "product_id": "P002", "units_sold": 15},
        {"date": "2026-01-02", "product_id": "P001", "units_sold": 6},
        {"date": "2026-01-02", "product_id": "P002", "units_sold": 12},
    ]

    with sqlite3.connect(db_file) as conn:
        create_tables(conn)
        import_products(conn, products)
        import_sales(conn, sales)

        # 1. Units and revenue by product
        assert units_and_revenue_by_product(conn) == [
            ("P001", "Notebook", 14, 3500),
            ("P002", "Pen", 27, 2160),
        ]

        # 2. Revenue by category (JOIN)
        assert revenue_by_category(conn) == [
            ("Stationery", 3500),
            ("Office", 2160),
        ]

        # 3. Best sellers in a date range
        assert best_sellers(conn, "2026-01-01", "2026-01-02") == [
            ("P002", "Pen", 27, 2160),
            ("P001", "Notebook", 14, 3500),
        ]

        # 4. Empty date range -> empty list, no crash
        assert best_sellers(conn, "2029-01-01", "2029-12-31") == []


def test_mean_daily_demand_and_save_run(tmp_path: Path) -> None:
    """this test checks that the mean daily demand is calculated correctly
    and that a simulation run can be saved and retrieved."""
    db_file = tmp_path / "test.sqlite"
    products = [
        {
            "product_id": "P001",
            "name": "Notebook",
            "category": "Stationery",
            "purchase_cost_cents": 120,
            "selling_price_cents": 250,
            "initial_stock": 40,
        },
        {
            "product_id": "P002",
            "name": "Pen",
            "category": "Office",
            "purchase_cost_cents": 30,
            "selling_price_cents": 80,
            "initial_stock": 100,
        },
    ]
    sales = [
        {"date": "2026-01-01", "product_id": "P001", "units_sold": 8},
        {"date": "2026-01-01", "product_id": "P002", "units_sold": 15},
        {"date": "2026-01-02", "product_id": "P001", "units_sold": 6},
        {"date": "2026-01-02", "product_id": "P002", "units_sold": 12},
    ]

    with sqlite3.connect(db_file) as conn:
        create_tables(conn)
        import_products(conn, products)
        import_sales(conn, sales)

        # 1. Average daily demand for demand.py
        assert mean_daily_demand(conn) == {"P001": 7.0, "P002": 13.5}

        # 2. Save a simulation run and read it back via simulation_runs_summary
        run_id = save_run(
            conn,
            run_info={
                "policy": "FixedQuantityPolicy",
                "scenario": "no_limit",
                "seed": 42,
                "config": {"days": 60, "threshold": 10},
            },
            daily_rows=[
                {
                    "day": 1,
                    "product_id": "P001",
                    "opening_stock": 40,
                    "received": 0,
                    "demand": 8,
                    "sold": 8,
                    "lost": 0,
                    "closing_stock": 32,
                    "ordered": 0,
                    "revenue_cents": 2000,
                    "cogs_cents": 960,
                    "holding_cost_cents": 320,
                    "order_cost_cents": 0,
                }
            ],
        )
        assert run_id == 1

        runs = simulation_runs_summary(conn)
        assert len(runs) == 1
        assert runs[0][0] == 1
        assert runs[0][2] == "FixedQuantityPolicy"
        assert runs[0][3] == "no_limit"
        assert runs[0][4] == 42
        assert runs[0][5] == 8  # total_sold
        assert runs[0][11] == 720  # operating_result_cents (2000 - 960 - 320 - 0)


def test_real_data_matches_expected_csv(tmp_path: Path) -> None:
    """this test imports the real products.csv and historical_sales.csv
    and then checks that the historical_summary_by_product results match
    the expected CSV file."""
    repo_root = Path(__file__).resolve().parent.parent
    products_csv = repo_root / "data" / "products.csv"
    sales_csv = repo_root / "data" / "historical_sales.csv"
    expected_csv = repo_root / "checks" / "expected_historical_by_product.csv"

    with products_csv.open(newline="", encoding="utf-8") as f:
        products = [
            {
                "product_id": row["product_id"],
                "name": row["name"],
                "category": row["category"],
                "purchase_cost_cents": int(Decimal(row["purchase_cost"]) * 100),
                "selling_price_cents": int(Decimal(row["selling_price"]) * 100),
                "initial_stock": int(row["initial_stock"]),
            }
            for row in csv.DictReader(f)
        ]

    with sales_csv.open(newline="", encoding="utf-8") as f:
        sales = [
            {
                "date": row["date"],
                "product_id": row["product_id"],
                "units_sold": int(row["units_sold"]),
            }
            for row in csv.DictReader(f)
        ]

    db_file = tmp_path / "real_check.sqlite"
    with sqlite3.connect(db_file) as conn:
        create_tables(conn)
        assert import_products(conn, products) == 8
        assert import_sales(conn, sales) == 720
        # Importing the real historical_sales.csv a second time keeps 720 rows
        assert import_sales(conn, sales) == 0
        assert (
            conn.execute("SELECT COUNT(*) FROM historical_sales").fetchone()[0] == 720
        )

        actual_rows = historical_summary_by_product(conn)

    with expected_csv.open(newline="", encoding="utf-8") as f:
        expected_rows = list(csv.DictReader(f))

    assert len(actual_rows) == len(expected_rows) == 8
    for actual, exp in zip(actual_rows, expected_rows, strict=True):
        pid, days, units, mean_u, rev_c, cogs_c, gp_c = actual
        assert pid == exp["product_id"]
        assert days == int(exp["days"])
        assert units == int(exp["units_sold"])
        assert round(mean_u, 8) == round(float(exp["mean_daily_units"]), 8)
        assert f"{rev_c / 100:.2f}" == exp["revenue"]
        assert f"{cogs_c / 100:.2f}" == exp["cost_of_goods_sold"]
        assert f"{gp_c / 100:.2f}" == exp["gross_profit"]
