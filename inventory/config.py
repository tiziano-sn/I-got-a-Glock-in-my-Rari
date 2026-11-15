"""Read and validate the TOML configuration file.        OWNER: Person A

Spec: section 2 "configuration" + "Simulation conventions".
Starting point: copy load_config() and the path-resolving lines from load.py.

TODO
[ ] load_config(path) -> dict
      open the file in "rb" mode, tomllib.load it
[ ] validate_config(config, config_path) -> dict
      check every required key exists and has the right type, e.g.
        simulation.days            int  > 0      (validation/invalid_config.toml has 0)
        simulation.seed            int
        costs.holding_per_unit_per_day   number >= 0
        costs.fixed_per_product_order    number >= 0
        policies.fixed_quantity.threshold >= 0, quantity > 0
        policies.order_up_to.threshold >= 0, target >= threshold
        extension.selected == "storage"
        storage.capacity_units      int > 0
        storage.allocation_rules    list with >= 2 known rule names
      turn every path in [files] into an absolute Path, resolved against
      the folder that contains the TOML file (NOT the current folder)
      return a cleaned "effective config" dictionary
[ ] raise ConfigError (defined here) with a clear message when anything is wrong

Tests: tests/test_config.py
"""
