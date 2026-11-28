"""So basically config.py is the module that reads and validates the TOML
configuration file and makes sure everything makes sense.

Public interface:
    load_config(path)
        Reads the TOML file and turns it into a dictionary.
    validate_config(raw, config_path)
        Goes through the dictionary to check that everything checks out
        (is it the right type of value, or is it missing?).
    load_and_validate(path)
        Both steps in one call.
    ConfigError
        Raised when the TOML file is trippin' LOL"""

import tomllib
from pathlib import Path

from inventory.storage import ALLOCATION_RULES

# The extensions this application supports.
ALLOWED_EXTENSIONS = {"", "storage"}
# These are the allocation rules implemented in storage.py.
ALLOWED_ALLOCATION_RULES = set(ALLOCATION_RULES)
# The keys that must be present in the [files] section.
FILE_KEYS = ("products", "historical_sales", "database", "output_directory")


class ConfigError(Exception):
    """This class raises an error when the TOML configuration
    is TRIPPIN': meaning its missing, malformed or invalid."""


def load_config(path: Path) -> dict:
    """This reads the TOML file and returns it as a dictionary,
    raising ConfigError if impossible."""
    try:
        # tomllib needs the file opened in binary mode ("rb").
        # So we use path.open("rb") to open the file in binary mode.
        with path.open("rb") as file:
            return tomllib.load(file)
    except FileNotFoundError:
        raise ConfigError(f"Configuration file not found: {path}") from None
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"{path.name} is not valid TOML: {error}") from error


# each function below is a helper function that checks if the config file is valid
# and returns the value of the key if it is valid.
# If not, it raises a ConfigError.


def _get_section(config: dict, name: str) -> dict:
    """This function returns one section of the TOML file (e.g. [costs])
    as a dictionary. If the section is missing it raises a ConfigError."""
    section = config.get(name)
    if not isinstance(section, dict):
        raise ConfigError(f"Missing section [{name}]")
    return section


def _get(section: dict, key: str, expected_type, section_name: str):
    """From every section in the dictionary it returns a key and checks if the key
    is the right type
    if there is no key or its the wrong type it raises a ConfigError."""
    if key not in section:
        raise ConfigError(f"Missing key '{key}' in [{section_name}]")
    value = section[key]
    # In Python True/False count as integers, so booleans are rejected on purpose.
    if isinstance(value, bool) or not isinstance(value, expected_type):
        raise ConfigError(f"[{section_name}] {key} has the wrong type: got {value!r}")
    # if the key has the right type it returns the value of the key.
    return value


def _get_int(section: dict, key: str, section_name: str, minimum: int) -> int:
    """For keys that require it, it returns a whole number (integer)
    checking it with the minimum value."""
    value = _get(section, key, int, section_name)
    if value < minimum:
        raise ConfigError(f"[{section_name}] {key} must be >= {minimum}, got {value}")
    return value


def _get_non_negative_number(section: dict, key: str, section_name: str) -> float:
    """it returns a number (float) checking it with the minimum value of 0."""
    value = _get(section, key, (int, float), section_name)
    if value < 0:
        raise ConfigError(f"[{section_name}] {key} must be >= 0, got {value}")
    return float(value)


# The main function that goes through the settings file section by section.


def validate_config(config: dict, config_path: Path) -> dict:
    """This function checks every section of the TOML file and returns
    a clean dictionary with the validated configuration.
    if something is wrong it raises a ConfigError"""
    # the four files paths are turned into a dictionary of Path objects,
    # resolved against the folder that contains the TOML file.
    files = _get_section(config, "files")
    base_folder = config_path.resolve().parent
    paths = {}
    for key in FILE_KEYS:
        relative_path = _get(files, key, str, "files")
        paths[key] = (base_folder / relative_path).resolve()

    # [simulation] ==> this section gives us the number of days we
    #  need to simulate and the seed for the random number generator.
    # [days]==> gives us how many days we need to simulate (minimum=1)
    # [seed]==> gives us the seed for the random number generator (minimum=0)
    simulation = _get_section(config, "simulation")
    days = _get_int(simulation, "days", "simulation", minimum=1)
    seed = _get_int(simulation, "seed", "simulation", minimum=0)

    # [demand]==> gives us the demand model using only the Poisson model

    demand = _get_section(config, "demand")
    model = _get(demand, "model", str, "demand")
    if model != "poisson":
        raise ConfigError(f"[demand] model must be 'poisson', got {model!r}")

    # [costs] ==> shows the costs of holding and ordering products,
    #  both must be non-negative numbers.
    costs = _get_section(config, "costs")
    holding_cost = _get_non_negative_number(costs, "holding_per_unit_per_day", "costs")
    order_cost = _get_non_negative_number(costs, "fixed_per_product_order", "costs")

    # Now we look at the rules which our items will follow:
    # RULE 1: fixed quantity policy
    # [policies]: the numbers for the two ordering rules.
    policies = _get_section(config, "policies")
    # [fixed_quantity] ==> gives us the threshold and quantity
    # for the fixed quantity policy.
    # When end-of-day stock falls below `threshold`, we order `quantity` units.
    fixed = _get_section(policies, "fixed_quantity")
    fixed_threshold = _get_int(fixed, "threshold", "policies.fixed_quantity", minimum=0)
    fixed_quantity = _get_int(fixed, "quantity", "policies.fixed_quantity", minimum=1)

    # Rule 2, order up to: when stock falls below `threshold`,
    #  order enough to get back up to `target`. Both must be non-negative integers,
    #  and target >= threshold.
    up_to = _get_section(policies, "order_up_to")
    up_to_threshold = _get_int(up_to, "threshold", "policies.order_up_to", minimum=0)
    up_to_target = _get_int(up_to, "target", "policies.order_up_to", minimum=0)
    if up_to_target < up_to_threshold:
        raise ConfigError(
            f"[policies.order_up_to] target ({up_to_target}) must be >= "
            f"threshold ({up_to_threshold})"
        )

    # [extension] ==> this section tells us which extension we are using, if any.
    extension = _get_section(config, "extension")
    selected = _get(extension, "selected", str, "extension")
    if selected not in ALLOWED_EXTENSIONS:
        raise ConfigError(
            f"[extension] selected must be one of {sorted(ALLOWED_EXTENSIONS)}, "
            f"got {selected!r}"
        )

    # [storage]:only needed if the extension is "storage".
    # It gives us the storage capacity and the allocation rules to use.
    storage = None
    if selected == "storage":
        storage_section = _get_section(config, "storage")
        # capacity is the maximum number of items that can be stored in the warehouse,
        # must be at least 1 (ours is 300)
        capacity = _get_int(storage_section, "capacity_units", "storage", minimum=1)
        rules = _get(storage_section, "allocation_rules", list, "storage")
        # The project asks us to compare at least two sharing rules.
        # needs to check if the rules are valid ==> at least 2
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

    # If everything passed the validation,
    # we return a clean dictionary with the validated configuration.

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


# returns the validated configuration dictionary
#  after loading and validating the TOML file.
def load_and_validate(path: Path) -> dict:
    """Load the TOML file at `path` and return its validated configuration."""
    return validate_config(load_config(path), path)
