"""Connect the modules into the four workflow steps used by main.py.

Nothing here prints or reads command-line arguments: every function takes
validated data, does its work and returns results, so main.py only has to
call these functions and show the outcome.

    import_data       create tables + import products and sales (no duplicates)
    write_summaries   SQL summaries -> historical_summary.csv
    run_comparison    one demand array -> every (policy, scenario) run -> database
    write_outputs     daily_simulation.csv, policy_comparison.csv, report.txt

Scenarios: "unconstrained" (no capacity limit, for reference) and one
"storage:<rule>" scenario per configured allocation rule. All runs in one
comparison share the SAME demand array, so differences come from the policy
and the allocation rule, not from random luck.
"""

import json
import sqlite3
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

from inventory import database, reporting
from inventory.demand import generate_demand
from inventory.policies import build_policies
from inventory.simulation import daily_rows, run_simulation, summarise
from inventory.storage import check_initial_stock, make_order_limiter

UNCONSTRAINED = "unconstrained"


def euros_to_cents(amount: float) -> int:
    """Convert a configured euro amount to integer cents (round half up).

    str() first, so 0.02 becomes Decimal("0.02") and not 0.0200000000000000004.
    """
    cents = Decimal(str(amount)) * 100
    return int(cents.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def sales_date_range(sales: list[tuple]) -> tuple[str, str]:
    """Return the first and last ISO date of the validated sales history."""
    dates = [sale_date for sale_date, _product_id, _units in sales]
    return min(dates).isoformat(), max(dates).isoformat()


def check_dates(date_range: tuple[str, str]) -> None:
    """Raise ValueError unless both dates are ISO dates and start <= end."""
    start, end = (date.fromisoformat(text) for text in date_range)
    if start > end:
        raise ValueError(f"start date {start} is after end date {end}")


def connect(database_path: Path) -> sqlite3.Connection:
    """Open the SQLite database, creating its folder and tables if needed."""
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path)
    database.create_tables(connection)
    return connection


def import_data(
    connection: sqlite3.Connection, products: dict[str, dict], sales: list[tuple]
) -> tuple[int, int]:
    """Import validated products and sales; return the numbers of NEW rows.

    Re-importing unchanged records inserts nothing. A record that conflicts
    with a stored one raises ValueError and the whole import is rolled back.
    """
    product_rows = [
        (
            product_id,
            product["name"],
            product["category"],
            product["purchase_cost"],
            product["selling_price"],
            product["initial_stock"],
        )
        for product_id, product in sorted(products.items())
    ]
    sale_rows = [
        (sale_date.isoformat(), product_id, units)
        for sale_date, product_id, units in sales
    ]
    new_products = database.import_products(connection, product_rows)
    new_sales = database.import_sales(connection, sale_rows)
    return new_products, new_sales


def historical_summaries(
    connection: sqlite3.Connection, date_range: tuple[str, str]
) -> dict[str, list[tuple]]:
    """Run the required SQL summaries over the stored history."""
    return {
        "by_product": database.historical_summary_by_product(connection),
        "units_and_revenue": database.units_and_revenue_by_product(connection),
        "by_category": database.revenue_by_category(connection),
        "best_sellers": database.best_sellers(connection, *date_range),
        "runs": database.simulation_runs_summary(connection),
    }


def write_summaries(
    output_directory: Path, summaries: dict[str, list[tuple]], date_range: tuple
) -> Path:
    """Write historical_summary.csv and return its path."""
    path = output_directory / "historical_summary.csv"
    reporting.write_historical_summary(
        path,
        summaries["by_product"],
        summaries["by_category"],
        summaries["best_sellers"],
        date_range,
    )
    return path


def effective_config_json(config: dict, scenario: str, policy: str) -> str:
    """The configuration that produced one run, as JSON for the database."""
    return json.dumps(
        {
            "config_file": str(config["config_path"]),
            "days": config["days"],
            "seed": config["seed"],
            "currency": config["currency"],
            "demand_model": config["demand_model"],
            "holding_cost_per_unit_per_day": config["holding_cost_per_unit_per_day"],
            "fixed_order_cost": config["fixed_order_cost"],
            "policy": policy,
            "policy_parameters": config["policies"][policy],
            "scenario": scenario,
            "storage": config["storage"],
        },
        sort_keys=True,
    )


def scenarios(config: dict) -> list[str]:
    """The scenarios to compare: unconstrained plus one per allocation rule."""
    names = [UNCONSTRAINED]
    if config["storage"] is not None:
        names += [f"storage:{rule}" for rule in config["storage"]["allocation_rules"]]
    return names


def run_comparison(
    connection: sqlite3.Connection, config: dict, products: dict[str, dict]
) -> tuple[list[dict], list[dict]]:
    """Simulate every (policy, scenario) pair on one shared demand array.

    Every run is saved to the database (appended, with a new run_id).
    Returns (comparisons, daily) where comparisons hold one summarise()
    result per run and daily holds the per-day rows of all runs.
    """
    storage = config["storage"]
    if storage is not None:
        # Spec: reject initial stock that does not fit before simulating.
        check_initial_stock(products, storage["capacity_units"])

    means = database.mean_daily_demand(connection)
    missing = set(products) - set(means)
    if missing:
        raise ValueError(f"No stored history for products: {sorted(missing)}")
    demand = generate_demand(
        {pid: means[pid] for pid in products}, config["days"], config["seed"]
    )
    holding_cents = euros_to_cents(config["holding_cost_per_unit_per_day"])
    order_cents = euros_to_cents(config["fixed_order_cost"])

    comparisons: list[dict] = []
    daily: list[dict[str, Any]] = []
    for policy_name, policy in build_policies(config["policies"]).items():
        for scenario in scenarios(config):
            limiter = None
            if scenario != UNCONSTRAINED:
                rule = scenario.removeprefix("storage:")
                limiter = make_order_limiter(products, storage["capacity_units"], rule)
            result = run_simulation(
                products, demand, policy, holding_cents, order_cents, limiter
            )
            rows = daily_rows(result)
            run_id = database.save_run(
                connection,
                {
                    "policy": policy_name,
                    "scenario": scenario,
                    "seed": config["seed"],
                    "config_json": effective_config_json(config, scenario, policy_name),
                },
                rows,
            )
            comparisons.append(
                {
                    "run_id": run_id,
                    "scenario": scenario,
                    "policy": policy_name,
                    "summary": summarise(result, products),
                }
            )
            daily += [{"run_id": run_id, "scenario": scenario, **row} for row in rows]
    return comparisons, daily


def check_capacity(config: dict, products: dict[str, dict]) -> None:
    """Reject initial stock above storage capacity BEFORE anything is imported."""
    if config["storage"] is not None:
        check_initial_stock(products, config["storage"]["capacity_units"])


def write_runs_summary(connection: sqlite3.Connection, config: dict) -> Path:
    """SQL summary of every saved run -> simulation_runs_summary.csv."""
    path = config["paths"]["output_directory"] / "simulation_runs_summary.csv"
    reporting.write_runs_summary(path, database.simulation_runs_summary(connection))
    return path


def write_outputs(
    config: dict,
    products: dict[str, dict],
    comparisons: list[dict],
    daily: list[dict],
    date_range: tuple[str, str],
) -> list[Path]:
    """Write the simulation output files (replacing old ones); return paths."""
    folder = config["paths"]["output_directory"]
    paths = [
        folder / "daily_simulation.csv",
        folder / "policy_comparison.csv",
        folder / "report.txt",
    ]
    reporting.write_daily_simulation(paths[0], daily)
    reporting.write_policy_comparison(paths[1], comparisons)
    reporting.write_report(paths[2], comparisons, config, products, date_range)
    return paths
