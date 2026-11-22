"""Read and validate products.csv and historical_sales.csv.   OWNER: Person A

Spec: "Student specifications: input and SQL" + "Validation and persistence".

The idea: do NOT stop at the first problem. Every problem is collected in a
list of messages such as
    "historical_sales.csv row 2: units_sold '-1' is negative"
and all of them are written to validation_report.txt, so the user can fix
everything at once. If the list is not empty, ValidationError is raised so
that the simulation never runs on bad data.

Public interface:
    validate_inputs(products_path, sales_path, report_path) -> (products, sales)
    ValidationError

Data returned (shared with the database and simulation modules):
    products: dict  product_id -> {"name", "category", "purchase_cost",
              "selling_price", "initial_stock"}   (money in integer cents)
    sales:    list of tuples (date, product_id, units_sold)
"""

import csv
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

PRODUCT_COLUMNS = [
    "product_id",
    "name",
    "category",
    "purchase_cost",
    "selling_price",
    "initial_stock",
]
SALES_COLUMNS = ["date", "product_id", "units_sold"]
MINIMUM_HISTORY_DAYS = 30


class ValidationError(Exception):
    """Raised when the input CSV files contain problems."""


# ---------------------------------------------------------------------------
# 2b. Converters: turn one text value into a number, or raise ValueError.
# ---------------------------------------------------------------------------


def parse_cents(text: str) -> int:
    """Convert a positive amount like '1.20' to integer cents (120)."""
    try:
        cents = Decimal(text) * 100
    except InvalidOperation:
        raise ValueError(f"'{text}' is not a valid money amount") from None
    if not cents.is_finite() or cents != cents.to_integral_value():
        raise ValueError(f"'{text}' must be a number with at most 2 decimals")
    if cents <= 0:
        raise ValueError(f"'{text}' must be positive")
    return int(cents)


def parse_non_negative_int(text: str) -> int:
    """Convert a string like '8' to a whole number that is >= 0."""
    try:
        value = int(text)
    except ValueError:
        raise ValueError(f"'{text}' is not a whole number") from None
    if value < 0:
        raise ValueError(f"'{text}' is negative")
    return value


# ---------------------------------------------------------------------------
# Helper: open a CSV file and check its header row.
# ---------------------------------------------------------------------------


def _read_csv_rows(
    path: Path, expected_columns: list[str], errors: list[str]
) -> list[dict]:
    """Return the rows of a CSV file as dictionaries.

    Problems (missing file, wrong header) are added to `errors` and an empty
    list is returned, so the caller simply has nothing to check.
    """
    try:
        with path.open("r", encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames != expected_columns:
                errors.append(
                    f"{path.name}: header must be {','.join(expected_columns)}, "
                    f"got {','.join(reader.fieldnames or [])}"
                )
                return []
            return list(reader)
    except FileNotFoundError:
        errors.append(f"File not found: {path}")
    except (UnicodeDecodeError, csv.Error) as error:
        errors.append(f"{path.name}: could not be read as a UTF-8 CSV file ({error})")
    return []


# ---------------------------------------------------------------------------
# 2c. Products
# ---------------------------------------------------------------------------


def read_products(path: Path) -> tuple[dict, list[str]]:
    """Read the product catalogue. Returns (products, errors)."""
    errors: list[str] = []
    products: dict[str, dict] = {}
    seen_ids: set[str] = set()  # a set, because we only care "seen or not"

    rows = _read_csv_rows(path, PRODUCT_COLUMNS, errors)
    # Row 1 is the header, so the first data row is row 2.
    for row_number, row in enumerate(rows, start=2):
        where = f"{path.name} row {row_number}"
        row_errors: list[str] = []
        if None in row:  # DictReader puts surplus fields under the key None
            errors.append(f"{where}: more fields than the header has columns")
            continue

        product_id = (row["product_id"] or "").strip()
        if not product_id:
            row_errors.append(f"{where}: product_id is empty")
        elif product_id in seen_ids:
            row_errors.append(f"{where}: duplicate product_id '{product_id}'")
        seen_ids.add(product_id)

        name = (row["name"] or "").strip()
        category = (row["category"] or "").strip()
        if not name:
            row_errors.append(f"{where}: name is empty")
        if not category:
            row_errors.append(f"{where}: category is empty")

        # Each number is converted separately, so one bad value does not
        # hide another bad value on the same row.
        values = {}
        for column, converter in [
            ("purchase_cost", parse_cents),
            ("selling_price", parse_cents),
            ("initial_stock", parse_non_negative_int),
        ]:
            try:
                values[column] = converter((row[column] or "").strip())
            except ValueError as error:
                row_errors.append(f"{where}: {column} {error}")

        if row_errors:
            errors.extend(row_errors)
        else:
            products[product_id] = {
                "name": name,
                "category": category,
                "purchase_cost": values["purchase_cost"],
                "selling_price": values["selling_price"],
                "initial_stock": values["initial_stock"],
            }

    if not rows and not errors:
        errors.append(f"{path.name}: the catalogue contains no products")
    return products, errors


# ---------------------------------------------------------------------------
# 2d. Historical sales
# ---------------------------------------------------------------------------


def read_sales(path: Path, products: dict) -> tuple[list[tuple], list[str]]:
    """Read the historical daily sales. Returns (sales, errors)."""
    errors: list[str] = []
    sales: list[tuple[date, str, int]] = []
    seen_pairs: set[tuple[date, str]] = set()

    rows = _read_csv_rows(path, SALES_COLUMNS, errors)
    for row_number, row in enumerate(rows, start=2):
        where = f"{path.name} row {row_number}"
        row_errors: list[str] = []
        if None in row:  # DictReader puts surplus fields under the key None
            errors.append(f"{where}: more fields than the header has columns")
            continue

        date_text = (row["date"] or "").strip()
        try:
            sale_date = date.fromisoformat(date_text)
        except ValueError:
            sale_date = None
            row_errors.append(
                f"{where}: date '{date_text}' is not a valid YYYY-MM-DD date"
            )

        product_id = (row["product_id"] or "").strip()
        if product_id not in products:
            row_errors.append(f"{where}: unknown product '{product_id}'")

        try:
            units = parse_non_negative_int((row["units_sold"] or "").strip())
        except ValueError as error:
            units = None
            row_errors.append(f"{where}: units_sold {error}")

        if sale_date is not None:
            pair = (sale_date, product_id)
            if pair in seen_pairs:
                row_errors.append(
                    f"{where}: duplicate record for {product_id} on {sale_date}"
                )
            seen_pairs.add(pair)

        if row_errors:
            errors.extend(row_errors)
        else:
            # No row errors means both fields parsed, so neither is None.
            assert sale_date is not None and units is not None
            sales.append((sale_date, product_id, units))

    return sales, errors


# ---------------------------------------------------------------------------
# 2e. Completeness: every product needs a row for every day.
# ---------------------------------------------------------------------------


def check_completeness(sales: list[tuple], products: dict) -> list[str]:
    """Check for missing product-date pairs and a long enough history."""
    if not products:
        return []  # the catalogue problem is already reported
    if not sales:
        return ["historical_sales: no valid sales records found"]

    errors: list[str] = []
    dates = [sale_date for sale_date, _, _ in sales]
    first, last = min(dates), max(dates)
    number_of_days = (last - first).days + 1
    all_days = [first + timedelta(days=i) for i in range(number_of_days)]

    if number_of_days < MINIMUM_HISTORY_DAYS:
        errors.append(
            f"historical_sales: only {number_of_days} days of history "
            f"({first} to {last}); at least {MINIMUM_HISTORY_DAYS} are needed"
        )

    existing_pairs = {(sale_date, product_id) for sale_date, product_id, _ in sales}
    for product_id in sorted(products):
        for day in all_days:
            if (day, product_id) not in existing_pairs:
                errors.append(
                    f"historical_sales: missing record for {product_id} on {day}"
                )
    return errors


# ---------------------------------------------------------------------------
# 2f. Report
# ---------------------------------------------------------------------------


def write_validation_report(path: Path, errors: list[str]) -> None:
    """Write validation_report.txt (always, also when everything is valid)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        if errors:
            word = "problem" if len(errors) == 1 else "problems"
            file.write(f"VALIDATION RESULT: INVALID ({len(errors)} {word})\n")
            file.write("The simulation was NOT run. Fix these problems:\n\n")
            for message in errors:
                file.write(f"- {message}\n")
        else:
            file.write("VALIDATION RESULT: VALID\n")
            file.write("No problems found in the product catalogue or sales history.\n")


# ---------------------------------------------------------------------------
# 2g. The single entry point used by main.py
# ---------------------------------------------------------------------------


def validate_inputs(
    products_path: Path, sales_path: Path, report_path: Path
) -> tuple[dict, list[tuple]]:
    """Validate both CSV files, write the report, and return the clean data.

    Raises ValidationError if any problem was found.
    """
    products, errors = read_products(products_path)
    sales: list[tuple] = []
    if errors:
        # With a broken catalogue, every sale of a rejected product would also
        # look like an "unknown product", which would only add noise.
        errors.append(
            f"{sales_path.name} was not checked because the catalogue is invalid"
        )
    else:
        sales, sale_errors = read_sales(sales_path, products)
        errors += sale_errors
        errors += check_completeness(sales, products)

    write_validation_report(report_path, errors)
    if errors:
        raise ValidationError(
            f"{len(errors)} input problem(s) found, see {report_path}"
        )
    return products, sales
