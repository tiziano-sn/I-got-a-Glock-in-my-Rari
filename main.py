"""Command-line entry point. The ONLY file that prints to the user.

Usage (run from the project folder):

    python main.py --config config/storage.toml validate
    python main.py --config config/storage.toml import    create tables + import CSVs
    python main.py --config config/storage.toml summary   import + SQL summaries
    python main.py --config config/storage.toml simulate  import + simulate + outputs
    python main.py --config config/storage.toml all       everything (full demo)

This file contains no calculations: every command only calls functions from
the inventory/ package and prints the outcome. Errors are caught here, shown
as a clear message, and turned into exit code 1.
"""

import argparse
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from inventory import pipeline
from inventory.config import ConfigError, load_and_validate
from inventory.reporting import cents_to_text
from inventory.validation import ValidationError, validate_inputs

COMMANDS = ["validate", "import", "summary", "simulate", "all"]


def build_parser() -> argparse.ArgumentParser:
    """Describe the command-line options."""
    parser = argparse.ArgumentParser(
        description="Small business inventory and profitability simulator."
    )
    parser.add_argument(
        "--config",
        type=Path,
        required=True,
        help="Path to the TOML configuration file, e.g. config/storage.toml",
    )
    parser.add_argument("command", choices=COMMANDS, help="What to do.")
    parser.add_argument(
        "--start",
        help="First date (YYYY-MM-DD) for the best-sellers summary "
        "(default: first date of the sales history).",
    )
    parser.add_argument(
        "--end",
        help="Last date (YYYY-MM-DD) for the best-sellers summary "
        "(default: last date of the sales history).",
    )
    return parser


def run_validate(config: dict) -> tuple[dict, list]:
    """Validate the input CSV files and write validation_report.txt."""
    paths = config["paths"]
    report_path = paths["output_directory"] / "validation_report.txt"
    products, sales = validate_inputs(
        paths["products"], paths["historical_sales"], report_path
    )
    print(f"Input is valid: {len(products)} products, {len(sales)} sales records.")
    print(f"Report written to {report_path}")
    return products, sales


def run_import(connection: sqlite3.Connection, products: dict, sales: list) -> None:
    """Import the validated CSV data into SQLite (no duplicates)."""
    new_products, new_sales = pipeline.import_data(connection, products, sales)
    print(
        f"Imported {new_products} new products and {new_sales} new sales records "
        f"(unchanged records already in the database are skipped)."
    )


def run_summary(
    connection: sqlite3.Connection, config: dict, date_range: tuple[str, str]
) -> None:
    """Print the SQL summaries and write historical_summary.csv.

    date_range only limits the best-sellers summary (--start/--end).
    """
    summaries = pipeline.historical_summaries(connection, date_range)
    print(f"\nHistorical sales {date_range[0]} to {date_range[1]}")
    print(f"{'product':<8} {'name':<14} {'units':>7} {'revenue':>10}")
    for product_id, name, units, revenue in summaries["units_and_revenue"]:
        print(f"{product_id:<8} {name:<14} {units:>7} {cents_to_text(revenue):>10}")
    print("\nRevenue by category")
    for category, revenue in summaries["by_category"]:
        print(f"  {category:<14} {cents_to_text(revenue):>10}")
    print(f"\nBest sellers (units) from {date_range[0]} to {date_range[1]}")
    for rank, (product_id, name, units, _revenue) in enumerate(
        summaries["best_sellers"][:3], start=1
    ):
        print(f"  {rank}. {product_id} {name} ({units} units)")
    path = pipeline.write_summaries(
        config["paths"]["output_directory"], summaries, date_range
    )
    print(f"Written {path}")


def run_simulate(
    connection: sqlite3.Connection,
    config: dict,
    products: dict,
    date_range: tuple[str, str],
) -> None:
    """Run the policy comparison, save the runs and write the output files."""
    comparisons, daily = pipeline.run_comparison(connection, config, products)
    print(f"\nSimulated {config['days']} days, seed {config['seed']}")
    print(f"{'run':>4} {'policy':<15} {'scenario':<31} {'operating':>10} {'lost':>6}")
    for item in comparisons:
        shop = item["summary"]["SHOP"]
        print(
            f"{item['run_id']:>4} {item['policy']:<15} {item['scenario']:<31} "
            f"{cents_to_text(shop['operating_result']):>10} {shop['units_lost']:>6}"
        )
    for path in pipeline.write_outputs(
        config, products, comparisons, daily, date_range
    ):
        print(f"Written {path}")
    path = pipeline.write_runs_summary(connection, config)
    print(f"Written {path} (all runs saved in the database so far)")


def main() -> int:
    """Run the chosen command and return the exit code (0 = success)."""
    args = build_parser().parse_args()

    try:
        config = load_and_validate(args.config)
        print(f"Configuration: {config['config_path'].name} (seed {config['seed']})")

        # Every command needs valid input, so validation always runs first.
        products, sales = run_validate(config)
        if args.command == "validate":
            return 0

        history = pipeline.sales_date_range(sales)
        best_seller_range = (args.start or history[0], args.end or history[1])
        pipeline.check_dates(best_seller_range)
        # Before importing: initial stock must fit in storage (extension B).
        pipeline.check_capacity(config, products)
        # closing() closes the connection; each import/save is its own
        # transaction inside database.py.
        with closing(pipeline.connect(config["paths"]["database"])) as connection:
            run_import(connection, products, sales)
            if args.command in ("summary", "all"):
                run_summary(connection, config, best_seller_range)
            if args.command in ("simulate", "all"):
                run_simulate(connection, config, products, history)

    except ConfigError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 1
    except ValidationError as error:
        print(f"Validation failed: {error}", file=sys.stderr)
        return 1
    except sqlite3.Error as error:
        print(f"Database error: {error}", file=sys.stderr)
        return 1
    except ValueError as error:
        # Conflicting re-import, or initial stock above storage capacity.
        print(f"Cannot continue: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"File error: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
