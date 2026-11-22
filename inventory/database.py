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

import sqlite3


def create_tables(connection: sqlite3.Connection) -> None:
    """Create the four tables without deleting existing data.

    Call this before starting an import or saving a simulation run.
    Opening stock means stock before that morning's deliveries.
    All stored monetary amounts are integer cents.
    """
    if connection.in_transaction:
        raise RuntimeError("Create tables before starting an import or save.")

    # SQLite needs this enabled separately on every connection.
    connection.execute("PRAGMA foreign_keys = ON")

    statements = (
        """
        CREATE TABLE IF NOT EXISTS products (
            product_id TEXT NOT NULL PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            purchase_cost_cents INTEGER NOT NULL CHECK (purchase_cost_cents > 0),
            selling_price_cents INTEGER NOT NULL CHECK (selling_price_cents > 0),
            initial_stock INTEGER NOT NULL CHECK (initial_stock >= 0)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS historical_sales (
            date TEXT NOT NULL,
            product_id TEXT NOT NULL REFERENCES products(product_id),
            units_sold INTEGER NOT NULL CHECK (units_sold >= 0),
            PRIMARY KEY (date, product_id)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS simulation_runs (
            run_id INTEGER PRIMARY KEY,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            policy TEXT NOT NULL,
            scenario TEXT NOT NULL,
            seed INTEGER NOT NULL CHECK (seed >= 0),
            config_json TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS daily_results (
            run_id INTEGER NOT NULL REFERENCES simulation_runs(run_id),
            day INTEGER NOT NULL CHECK (day > 0),
            product_id TEXT NOT NULL REFERENCES products(product_id),
            opening_stock INTEGER NOT NULL CHECK (opening_stock >= 0),
            received INTEGER NOT NULL CHECK (received >= 0),
            demand INTEGER NOT NULL CHECK (demand >= 0),
            sold INTEGER NOT NULL CHECK (sold >= 0),
            lost INTEGER NOT NULL CHECK (lost >= 0),
            closing_stock INTEGER NOT NULL CHECK (closing_stock >= 0),
            ordered INTEGER NOT NULL CHECK (ordered >= 0),
            revenue_cents INTEGER NOT NULL CHECK (revenue_cents >= 0),
            cogs_cents INTEGER NOT NULL CHECK (cogs_cents >= 0),
            holding_cost_cents INTEGER NOT NULL CHECK (holding_cost_cents >= 0),
            order_cost_cents INTEGER NOT NULL CHECK (order_cost_cents >= 0),
            PRIMARY KEY (run_id, day, product_id),
            CHECK (sold + lost = demand),
            CHECK (closing_stock = opening_stock + received - sold)
        )
        """,
    )

    # Create all four tables in one transaction.
    with connection:
        connection.execute("BEGIN")
        for statement in statements:
            connection.execute(statement)

from collections.abc import Iterable, Mapping
from typing import Any


def _to_product_tuple(row: Any) -> tuple[str, str, str, int, int, int]:
    """Normalize a product dict, object, or 6-tuple into table column order."""
    if isinstance(row, Mapping):
        return (
            str(row["product_id"]),
            str(row["name"]),
            str(row["category"]),
            int(row["purchase_cost_cents"]),
            int(row["selling_price_cents"]),
            int(row["initial_stock"]),
        )
    if hasattr(row, "product_id"):
        return (
            str(row.product_id),
            str(row.name),
            str(row.category),
            int(row.purchase_cost_cents),
            int(row.selling_price_cents),
            int(row.initial_stock),
        )
    product_id, name, category, cost_cents, price_cents, stock = row
    return (
        str(product_id),
        str(name),
        str(category),
        int(cost_cents),
        int(price_cents),
        int(stock),
    )


def _to_sale_tuple(row: Any) -> tuple[str, str, int]:
    """Normalize a sales dict, object, or 3-tuple into (date, product_id, units_sold)."""
    if isinstance(row, Mapping):
        return (str(row["date"]), str(row["product_id"]), int(row["units_sold"]))
    if hasattr(row, "date"):
        return (str(row.date), str(row.product_id), int(row.units_sold))
    sale_date, product_id, units_sold = row
    return (str(sale_date), str(product_id), int(units_sold))


def import_products(connection: sqlite3.Connection, products: Iterable[Any]) -> int:
    """Import products in one transaction. Returns count of newly inserted rows."""
    if connection.in_transaction:
        raise RuntimeError("Finish active transaction before calling import_products.")

    connection.execute("PRAGMA foreign_keys = ON")
    inserted = 0

    with connection:
        connection.execute("BEGIN")
        for raw in products:
            product_id, name, category, cost_cents, price_cents, stock = (
                _to_product_tuple(raw)
            )
            existing = connection.execute(
                """
                SELECT name, category, purchase_cost_cents, selling_price_cents, initial_stock
                FROM products
                WHERE product_id = ?
                """,
                (product_id,),
            ).fetchone()

            incoming = (name, category, cost_cents, price_cents, stock)

            if existing is None:
                connection.execute(
                    """
                    INSERT INTO products (
                        product_id, name, category,
                        purchase_cost_cents, selling_price_cents, initial_stock
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (product_id, *incoming),
                )
                inserted += 1
            elif tuple(existing) != incoming:
                raise ValueError(
                    f"Conflicting product '{product_id}': "
                    f"existing={tuple(existing)}, incoming={incoming}"
                )

    return inserted


def import_sales(connection: sqlite3.Connection, sales: Iterable[Any]) -> int:
    """Import historical sales in one transaction. Returns count of newly inserted rows."""
    if connection.in_transaction:
        raise RuntimeError("Finish active transaction before calling import_sales.")

    connection.execute("PRAGMA foreign_keys = ON")
    inserted = 0

    with connection:
        connection.execute("BEGIN")
        for raw in sales:
            sale_date, product_id, units_sold = _to_sale_tuple(raw)
            existing = connection.execute(
                """
                SELECT units_sold
                FROM historical_sales
                WHERE date = ? AND product_id = ?
                """,
                (sale_date, product_id),
            ).fetchone()

            if existing is None:
                connection.execute(
                    """
                    INSERT INTO historical_sales (date, product_id, units_sold)
                    VALUES (?, ?, ?)
                    """,
                    (sale_date, product_id, units_sold),
                )
                inserted += 1
            elif int(existing[0]) != units_sold:
                raise ValueError(
                    f"Conflicting sales record for ({sale_date}, {product_id}): "
                    f"existing={existing[0]}, incoming={units_sold}"
                )

    return inserted

def units_and_revenue_by_product(
    connection: sqlite3.Connection,
) -> list[tuple[Any, ...]]:
    """Return (product_id, name, total_units_sold, total_revenue_cents) per product."""
    cursor = connection.execute(
        """
        SELECT
            p.product_id,
            p.name,
            COALESCE(SUM(s.units_sold), 0) AS total_units_sold,
            COALESCE(SUM(s.units_sold * p.selling_price_cents), 0) AS total_revenue_cents
        FROM products p
        LEFT JOIN historical_sales s ON p.product_id = s.product_id
        GROUP BY p.product_id, p.name
        ORDER BY p.product_id ASC
        """
    )
    return [tuple(row) for row in cursor.fetchall()]


def revenue_by_category(
    connection: sqlite3.Connection,
) -> list[tuple[Any, ...]]:
    """Return (category, total_revenue_cents) using an explicit JOIN."""
    cursor = connection.execute(
        """
        SELECT
            p.category,
            COALESCE(SUM(s.units_sold * p.selling_price_cents), 0) AS total_revenue_cents
        FROM products p
        JOIN historical_sales s ON p.product_id = s.product_id
        GROUP BY p.category
        ORDER BY total_revenue_cents DESC, p.category ASC
        """
    )
    return [tuple(row) for row in cursor.fetchall()]


def best_sellers(
    connection: sqlite3.Connection,
    start_date: str,
    end_date: str,
) -> list[tuple[Any, ...]]:
    """Return (product_id, name, total_units_sold, total_revenue_cents) in date range."""
    cursor = connection.execute(
        """
        SELECT
            p.product_id,
            p.name,
            SUM(s.units_sold) AS total_units_sold,
            SUM(s.units_sold * p.selling_price_cents) AS total_revenue_cents
        FROM historical_sales s
        JOIN products p ON s.product_id = p.product_id
        WHERE s.date BETWEEN ? AND ?
        GROUP BY p.product_id, p.name
        ORDER BY total_units_sold DESC, total_revenue_cents DESC, p.product_id ASC
        """,
        (start_date, end_date),
    )
    return [tuple(row) for row in cursor.fetchall()]


def simulation_runs_summary(
    connection: sqlite3.Connection,
) -> list[tuple[Any, ...]]:
    """Return summary tuples for every saved simulation run."""
    cursor = connection.execute(
        """
        SELECT
            r.run_id,
            r.created_at,
            r.policy,
            r.scenario,
            r.seed,
            COALESCE(SUM(d.sold), 0) AS total_sold,
            COALESCE(SUM(d.lost), 0) AS total_lost,
            COALESCE(SUM(d.revenue_cents), 0) AS total_revenue_cents,
            COALESCE(SUM(d.cogs_cents), 0) AS total_cogs_cents,
            COALESCE(SUM(d.holding_cost_cents), 0) AS total_holding_cost_cents,
            COALESCE(SUM(d.order_cost_cents), 0) AS total_order_cost_cents,
            COALESCE(
                SUM(d.revenue_cents - d.cogs_cents - d.holding_cost_cents - d.order_cost_cents),
                0
            ) AS operating_result_cents
        FROM simulation_runs r
        LEFT JOIN daily_results d ON r.run_id = d.run_id
        GROUP BY r.run_id, r.created_at, r.policy, r.scenario, r.seed
        ORDER BY r.run_id ASC
        """
    )
    return [tuple(row) for row in cursor.fetchall()]

import json
from collections.abc import Sequence


def mean_daily_demand(connection: sqlite3.Connection) -> dict[str, float]:
    """Return {product_id: average daily units sold} calculated with AVG in SQL."""
    cursor = connection.execute(
        """
        SELECT
            p.product_id,
            COALESCE(AVG(s.units_sold), 0.0) AS avg_daily_demand
        FROM products p
        LEFT JOIN historical_sales s ON p.product_id = s.product_id
        GROUP BY p.product_id
        ORDER BY p.product_id ASC
        """
    )
    return {str(row[0]): float(row[1]) for row in cursor.fetchall()}


def _to_daily_row_tuple(run_id: int, row: Any) -> tuple[Any, ...]:
    """Normalize a daily result dict, object, or 13-tuple into daily_results column order."""
    if isinstance(row, Mapping):
        return (
            run_id,
            int(row["day"]),
            str(row["product_id"]),
            int(row["opening_stock"]),
            int(row["received"]),
            int(row["demand"]),
            int(row["sold"]),
            int(row["lost"]),
            int(row["closing_stock"]),
            int(row["ordered"]),
            int(row["revenue_cents"]),
            int(row["cogs_cents"]),
            int(row["holding_cost_cents"]),
            int(row["order_cost_cents"]),
        )
    if hasattr(row, "day") and hasattr(row, "product_id"):
        return (
            run_id,
            int(row.day),
            str(row.product_id),
            int(row.opening_stock),
            int(row.received),
            int(row.demand),
            int(row.sold),
            int(row.lost),
            int(row.closing_stock),
            int(row.ordered),
            int(row.revenue_cents),
            int(row.cogs_cents),
            int(row.holding_cost_cents),
            int(row.order_cost_cents),
        )
    (
        day,
        product_id,
        opening_stock,
        received,
        demand,
        sold,
        lost,
        closing_stock,
        ordered,
        revenue_cents,
        cogs_cents,
        holding_cost_cents,
        order_cost_cents,
    ) = row
    return (
        run_id,
        int(day),
        str(product_id),
        int(opening_stock),
        int(received),
        int(demand),
        int(sold),
        int(lost),
        int(closing_stock),
        int(ordered),
        int(revenue_cents),
        int(cogs_cents),
        int(holding_cost_cents),
        int(order_cost_cents),
    )


def save_run(
    connection: sqlite3.Connection,
    run_info: Mapping[str, Any],
    daily_rows: Sequence[Any],
) -> int:
    """Save a simulation run and all its daily rows in one transaction. Returns run_id."""
    if connection.in_transaction:
        raise RuntimeError("Finish active transaction before calling save_run.")

    connection.execute("PRAGMA foreign_keys = ON")

    policy = str(run_info["policy"])
    scenario = str(run_info["scenario"])
    seed = int(run_info["seed"])
    if "config_json" in run_info:
        config_json = str(run_info["config_json"])
    else:
        config_json = json.dumps(run_info.get("config", {}), sort_keys=True)

    with connection:
        connection.execute("BEGIN")
        if "created_at" in run_info and run_info["created_at"] is not None:
            cursor = connection.execute(
                """
                INSERT INTO simulation_runs (created_at, policy, scenario, seed, config_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (str(run_info["created_at"]), policy, scenario, seed, config_json),
            )
        else:
            cursor = connection.execute(
                """
                INSERT INTO simulation_runs (policy, scenario, seed, config_json)
                VALUES (?, ?, ?, ?)
                """,
                (policy, scenario, seed, config_json),
            )

        run_id = int(cursor.lastrowid)

        for row in daily_rows:
            connection.execute(
                """
                INSERT INTO daily_results (
                    run_id, day, product_id,
                    opening_stock, received, demand, sold, lost,
                    closing_stock, ordered,
                    revenue_cents, cogs_cents, holding_cost_cents, order_cost_cents
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                _to_daily_row_tuple(run_id, row),
            )

    return run_id

def historical_summary_by_product(
    connection: sqlite3.Connection,
) -> list[tuple[str, int, int, float, int, int, int]]:
    """Return (product_id, days, units_sold, mean_daily_units, revenue_cents, cogs_cents, gross_profit_cents)."""
    cursor = connection.execute(
        """
        SELECT
            p.product_id,
            COUNT(s.date) AS days,
            COALESCE(SUM(s.units_sold), 0) AS units_sold,
            COALESCE(AVG(s.units_sold), 0.0) AS mean_daily_units,
            COALESCE(SUM(s.units_sold * p.selling_price_cents), 0) AS revenue_cents,
            COALESCE(SUM(s.units_sold * p.purchase_cost_cents), 0) AS cogs_cents,
            COALESCE(
                SUM(s.units_sold * (p.selling_price_cents - p.purchase_cost_cents)),
                0
            ) AS gross_profit_cents
        FROM products p
        LEFT JOIN historical_sales s ON p.product_id = s.product_id
        GROUP BY p.product_id
        ORDER BY p.product_id ASC
        """
    )
    return [
        (
            str(row[0]),
            int(row[1]),
            int(row[2]),
            float(row[3]),
            int(row[4]),
            int(row[5]),
            int(row[6]),
        )
        for row in cursor.fetchall()
    ]
