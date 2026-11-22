"""Read and validate the TOML configuration file.        OWNER: Matthew

Spec: section 2 "configuration" + "Simulation conventions".

Public interface:
    load_config(path)                  -> raw dictionary from the TOML file
    validate_config(raw, config_path)  -> clean "effective config" dictionary
    load_and_validate(path)            -> both steps in one call
    ConfigError                        -> raised for every configuration problem

Relative paths in [files] are resolved against the folder that contains the
TOML file, not the folder you run the program from.
"""

import tomllib
from pathlib import Path

from inventory.storage import ALLOCATION_RULES

# The extensions this application supports. "" = core only (for development).
ALLOWED_EXTENSIONS = {"", "storage"}
# The allocation rules implemented in storage.py.
ALLOWED_ALLOCATION_RULES = set(ALLOCATION_RULES)
# The keys that must be present in the [files] section.
FILE_KEYS = ("products", "historical_sales", "database", "output_directory")


class ConfigError(Exception):
    """Raised when the TOML configuration is missing, malformed or invalid."""


def load_config(path: Path) -> dict:
    """Read a TOML file into a dictionary, raising ConfigError if impossible."""
    try:
        # tomllib needs the file opened in binary mode ("rb").
        with path.open("rb") as file:
            return tomllib.load(file)
    except FileNotFoundError:
        raise ConfigError(f"Configuration file not found: {path}") from None
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"{path.name} is not valid TOML: {error}") from error


# ---------------------------------------------------------------------------
# Small helpers: each one checks a single thing and gives a clear message.
# ---------------------------------------------------------------------------


def _get_section(config: dict, name: str) -> dict:
    """Return the section [name] (e.g. "costs"), or raise if it is missing."""
    section = config.get(name)
    if not isinstance(section, dict):
        raise ConfigError(f"Missing section [{name}]")
    return section


def _get(section: dict, key: str, expected_type, section_name: str):
    """Return section[key] after checking that it exists and has the right type."""
    if key not in section:
        raise ConfigError(f"Missing key '{key}' in [{section_name}]")
    value = section[key]
    # In Python, True and False count as ints, so reject booleans explicitly.
    if isinstance(value, bool) or not isinstance(value, expected_type):
        raise ConfigError(f"[{section_name}] {key} has the wrong type: got {value!r}")
    return value


def _get_int(section: dict, key: str, section_name: str, minimum: int) -> int:
    """Return an integer that is at least `minimum`."""
    value = _get(section, key, int, section_name)
    if value < minimum:
        raise ConfigError(f"[{section_name}] {key} must be >= {minimum}, got {value}")
    return value


def _get_non_negative_number(section: dict, key: str, section_name: str) -> float:
    """Return a number (int or float) that is >= 0, as a float."""
    value = _get(section, key, (int, float), section_name)
    if value < 0:
        raise ConfigError(f"[{section_name}] {key} must be >= 0, got {value}")
    return float(value)


# ---------------------------------------------------------------------------
# The main validation function.
# ---------------------------------------------------------------------------


def validate_config(config: dict, config_path: Path) -> dict:
    """Check every setting and return a clean, effective configuration.

    Raises ConfigError with a clear message at the first problem found.
    """
    # [files]: every path is resolved relative to the TOML file's folder.
    files = _get_section(config, "files")
    base_folder = config_path.resolve().parent
    paths = {}
    for key in FILE_KEYS:
        relative_path = _get(files, key, str, "files")
        paths[key] = (base_folder / relative_path).resolve()

    # [simulation]
    simulation = _get_section(config, "simulation")
    days = _get_int(simulation, "days", "simulation", minimum=1)
    seed = _get_int(simulation, "seed", "simulation", minimum=0)

    # [demand]: only the Poisson model is implemented.
    demand = _get_section(config, "demand")
    model = _get(demand, "model", str, "demand")
    if model != "poisson":
        raise ConfigError(f"[demand] model must be 'poisson', got {model!r}")

    # [costs]
    costs = _get_section(config, "costs")
    holding_cost = _get_non_negative_number(costs, "holding_per_unit_per_day", "costs")
    order_cost = _get_non_negative_number(costs, "fixed_per_product_order", "costs")

    # [policies.fixed_quantity] and [policies.order_up_to]
    policies = _get_section(config, "policies")
    fixed = _get_section(policies, "fixed_quantity")
    fixed_threshold = _get_int(fixed, "threshold", "policies.fixed_quantity", minimum=0)
    fixed_quantity = _get_int(fixed, "quantity", "policies.fixed_quantity", minimum=1)

    up_to = _get_section(policies, "order_up_to")
    up_to_threshold = _get_int(up_to, "threshold", "policies.order_up_to", minimum=0)
    up_to_target = _get_int(up_to, "target", "policies.order_up_to", minimum=0)
    if up_to_target < up_to_threshold:
        raise ConfigError(
            f"[policies.order_up_to] target ({up_to_target}) must be >= "
            f"threshold ({up_to_threshold})"
        )

    # [extension]
    extension = _get_section(config, "extension")
    selected = _get(extension, "selected", str, "extension")
    if selected not in ALLOWED_EXTENSIONS:
        raise ConfigError(
            f"[extension] selected must be one of {sorted(ALLOWED_EXTENSIONS)}, "
            f"got {selected!r}"
        )

    # [storage]: only required when the storage extension is selected.
    storage = None
    if selected == "storage":
        storage_section = _get_section(config, "storage")
        capacity = _get_int(storage_section, "capacity_units", "storage", minimum=1)
        rules = _get(storage_section, "allocation_rules", list, "storage")
        if len(rules) < 2:
            raise ConfigError(
                "[storage] allocation_rules needs at least 2 rules to compare"
            )
        if len(set(rules)) != len(rules):
            raise ConfigError("[storage] allocation_rules contains a rule twice")
        for rule in rules:
            if rule not in ALLOWED_ALLOCATION_RULES:
                raise ConfigError(
                    f"[storage] unknown allocation rule {rule!r}; allowed: "
                    f"{sorted(ALLOWED_ALLOCATION_RULES)}"
                )
        storage = {"capacity_units": capacity, "allocation_rules": list(rules)}

    # The clean dictionary the rest of the program uses.
    return {
        "config_path": config_path.resolve(),
        "paths": paths,
        "days": days,
        "seed": seed,
        "currency": simulation.get("currency", "EUR"),
        "demand_model": model,
        "holding_cost_per_unit_per_day": holding_cost,
        "fixed_order_cost": order_cost,
        "policies": {
            "fixed_quantity": {
                "threshold": fixed_threshold,
                "quantity": fixed_quantity,
            },
            "order_up_to": {"threshold": up_to_threshold, "target": up_to_target},
        },
        "extension": selected,
        "storage": storage,
    }


def load_and_validate(path: Path) -> dict:
    """Load the TOML file at `path` and return its validated configuration."""
    return validate_config(load_config(path), path)
