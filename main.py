"""Command-line entry point. The ONLY file that prints to the user.

Usage (run from the project folder):

    python main.py --config config/storage.toml validate
    python main.py --config config/storage.toml import      (Person B)
    python main.py --config config/storage.toml summary     (Person B)
    python main.py --config config/storage.toml simulate    (Persons C + D)
    python main.py --config config/storage.toml all         (full demo)

This file contains no calculations: every command only calls functions from
the inventory/ package and prints the outcome. Errors are caught here, shown
as a clear message, and turned into exit code 1.
"""

import argparse
import sys
from pathlib import Path

from inventory.config import ConfigError, load_and_validate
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


def main() -> int:
    """Run the chosen command and return the exit code (0 = success)."""
    args = build_parser().parse_args()

    try:
        config = load_and_validate(args.config)
        print(f"Configuration: {config['config_path'].name} (seed {config['seed']})")

        # Every command needs valid input, so validation always runs first.
        # The later steps (Persons B, C, D) will use the returned
        # (products, sales); until then the result is not needed.
        run_validate(config)

        if args.command in ("import", "summary", "simulate", "all"):
            # TODO (Persons B, C, D): call database / simulation / reporting here.
            print(f"The '{args.command}' command is not implemented yet.")
            return 1

    except ConfigError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 1
    except ValidationError as error:
        print(f"Validation failed: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"File error: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
