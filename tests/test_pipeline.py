"""End-to-end tests:
the test_pipeline.py file checks that the whole test pipeline works together
"""

import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from inventory import pipeline
from inventory.config import load_and_validate
from inventory.validation import validate_inputs

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """creates a temporary project folder with a copy of the data and config files,
    so that tests can run without changing the original files."""
    shutil.copytree(ROOT / "data", tmp_path / "data")
    (tmp_path / "config").mkdir()
    shutil.copy(ROOT / "config" / "storage.toml", tmp_path / "config")
    return tmp_path / "config" / "storage.toml"


def load(config_path: Path) -> tuple[dict, dict, list]:
    """loads and validates the config, products, and sales data
    from the given config path."""
    config = load_and_validate(config_path)
    paths = config["paths"]
    products, sales = validate_inputs(
        paths["products"],
        paths["historical_sales"],
        paths["output_directory"] / "validation_report.txt",
    )
    return config, products, sales


def simulate_once(config_path: Path) -> list[dict]:
    """runs the simulation once and returns the comparisons with
    the daily results."""
    config, products, sales = load(config_path)
    with closing(pipeline.connect(config["paths"]["database"])) as connection:
        pipeline.import_data(connection, products, sales)
        comparisons, _daily = pipeline.run_comparison(connection, config, products)
    return comparisons


def test_euros_to_cents_rounds_exactly() -> None:
    """checks that the euros_to_cents function rounds correctly to the nearest cent."""
    assert pipeline.euros_to_cents(0.02) == 2
    assert pipeline.euros_to_cents(1.0) == 100
    assert pipeline.euros_to_cents(0.005) == 1  # half up
    assert pipeline.euros_to_cents(0) == 0


def test_repeated_import_keeps_720_rows(project: Path) -> None:
    """checks that importing the same products and sales data twice
    does not add any new rows to the database."""
    config, products, sales = load(project)
    with closing(pipeline.connect(config["paths"]["database"])) as connection:
        assert pipeline.import_data(connection, products, sales) == (8, 720)
        assert pipeline.import_data(connection, products, sales) == (0, 0)
        count, total = connection.execute(
            "SELECT COUNT(*), SUM(units_sold) FROM historical_sales"
        ).fetchone()
    assert count == 720
    assert total == 733 + 1383 + 856 + 377 + 113 + 147 + 229 + 53


def test_historical_summary_matches_checks_file(project: Path) -> None:
    """checks that the historical summary by product matches the expected CSV file."""
    config, products, sales = load(project)
    date_range = pipeline.sales_date_range(sales)
    with closing(pipeline.connect(config["paths"]["database"])) as connection:
        pipeline.import_data(connection, products, sales)
        summaries = pipeline.historical_summaries(connection, date_range)
    path = pipeline.write_summaries(
        config["paths"]["output_directory"], summaries, date_range
    )
    expected = (
        (ROOT / "checks" / "expected_historical_by_product.csv")
        .read_text(encoding="utf-8")
        .splitlines()[1:]
    )
    written = path.read_text(encoding="utf-8")
    for line in expected:
        assert line in written


def test_six_runs_share_one_demand_array(project: Path) -> None:
    """checks that the six runs of the simulation all use the same demand array,
    so that the comparison is fair."""
    comparisons = simulate_once(project)
    assert len(comparisons) == 6  # 2 policies x (unconstrained + 2 rules)
    demands = {item["summary"]["SHOP"]["units_demanded"] for item in comparisons}
    assert len(demands) == 1
    for item in comparisons:
        shop = item["summary"]["SHOP"]
        assert shop["units_sold"] + shop["units_lost"] == shop["units_demanded"]


def test_same_seed_reproduces_results_and_runs_are_appended(project: Path) -> None:
    """checks that the same seed reproduces the same results
    and that runs are appended."""
    first = simulate_once(project)
    second = simulate_once(project)
    assert [c["summary"] for c in first] == [c["summary"] for c in second]
    assert [c["run_id"] for c in second] == [7, 8, 9, 10, 11, 12]
    config = load_and_validate(project)
    with closing(sqlite3.connect(config["paths"]["database"])) as connection:
        runs, rows = connection.execute(
            "SELECT COUNT(DISTINCT r.run_id), COUNT(*) FROM simulation_runs r "
            "JOIN daily_results d ON r.run_id = d.run_id"
        ).fetchone()
        seed, config_json = connection.execute(
            "SELECT seed, config_json FROM simulation_runs WHERE run_id = 1"
        ).fetchone()
    assert runs == 12
    assert rows == 12 * 60 * 8
    assert seed == 2026 and '"seed": 2026' in config_json


def test_storage_capacity_holds_in_saved_runs(project: Path) -> None:
    """checks that the storage capacity is never exceeded in any of the saved runs."""
    simulate_once(project)
    config = load_and_validate(project)
    with closing(sqlite3.connect(config["paths"]["database"])) as connection:
        worst = connection.execute(
            "SELECT MAX(total) FROM (SELECT SUM(closing_stock + ordered) AS total "
            "FROM daily_results d JOIN simulation_runs r ON r.run_id = d.run_id "
            "WHERE r.scenario LIKE 'storage:%' GROUP BY d.run_id, d.day)"
        ).fetchone()[0]
    assert worst <= 300


def test_initial_stock_above_capacity_is_rejected(project: Path) -> None:
    """checks that the initial stock of products does not exceed
    the storage capacity."""
    text = project.read_text(encoding="utf-8")
    project.write_text(
        text.replace("capacity_units = 300", "capacity_units = 10"), encoding="utf-8"
    )
    config, products, _sales = load(project)
    with pytest.raises(ValueError, match="exceeds storage capacity"):
        pipeline.check_capacity(config, products)


# CLI means "command-line interface": you run the program by typing a command
# in the terminal instead of clicking buttons. For example, typing
#   python main.py --config config/storage.toml all
# tells the computer: start our program, use these settings, and do everything.
def run_cli(config_path: Path, command: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(ROOT / "main.py"), "--config", str(config_path), command],
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_all_writes_every_output_file(project: Path) -> None:
    """checks that the CLI command "all" runs the whole pipeline
    and writes all expected output files."""
    result = run_cli(project, "all")
    assert result.returncode == 0, result.stderr
    output = project.parent.parent / "results" / "storage"
    for name in (
        "validation_report.txt",
        "historical_summary.csv",
        "daily_simulation.csv",
        "policy_comparison.csv",
        "report.txt",
        "simulation_runs_summary.csv",
    ):
        assert (output / name).stat().st_size > 0


def test_cli_rejects_invalid_config() -> None:
    """checks that the CLI command rejects an invalid configuration file."""
    result = run_cli(ROOT / "validation" / "invalid_config.toml", "all")
    assert result.returncode == 1
    assert "Configuration error" in result.stderr


def test_cli_invalid_sales_prevents_simulation(project: Path) -> None:
    """checks that the CLI command rejects a sales file with a missing day,
    preventing the simulation from running."""
    shutil.copy(
        ROOT / "validation" / "sales_missing_day.csv",
        project.parent.parent / "data" / "historical_sales.csv",
    )
    result = run_cli(project, "all")
    assert result.returncode == 1
    output = project.parent.parent / "results" / "storage"
    assert not (output / "daily_simulation.csv").exists()
    assert "INVALID" in (output / "validation_report.txt").read_text(encoding="utf-8")


def test_cli_capacity_is_checked_before_import(project: Path) -> None:
    """checks that the CLI command checks the storage capacity before importing data."""
    text = project.read_text(encoding="utf-8")
    project.write_text(
        text.replace("capacity_units = 300", "capacity_units = 10"), encoding="utf-8"
    )
    result = run_cli(project, "all")
    assert result.returncode == 1
    assert "exceeds storage capacity" in result.stderr
    # Nothing was imported, so fixing the config later cannot cause a conflict.
    assert not (project.parent.parent / "working" / "inventory.sqlite").exists()


def test_cli_best_sellers_date_range_and_runs_summary(project: Path) -> None:
    """checks that the CLI command can generate a best sellers report for a date range
    and that the simulation runs summary CSV is created with the expected
    number of lines."""
    result = run_cli(project, "all")
    assert result.returncode == 0, result.stderr
    assert "from 2026-01-01 to 2026-03-31" in result.stdout
    runs_csv = project.parent.parent / "results" / "storage"
    lines = (runs_csv / "simulation_runs_summary.csv").read_text().splitlines()
    assert lines[0].startswith("run_id,created_at,policy,scenario,seed")
    assert len(lines) == 1 + 6
    bad = subprocess.run(
        [
            sys.executable,
            str(ROOT / "main.py"),
            "--config",
            str(project),
            "summary",
            "--start",
            "2026-03-01",
            "--end",
            "2026-02-01",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad.returncode == 1 and "after end date" in bad.stderr
