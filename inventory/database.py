"""SQLite storage for tables, imports, summaries and simulations runs.   OWNER: Isabel
This specific module handles data validation and persistance besides the required SQL
summaries.
Parameterised queries always use "?" placeholders , open connections
with `with`, and imports and saved runs are wrapped in transactions.

It creates four tables: products, historical_sales, simulation_runs, daily_results.
Money is stored in cents (as an integer).
When data is imported again, identical rows are skipped. In the case that a row has the
same key as an existing row but different values, the import raises ValueError and
is rolled back.

The summary functions return product sales and revenue (units_and_revenue_by_product),
category revenue (revenue_by_category (JOIN)),
best sellers for a date range (best_sellers), simulation run results
(simulation_runs_summary), historical product
summaries (historical_summary_by_product) and average daily demand (mean_daily_demand).
"""

import json
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from typing import Any


def create_tables(connection: sqlite3.Connection) -> None:
    """Create the four tables without removing any existing data.

    Call this before importing data or saving a simulation run.
    Also, opening stock is the stock available before that morning's deliveries.
    Moreover, all stored monetary amounts are integer cents.
    """
    if connection.in_transaction:
        raise RuntimeError("Create tables before starting an import or save.")

    # Enable foreign key checks for this connection.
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


def _to_product_tuple(
    product: Mapping[str, Any],
) -> tuple[str, str, str, int, int, int]:
    """Put one product dict into the products table's column order."""
    return (
        str(product["product_id"]),
        str(product["name"]),
        str(product["category"]),
        int(product["purchase_cost_cents"]),
        int(product["selling_price_cents"]),
        int(product["initial_stock"]),
    )


def _to_sale_tuple(sale: Mapping[str, Any]) -> tuple[str, str, int]:
    """Put one sales dict into (date, product_id, units_sold) order."""
    return (str(sale["date"]), str(sale["product_id"]), int(sale["units_sold"]))


def import_products(
    connection: sqlite3.Connection, products: Iterable[Mapping[str, Any]]
) -> int:
    """Import products in one transaction and return the number of new rows added."""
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
                SELECT name, category, purchase_cost_cents, selling_price_cents,
                       initial_stock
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


def import_sales(
    connection: sqlite3.Connection, sales: Iterable[Mapping[str, Any]]
) -> int:
    """Import sales records and return the number of new rows added."""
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
    """Return Return each product's units sold and revenue (product_id, name,
    total_units_sold, total_revenue_cents)."""
    cursor = connection.execute(
        """
        SELECT
            p.product_id,
            p.name,
            COALESCE(SUM(s.units_sold), 0) AS total_units_sold,
            COALESCE(SUM(s.units_sold * p.selling_price_cents), 0)
                AS total_revenue_cents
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
    """Return total revenue for each category(category, total_revenue_cents) using an
    explicit JOIN."""
    cursor = connection.execute(
        """
        SELECT
            p.category,
            COALESCE(SUM(s.units_sold * p.selling_price_cents), 0)
                AS total_revenue_cents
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
    """Return sales totals for each product within the given date range.(product_id,
    name, units_sold, revenue_cents)."""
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
                SUM(d.revenue_cents - d.cogs_cents
                    - d.holding_cost_cents - d.order_cost_cents),
                0
            ) AS operating_result_cents
        FROM simulation_runs r
        LEFT JOIN daily_results d ON r.run_id = d.run_id
        GROUP BY r.run_id, r.created_at, r.policy, r.scenario, r.seed
        ORDER BY r.run_id ASC
        """
    )
    return [tuple(row) for row in cursor.fetchall()]


def mean_daily_demand(connection: sqlite3.Connection) -> dict[str, float]:
    """Return the average daily units sold for each product ({product_id: average daily
    units sold}) calculated with AVG in SQL."""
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


DAILY_COLUMNS = (
    "day",
    "product_id",
    "opening_stock",
    "received",
    "demand",
    "sold",
    "lost",
    "closing_stock",
    "ordered",
    "revenue_cents",
    "cogs_cents",
    "holding_cost_cents",
    "order_cost_cents",
)


def _to_daily_row_tuple(run_id: int, row: Mapping[str, Any]) -> tuple[Any, ...]:
    """Return a daily result dict (from simulation.daily_rows) in column order."""
    return (run_id, *(row[column] for column in DAILY_COLUMNS))


def save_run(
    connection: sqlite3.Connection,
    run_info: Mapping[str, Any],
    daily_rows: Sequence[Mapping[str, Any]],
) -> int:
    """Save a simulation run and its daily results, then return its ID."""
    if connection.in_transaction:
        raise RuntimeError("Finish active transaction before calling save_run.")

    connection.execute("PRAGMA foreign_keys = ON")

    policy = str(run_info["policy"])
    scenario = str(run_info["scenario"])
    seed = int(run_info["seed"])
    # The settings are stored as JSON and seed used for this run so they can be checked
    # later.

    config_json = json.dumps(run_info["config"], sort_keys=True)

    with connection:
        connection.execute("BEGIN")
        # SQLite fills in created_at automatically.
        cursor = connection.execute(
            """
            INSERT INTO simulation_runs (policy, scenario, seed, config_json)
            VALUES (?, ?, ?, ?)
            """,
            (policy, scenario, seed, config_json),
        )

        if cursor.lastrowid is None:
            raise RuntimeError("SQLite did not return a run_id.")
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
    """Return one row per product for historical_summary.csv. Meaning sales and profit
    figures for each product.

    Columns: (product_id, days, units_sold, mean_daily_units, revenue_cents,
    cogs_cents, gross_profit_cents).
    """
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
