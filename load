"""First checkpoint: load the project's settings and input CSV files.

This is a starter, not the completed validator or simulation application.
CSV values are still strings; conversion and validation are the next step.
"""

import argparse
import csv
from pathlib import Path
import sys
import tomllib


def load_config(path: Path) -> dict:
    """Read a TOML settings file into a Python dictionary."""
    # tomllib.load needs a file opened in binary mode ("rb").
    with path.open("rb") as file:
        return tomllib.load(file)


def load_csv(path: Path) -> list[dict[str, str]]:
    """Read each CSV row as a dictionary keyed by its column headings."""
    with path.open("r", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def main() -> int:
    """Load the chosen configuration and print a short input summary."""
    parser = argparse.ArgumentParser(
        description="Checkpoint 1: load inventory configuration and input files."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).resolve().parent / "config" / "core.toml",
        help="Path to a TOML file (default: this project's config/core.toml).",
    )
    args = parser.parse_args()
    config_path = args.config.resolve()

    try:
        config = load_config(config_path)

        # Resolve the CSV paths relative to the TOML file's folder.
        products_path = (
            config_path.parent / config["files"]["products"]
        ).resolve()
        sales_path = (
            config_path.parent / config["files"]["historical_sales"]
        ).resolve()

        products = load_csv(products_path)
        sales = load_csv(sales_path)
        days = config["simulation"]["days"]
        seed = config["simulation"]["seed"]

    except FileNotFoundError as error:
        print(f"File not found: {error.filename}", file=sys.stderr)
        return 1
    except (tomllib.TOMLDecodeError, csv.Error, UnicodeDecodeError) as error:
        print(f"Could not parse an input file: {error}", file=sys.stderr)
        return 1
    except (KeyError, TypeError) as error:
        print(f"Could not read the configuration structure: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"Could not open an input file: {error}", file=sys.stderr)
        return 1

    print(f"Configuration: {config_path.name}")
    print(f"Simulation days: {days}")
    print(f"Random seed: {seed}")
    print(f"Products loaded: {len(products)}")
    print(f"Historical sales rows loaded: {len(sales)}")
    print("\nCheckpoint complete: the settings and CSV files can be read.")
    print("Full input validation, SQLite and simulation are not implemented yet.")
    return 0


if __name__ == "__main__":
    # This runs main() when you execute this file, and returns its exit status.
    raise SystemExit(main())
