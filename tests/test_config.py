"""Tests for inventory/config.py.                OWNER: Person A

Run with:  python -m pytest tests/test_config.py -v
"""

import copy
from pathlib import Path

import pytest

from inventory.config import (
    ConfigError,
    load_and_validate,
    load_config,
    validate_config,
)

ROOT = Path(__file__).resolve().parent.parent
STORAGE_TOML = ROOT / "config" / "storage.toml"


def load_raw_storage_config() -> dict:
    """A fresh copy of the valid storage config that a test may change."""
    return copy.deepcopy(load_config(STORAGE_TOML))


def assert_rejected(raw: dict, expected_words: str) -> None:
    """The changed config must raise ConfigError mentioning `expected_words`."""
    with pytest.raises(ConfigError, match=expected_words):
        validate_config(raw, STORAGE_TOML)


# --- valid configuration ---------------------------------------------------


def test_storage_config_is_valid():
    config = load_and_validate(STORAGE_TOML)
    assert config["days"] == 60
    assert config["seed"] == 2026
    assert config["fixed_order_cost"] == 1.0
    assert config["policies"]["order_up_to"] == {"threshold": 20, "target": 60}
    assert config["storage"]["capacity_units"] == 300


def test_paths_are_resolved_against_the_toml_folder():
    config = load_and_validate(STORAGE_TOML)
    products_path = config["paths"]["products"]
    assert products_path.is_absolute()
    assert products_path == (ROOT / "data" / "products.csv").resolve()
    assert products_path.exists()


def test_core_config_needs_no_storage_section():
    config = load_and_validate(ROOT / "config" / "core.toml")
    assert config["extension"] == ""
    assert config["storage"] is None


# --- invalid configuration -------------------------------------------------


def test_zero_days_is_rejected():
    with pytest.raises(ConfigError, match="days"):
        load_and_validate(ROOT / "validation" / "invalid_config.toml")


def test_missing_file_is_rejected():
    with pytest.raises(ConfigError, match="not found"):
        load_and_validate(ROOT / "config" / "does_not_exist.toml")


def test_broken_toml_is_rejected(tmp_path):
    bad_file = tmp_path / "bad.toml"
    bad_file.write_text("[simulation\ndays = 60", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid TOML"):
        load_and_validate(bad_file)


def test_missing_key_is_rejected():
    raw = load_raw_storage_config()
    del raw["costs"]["holding_per_unit_per_day"]
    assert_rejected(raw, "holding_per_unit_per_day")


def test_missing_section_is_rejected():
    raw = load_raw_storage_config()
    del raw["costs"]
    assert_rejected(raw, "costs")


def test_text_instead_of_number_is_rejected():
    raw = load_raw_storage_config()
    raw["simulation"]["days"] = "60"
    assert_rejected(raw, "wrong type")


def test_boolean_instead_of_number_is_rejected():
    raw = load_raw_storage_config()
    raw["simulation"]["days"] = True
    assert_rejected(raw, "wrong type")


def test_negative_cost_is_rejected():
    raw = load_raw_storage_config()
    raw["costs"]["fixed_per_product_order"] = -1.0
    assert_rejected(raw, "fixed_per_product_order")


def test_zero_fixed_quantity_is_rejected():
    raw = load_raw_storage_config()
    raw["policies"]["fixed_quantity"]["quantity"] = 0
    assert_rejected(raw, "quantity")


def test_target_below_threshold_is_rejected():
    raw = load_raw_storage_config()
    raw["policies"]["order_up_to"]["target"] = 10
    assert_rejected(raw, "target")


def test_target_equal_to_threshold_is_allowed():
    raw = load_raw_storage_config()
    raw["policies"]["order_up_to"]["target"] = 20  # same as the threshold
    config = validate_config(raw, STORAGE_TOML)
    assert config["policies"]["order_up_to"]["target"] == 20


def test_unknown_extension_is_rejected():
    raw = load_raw_storage_config()
    raw["extension"]["selected"] = "promotion"
    assert_rejected(raw, "selected")


def test_zero_capacity_is_rejected():
    raw = load_raw_storage_config()
    raw["storage"]["capacity_units"] = 0
    assert_rejected(raw, "capacity_units")


def test_unknown_allocation_rule_is_rejected():
    raw = load_raw_storage_config()
    raw["storage"]["allocation_rules"] = ["product_id_ascending", "random"]
    assert_rejected(raw, "unknown allocation rule")


def test_only_one_allocation_rule_is_rejected():
    raw = load_raw_storage_config()
    raw["storage"]["allocation_rules"] = ["product_id_ascending"]
    assert_rejected(raw, "at least 2")
