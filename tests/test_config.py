"""config.py reads the settings from a TOML file and validates them.
It raises ConfigError if the config is invalid.

DIFFERENCE BETWEEN inventory/config.py AND tests/test_config.py
The difference between tests/test_config.py and inventory/config.py is that:
inventory/config.py is the real code. When you run the program, this is what
reads storage.toml and checks every setting. The program can't run without it.
tests/test_config.py is the check on that code.
It never runs when you use the program. It only runs when someone types
python -m pytest. It feeds config.py good and deliberately broken settings, and
makes sure it accepts the good ones and refuses each broken one with the right
message.

HOW DOES IT WORK?
config.py reads the settings file (TOML) and checks every setting. These 18
tests make sure it does that job properly, in two ways:

1. Good settings are accepted: the real config/storage.toml loads without an
   error and gives the right values (60 days, seed 2026, storeroom of 300...).
2. Bad settings are refused: for each kind of mistake (0 days, a missing
   setting, text where a number should be, a negative cost...), config.py
   must stop with a ConfigError, and its message must name the problem.:
        BAD SETTINGS WORK BY:
        1. loads a copy of the real, valid storage settings,
        2. breaks exactly ONE thing in that copy (e.g. sets days to 0),
        3. checks that validate_config refuses it with the right message.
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
    """creates a copy of the storage config so a test can't change the original."""
    return copy.deepcopy(load_config(STORAGE_TOML))


def assert_rejected(raw: dict, expected_words: str) -> None:
    """The changed config must raise ConfigError mentioning `expected_words`."""
    with pytest.raises(ConfigError, match=expected_words):
        validate_config(raw, STORAGE_TOML)


# 1st Part: basically accepts the good settings


def test_storage_config_is_valid():
    """checks that the configuration file is good and the values are as expected"""
    config = load_and_validate(STORAGE_TOML)
    assert config["days"] == 60
    assert config["seed"] == 2026
    assert config["fixed_order_cost"] == 1.0
    assert config["policies"]["order_up_to"] == {"threshold": 20, "target": 60}
    assert config["storage"]["capacity_units"] == 300


def test_paths_are_resolved_against_the_toml_folder():
    """checks that the inventory/config.py resolves the paths in storage.toml correctly,
    relative to the folder where storage.toml is located."""

    config = load_and_validate(STORAGE_TOML)
    products_path = config["paths"]["products"]
    assert products_path.is_absolute()
    assert products_path == (ROOT / "data" / "products.csv").resolve()
    assert products_path.exists()


def test_core_config_needs_no_storage_section():
    """checks that core.toml, which has no storage section, is still accepted
    (no extension selected, storage is None)."""
    config = load_and_validate(ROOT / "config" / "core.toml")
    assert config["extension"] == ""
    assert config["storage"] is None


# 2nd Part: Says: "Hell Nah" to the bad settings


def test_zero_days_is_rejected():
    """with 0 days = no simulation = raise ConfigError"""
    with pytest.raises(ConfigError, match="days"):
        load_and_validate(ROOT / "validation" / "invalid_config.toml")


def test_missing_file_is_rejected():
    """with no TOML file = no configuration in config = raise ConfigError"""
    with pytest.raises(ConfigError, match="not found"):
        load_and_validate(ROOT / "config" / "does_not_exist.toml")


def test_broken_toml_is_rejected(tmp_path):
    """with a TOML file that is not readable = no configuration = raise ConfigError"""
    bad_file = tmp_path / "bad.toml"
    bad_file.write_text("[simulation\ndays = 60", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid TOML"):
        load_and_validate(bad_file)


def test_missing_key_is_rejected():
    """if there is a missing key in the config = raise ConfigError"""
    raw = load_raw_storage_config()
    del raw["costs"]["holding_per_unit_per_day"]
    assert_rejected(raw, "holding_per_unit_per_day")


def test_missing_section_is_rejected():
    raw = load_raw_storage_config()
    del raw["costs"]
    assert_rejected(raw, "costs")


def test_text_instead_of_number_is_rejected():
    """if there is a text where a number is expected = raise ConfigError"""
    raw = load_raw_storage_config()
    raw["simulation"]["days"] = "60"
    assert_rejected(raw, "wrong type")


def test_boolean_instead_of_number_is_rejected():
    """if there is a boolean where a number is expected = raise ConfigError"""
    raw = load_raw_storage_config()
    raw["simulation"]["days"] = True
    assert_rejected(raw, "wrong type")


def test_negative_cost_is_rejected():
    """if there is a negative cost = raise ConfigError"""
    raw = load_raw_storage_config()
    raw["costs"]["fixed_per_product_order"] = -1.0
    assert_rejected(raw, "fixed_per_product_order")


def test_zero_fixed_quantity_is_rejected():
    """if there is a zero fixed quantity = raise ConfigError"""
    raw = load_raw_storage_config()
    raw["policies"]["fixed_quantity"]["quantity"] = 0
    assert_rejected(raw, "quantity")


def test_target_below_threshold_is_rejected():
    """if the target is below the threshold = raise ConfigError"""
    raw = load_raw_storage_config()
    raw["policies"]["order_up_to"]["target"] = 10
    assert_rejected(raw, "target")


def test_target_equal_to_threshold_is_allowed():
    """if the target is equal to the threshold = allowed"""
    raw = load_raw_storage_config()
    raw["policies"]["order_up_to"]["target"] = 20  # same as the threshold
    config = validate_config(raw, STORAGE_TOML)
    assert config["policies"]["order_up_to"]["target"] == 20


def test_unknown_extension_is_rejected():
    """if the extension is unknown = raise ConfigError"""
    raw = load_raw_storage_config()
    raw["extension"]["selected"] = "promotion"
    assert_rejected(raw, "selected")


def test_zero_capacity_is_rejected():
    """if the storage capacity is zero = raise ConfigError"""

    raw = load_raw_storage_config()
    raw["storage"]["capacity_units"] = 0
    assert_rejected(raw, "capacity_units")


def test_unknown_allocation_rule_is_rejected():
    """if there is an unknown allocation rule = raise ConfigError"""
    raw = load_raw_storage_config()
    raw["storage"]["allocation_rules"] = ["product_id_ascending", "random"]
    assert_rejected(raw, "unknown allocation rule")


def test_only_one_allocation_rule_is_rejected():
    """if there is only one allocation rule = raise ConfigError"""
    raw = load_raw_storage_config()
    raw["storage"]["allocation_rules"] = ["product_id_ascending"]
    assert_rejected(raw, "at least 2")
