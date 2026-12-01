"""Check reporting output files, number formatting, and recommendations."""

import csv
from pathlib import Path

import pytest

from inventory.reporting import (
    cents_to_text,
    write_daily_simulation,
    write_historical_summary,
    write_policy_comparison,
    write_report,
)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


@pytest.mark.parametrize(
    ("cents", "text"),
    [
        (12345, "123.45"),
        (0, "0.00"),
        (5, "0.05"),
        (-5, "-0.05"),
        (-100, "-1.00"),
        (-12345, "-123.45"),
        (100, "1.00"),
        (123456789012345, "1234567890123.45"),
    ],
)
def test_cents_to_text(cents: int, text: str) -> None:
    assert cents_to_text(cents) == text


def test_historical_summary_layout_and_numbers(tmp_path: Path) -> None:
  # Expected totals for 733 units over 90 days, priced at 2.50 with a unit cost of 1.20.
    by_product = [("P001", 90, 733, 733 / 90, 183250, 87960, 95290)]
    by_category = [("Snacks", 183250)]
    best = [("P001", "Crisps", 733, 183250), ("P002", "Cola", 10, 1500)]
    path = tmp_path / "out" / "historical_summary.csv"

    write_historical_summary(
        path, by_product, by_category, best, ("2024-01-01", "2024-03-30")
    )

    expected_header = [
        "product_id",
        "days",
        "units_sold",
        "mean_daily_units",
        "revenue",
        "cost_of_goods_sold",
        "gross_profit",
    ]
    with path.open(encoding="utf-8", newline="") as file:
        header = next(csv.reader(file))
    assert header[:7] == expected_header
    assert "section" in header

    #     # Check the CSV column order and the decimal formatting of the exported values.
    assert "P001,90,733,8.14444444,1832.50,879.60,952.90,by_product" in (
        path.read_text(encoding="utf-8")
    )
    rows = _read_csv(path)
    product = [r for r in rows if r["section"] == "by_product"][0]
    assert product["product_id"] == "P001"
    assert product["days"] == "90"
    assert product["units_sold"] == "733"
    assert product["mean_daily_units"] == "8.14444444"
    assert product["revenue"] == "1832.50"
    assert product["cost_of_goods_sold"] == "879.60"
    assert product["gross_profit"] == "952.90"

    category = [r for r in rows if r["section"] == "by_category"][0]
    assert (category["category"], category["revenue"]) == ("Snacks", "1832.50")

    sellers = [r for r in rows if r["section"] == "best_sellers"]
    assert [(r["rank"], r["product_id"]) for r in sellers] == [
        ("1", "P001"),
        ("2", "P002"),
    ]
    assert sellers[1]["revenue"] == "15.00"
    assert all(r["start_date"] == "2024-01-01" for r in rows)


def test_historical_summary_replaces_file(tmp_path: Path) -> None:
    path = tmp_path / "historical_summary.csv"
    row = [("P001", 1, 2, 2.0, 100, 50, 50)]
    write_historical_summary(path, row, [], [], ("a", "b"))
    write_historical_summary(path, row, [], [], ("a", "b"))
    assert len(_read_csv(path)) == 1


def _daily_row(**overrides: object) -> dict:
    row = {
        "run_id": 3,
        "scenario": "unconstrained",
        "policy": "fixed_quantity",
        "day": 1,
        "product_id": "P001",
        "opening_stock": 10,
        "received": 0,
        "demand": 4,
        "sold": 4,
        "lost": 0,
        "closing_stock": 6,
        "ordered": 20,
        "revenue_cents": 1000,
        "cogs_cents": 480,
        "holding_cost_cents": 6,
        "order_cost_cents": 1500,
    }
    row.update(overrides)
    return row


def test_daily_simulation_columns_and_euros(tmp_path: Path) -> None:
    path = tmp_path / "daily_simulation.csv"
    write_daily_simulation(path, [_daily_row(), _daily_row(day=2, ordered=0)])

    with path.open(encoding="utf-8", newline="") as file:
        header = next(csv.reader(file))
    assert header[:5] == ["run_id", "scenario", "policy", "day", "product_id"]
    assert header[-5:] == [
        "revenue",
        "cogs",
        "holding_cost",
        "order_cost",
        "operating_result",
    ]
    assert "revenue_cents" not in header

    rows = _read_csv(path)
    assert len(rows) == 2
    first = rows[0]
    assert first["run_id"] == "3"
    assert first["closing_stock"] == "6"
    assert first["revenue"] == "10.00"
    assert first["cogs"] == "4.80"
    assert first["holding_cost"] == "0.06"
    assert first["order_cost"] == "15.00"
 # Revenue minus goods, holding, and order costs: 1000 - 480 - 6 - 1500 = -986 cents.
    assert first["operating_result"] == "-9.86"


def _measures(**overrides: object) -> dict:
    measures: dict[str, object] = {
        "units_demanded": 100,
        "units_sold": 90,
        "units_lost": 10,
        "revenue": 22500,
        "cogs": 10800,
        "gross_profit": 11700,
        "holding_cost": 300,
        "order_cost": 4500,
        "operating_result": 6900,
        "final_stock": 5,
        "final_inventory_value": 600,
        "outstanding_order": 0,
        "fulfilment_rate": 0.9,
    }
    measures.update(overrides)
    return measures


def test_policy_comparison_na_and_shop_last(tmp_path: Path) -> None:
    zero = _measures(units_demanded=0, units_sold=0, units_lost=0, fulfilment_rate=None)
    comparisons = [
        {
            "run_id": 1,
            "scenario": "unconstrained",
            "policy": "order_up_to",
            "summary": {"SHOP": _measures(), "P001": _measures(), "P002": zero},
        }
    ]
    path = tmp_path / "policy_comparison.csv"
    write_policy_comparison(path, comparisons)

    rows = _read_csv(path)
    assert [r["product_id"] for r in rows] == ["P001", "P002", "SHOP"]
    assert rows[1]["fulfilment_rate"] == "n/a"
    assert rows[0]["fulfilment_rate"] == "0.9000"
    assert rows[2]["operating_result"] == "69.00"
    assert rows[2]["final_inventory_value"] == "6.00"
    assert rows[2]["units_lost"] == "10"


def _config() -> dict:
    return {
        "config_path": Path("config/settings.toml"),
        "paths": {
            "products": Path("data/products.csv"),
            "historical_sales": Path("data/sales.csv"),
            "database": Path("working/shop.sqlite"),
            "output_directory": Path("results"),
        },
        "days": 30,
        "seed": 98765,
        "currency": "EUR",
        "demand_model": "poisson",
        "holding_cost_per_unit_per_day": 0.01,
        "fixed_order_cost": 15.0,
        "policies": {
            "fixed_quantity": {"threshold": 10, "quantity": 40},
            "order_up_to": {"threshold": 10, "target": 60},
        },
        "extension": "storage",
        "storage": {
            "capacity_units": 200,
            "allocation_rules": ["product_id_ascending", "unit_margin_descending"],
        },
    }


def test_report_recommends_highest_operating_result(tmp_path: Path) -> None:
    products = {"P001": {"name": "Crisps"}}
    low = _measures(operating_result=5000, units_lost=20)
    high = _measures(operating_result=8000, units_lost=4)
    comparisons = [
        {
            "run_id": 1,
            "scenario": "storage:product_id_ascending",
            "policy": "fixed_quantity",
            "summary": {"P001": low, "SHOP": low},
        },
        {
            "run_id": 2,
            "scenario": "storage:unit_margin_descending",
            "policy": "fixed_quantity",
            "summary": {"P001": high, "SHOP": high},
        },
    ]
    path = tmp_path / "nested" / "report.txt"
    write_report(path, comparisons, _config(), products, ("2024-01-01", "2024-03-30"))

    text = path.read_text(encoding="utf-8")
    assert "Recommended: run 2 (storage:unit_margin_descending, fixed_quantity)" in text
    #Run 2 has an operating result of EUR 80, which is EUR 30 higher than run 1.
    assert "30.00 EUR lower" in text
    assert "beats storage:product_id_ascending by 30.00 EUR" in text
    assert "80.00" in text
    assert "Assumptions" in text
    assert "Limitations" in text
    assert "98765" in text
    assert "2024-01-01 to 2024-03-30" in text
    assert "paths.database = working/shop.sqlite" in text
    assert "Crisps" in text


def test_report_recommendation_follows_data(tmp_path: Path) -> None:
        """Check that the recommendation follows the results of the storage runs."""
    low = _measures(operating_result=5000)
    high = _measures(operating_result=8000)
    comparisons = [
        {
            "run_id": 1,
            "scenario": "storage:product_id_ascending",
            "policy": "order_up_to",
            "summary": {"SHOP": high},
        },
        {
            "run_id": 2,
            "scenario": "storage:unit_margin_descending",
            "policy": "order_up_to",
            "summary": {"SHOP": low},
        },
        {
            "run_id": 3,
            "scenario": "unconstrained",
            "policy": "order_up_to",
            "summary": {"SHOP": _measures(operating_result=9000)},
        },
    ]
    path = tmp_path / "report.txt"
    write_report(path, comparisons, _config(), {}, ("a", "b"))
    text = path.read_text(encoding="utf-8")
    assert "Recommended: run 1 (storage:product_id_ascending, order_up_to)" in text
        # The best run with the storage limit earns EUR 80, compared with EUR 90 without it.
    assert "storage limit costs 10.00 EUR" in text


def test_report_says_improves_when_storage_run_beats_unconstrained(
    tmp_path: Path,
) -> None:
        """Check that the report shows a EUR 10 improvement with the storage limit
    and compares holding costs for both runs.
    """
    comparisons = [
        {
            "run_id": 1,
            "scenario": "storage:product_id_ascending",
            "policy": "order_up_to",
            "summary": {"SHOP": _measures(operating_result=9000, holding_cost=300)},
        },
        {
            "run_id": 2,
            "scenario": "unconstrained",
            "policy": "order_up_to",
            "summary": {"SHOP": _measures(operating_result=8000, holding_cost=700)},
        },
    ]
    path = tmp_path / "report.txt"
    write_report(path, comparisons, _config(), {}, ("a", "b"))
    text = path.read_text(encoding="utf-8")
    assert "storage limit improves the operating result by 10.00 EUR" in text
    assert "(3.00 vs 7.00 EUR)" in text
    assert "costs -" not in text
