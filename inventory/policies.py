"""The ordering rules (policies) that decide when and how much stock to reorder.

All policies share one rule: we only order when stock drops below the
threshold (being exactly at the threshold is not enough). Each policy then
decides how much to order. The simulation just calls
policy.order_quantity(stock), so it works the same with any policy.

order_quantity accepts a single number or a NumPy array with one value per
product, so all products can be handled in one go.
"""

import numpy as np


def _check_int(value: object, name: str, minimum: int) -> None:
    """Raise ValueError unless value is an int >= minimum."""
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}, got {value!r}")


class ReplenishmentPolicy:
    """Base class: decides when to order; subclasses decide how much."""

    name = "base"

    def __init__(self, threshold: int) -> None:
        _check_int(threshold, "threshold", minimum=0)
        self.threshold = threshold

    def order_quantity(self, stock: np.ndarray | int) -> np.ndarray:
        """Units to order for end-of-day stock.

        Order nothin (0) where stock >= threshold.
        """
        return np.where(stock < self.threshold, self._quantity_when_below(stock), 0)

    def _quantity_when_below(self, stock: np.ndarray | int) -> np.ndarray | int:
        raise NotImplementedError


class FixedQuantityPolicy(ReplenishmentPolicy):
    """When stock is below the threshold, always order the same amount.."""

    name = "fixed_quantity"

    def __init__(self, threshold: int, quantity: int) -> None:
        super().__init__(threshold)
        _check_int(quantity, "quantity", minimum=1)
        self.quantity = quantity

    def _quantity_when_below(self, stock: np.ndarray | int) -> int:
        return self.quantity


class OrderUpToPolicy(ReplenishmentPolicy):
    """When stock is below the threshold, order just enough to get back up to the
    target."""

    name = "order_up_to"

    def __init__(self, threshold: int, target: int) -> None:
        super().__init__(threshold)
        _check_int(target, "target", minimum=threshold)
        self.target = target

    def _quantity_when_below(self, stock: np.ndarray | int) -> np.ndarray | int:
        return self.target - stock


def build_policies(policy_config: dict) -> dict[str, ReplenishmentPolicy]:
    """Set up both policies using the [policies] part of the config file."""
    fixed = policy_config["fixed_quantity"]
    up_to = policy_config["order_up_to"]
    policies = [
        FixedQuantityPolicy(fixed["threshold"], fixed["quantity"]),
        OrderUpToPolicy(up_to["threshold"], up_to["target"]),
    ]
    return {policy.name: policy for policy in policies}
