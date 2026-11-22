"""Tests for inventory/validation.py.            OWNER: Person A

Run with:  python -m pytest tests/test_validation.py -v
Every file in validation/ must be rejected with a useful message.
"""

from datetime import date
from pathlib import Path

import pytest

from inventory.validation import (
    ValidationError,
    check_completeness,
    parse_cents,
    parse_non_negative_int,
    read_products,
    validate_inputs,
)

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS = ROOT / "data" / "products.csv"
SALES = ROOT / "data" / "historical_sales.csv"
BAD = ROOT / "validation"


def report_after_failure(products_path: Path, sales_path: Path, tmp_path: Path) -> str:
    """Run validation, check that it fails, and return the report text."""
    report = tmp_path / "validation_report.txt"
    with pytest.raises(ValidationError):
        validate_inputs(products_path, sales_path, report)
    return report.read_text(encoding="utf-8")


# --- converters --------------------------------------------------------------


@pytest.mark.parametrize(
    "text, cents", [("1.20", 120), ("2.5", 250), ("3", 300), ("0.01", 1)]
)
def test_parse_cents_valid(text, cents):
    assert parse_cents(text) == cents


@pytest.mark.parametrize("text", ["0.00", "-1.20", "1.234", "abc", "", "NaN"])
def test_parse_cents_invalid(text):
    with pytest.raises(ValueError):
        parse_cents(text)


def test_parse_non_negative_int():
    assert parse_non_negative_int("8") == 8
    assert parse_non_negative_int("0") == 0  # zero sales is allowed
    for bad in ["-1", "1.5", "abc", ""]:
        with pytest.raises(ValueError):
            parse_non_negative_int(bad)


# --- the valid sample data ---------------------------------------------------


def test_real_data_is_valid(tmp_path):
    report = tmp_path / "validation_report.txt"
    products, sales = validate_inputs(PRODUCTS, SALES, report)
    assert len(products) == 8
    assert len(sales) == 720
    assert products["P001"] == {
        "name": "Notebook",
        "category": "Stationery",
        "purchase_cost": 120,
        "selling_price": 250,
        "initial_stock": 40,
    }
    assert sales[0] == (date(2026, 1, 1), "P001", 9)
    assert report.read_text(encoding="utf-8").startswith("VALIDATION RESULT: VALID")


# --- the professor's invalid files (validation/README.txt) -------------------


def test_negative_quantity_is_reported(tmp_path):
    text = report_after_failure(PRODUCTS, BAD / "sales_negative_quantity.csv", tmp_path)
    assert text.startswith("VALIDATION RESULT: INVALID")
    assert "row 2: units_sold '-1' is negative" in text


def test_missing_day_is_reported(tmp_path):
    text = report_after_failure(PRODUCTS, BAD / "sales_missing_day.csv", tmp_path)
    assert "missing record for P001 on 2026-01-01" in text


def test_duplicate_pair_is_reported(tmp_path):
    text = report_after_failure(PRODUCTS, BAD / "sales_duplicate_pair.csv", tmp_path)
    assert "duplicate record for P001 on 2026-01-01" in text


def test_unknown_product_is_reported(tmp_path):
    text = report_after_failure(PRODUCTS, BAD / "sales_unknown_product.csv", tmp_path)
    assert "unknown product 'P999'" in text
    assert "missing record for P001 on 2026-01-01" in text


def test_zero_cost_product_is_reported(tmp_path):
    text = report_after_failure(BAD / "products_zero_cost.csv", SALES, tmp_path)
    assert "row 2: purchase_cost '0.00' must be positive" in text


# --- other malformed input ---------------------------------------------------


def test_missing_file_is_reported(tmp_path):
    text = report_after_failure(PRODUCTS, tmp_path / "nope.csv", tmp_path)
    assert "File not found" in text


def test_wrong_header_is_reported(tmp_path):
    bad = tmp_path / "products.csv"
    bad.write_text("id,name\nP001,Notebook\n", encoding="utf-8")
    products, errors = read_products(bad)
    assert products == {}
    assert "header must be" in errors[0]


def test_duplicate_product_id_and_several_errors_on_one_row(tmp_path):
    bad = tmp_path / "products.csv"
    bad.write_text(
        "product_id,name,category,purchase_cost,selling_price,initial_stock\n"
        "P001,Notebook,Stationery,1.20,2.50,40\n"
        "P001,Copy,Stationery,abc,2.50,-3\n",
        encoding="utf-8",
    )
    products, errors = read_products(bad)
    assert list(products) == ["P001"]  # only the valid first row is kept
    assert any("duplicate product_id 'P001'" in e for e in errors)
    assert any("row 3: purchase_cost" in e for e in errors)
    assert any(
        "row 3: initial_stock" in e for e in errors
    )  # not hidden by the first error


def test_history_shorter_than_30_days_is_reported():
    products: dict[str, dict] = {"P001": {}}
    sales = [(date(2026, 1, day), "P001", 0) for day in range(1, 11)]  # 10 days
    errors = check_completeness(sales, products)
    assert any("only 10 days" in e for e in errors)


def test_zero_sales_history_is_valid():
    """Zero-activity case: 30 days of explicit zero sales is complete and valid."""
    products: dict[str, dict] = {"P001": {}}
    sales = [(date(2026, 1, day), "P001", 0) for day in range(1, 31)]
    assert check_completeness(sales, products) == []


def test_extra_field_in_row_is_reported(tmp_path):
    """A row with more fields than the header must not pass silently."""
    from inventory.validation import read_products

    path = tmp_path / "products.csv"
    path.write_text(
        "product_id,name,category,purchase_cost,selling_price,initial_stock\n"
        "P001,Notebook,Stationery,1.20,2.50,40,oops\n",
        encoding="utf-8",
    )
    products, errors = read_products(path)
    assert products == {}
    assert errors == ["products.csv row 2: more fields than the header has columns"]
