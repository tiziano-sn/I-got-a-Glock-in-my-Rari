"""Replenishment policies: one base class + two subclasses.   OWNER: Person C

The base class owns the shared rule (order only when stock is STRICTLY
below the threshold). Each subclass only says HOW MUCH to order. The engine
only ever calls policy.order_quantity(stock), so it never needs to know
which subclass it has.

order_quantity works on a single int or on a NumPy array with one entry
per product (the engine passes the whole array at once).
"""

import numpy as np


def _check_int(value: object, name: str, minimum: int) -> None:
    """Raise ValueError unless value is an int >= minimum (bool is rejected)."""
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}, got {value!r}")


class ReplenishmentPolicy:
    """Base class: decides when to order; subclasses decide how much."""

    name = "base"

    def __init__(self, threshold: int) -> None:
        _check_int(threshold, "threshold", minimum=0)
        self.threshold = threshold

    def order_quantity(self, stock: np.ndarray | int) -> np.ndarray:
        """Units to order for end-of-day stock; 0 where stock >= threshold."""
        return np.where(stock < self.threshold, self._quantity_when_below(stock), 0)

    def _quantity_when_below(self, stock: np.ndarray | int) -> np.ndarray | int:
        raise NotImplementedError


class FixedQuantityPolicy(ReplenishmentPolicy):
    """Below the threshold, always order the same fixed quantity."""

    name = "fixed_quantity"

    def __init__(self, threshold: int, quantity: int) -> None:
        super().__init__(threshold)
        _check_int(quantity, "quantity", minimum=1)
        self.quantity = quantity

    def _quantity_when_below(self, stock: np.ndarray | int) -> int:
        return self.quantity


class OrderUpToPolicy(ReplenishmentPolicy):
    """Below the threshold, order enough to bring stock up to the target."""

    name = "order_up_to"

    def __init__(self, threshold: int, target: int) -> None:
        super().__init__(threshold)
        _check_int(target, "target", minimum=threshold)
        self.target = target

    def _quantity_when_below(self, stock: np.ndarray | int) -> np.ndarray | int:
        return self.target - stock


def build_policies(policy_config: dict) -> dict[str, ReplenishmentPolicy]:
    """Create both policies from the [policies] section of the config."""
    fixed = policy_config["fixed_quantity"]
    up_to = policy_config["order_up_to"]
    policies = [
        FixedQuantityPolicy(fixed["threshold"], fixed["quantity"]),
        OrderUpToPolicy(up_to["threshold"], up_to["target"]),
    ]
    return {policy.name: policy for policy in policies}
