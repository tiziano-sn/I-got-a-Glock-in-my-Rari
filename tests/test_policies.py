"""Tests for inventory/policies.py."""

# Tests for policies.py: the WHEN rule (threshold), the HOW MUCH rule of each subclass,
# setting validation, and build_policies.
import numpy as np
import pytest

from inventory.policies import FixedQuantityPolicy, OrderUpToPolicy, build_policies


def test_no_order_at_threshold_trigger_is_strictly_below():
    # Boundary: stock == threshold -> no order (spec: trigger is strictly below).
    # Uses a single number (scalar), not an array.
    assert FixedQuantityPolicy(threshold=10, quantity=5).order_quantity(10) == 0
    assert OrderUpToPolicy(threshold=10, target=30).order_quantity(10) == 0


def test_fixed_quantity_orders_exact_quantity():
    policy = FixedQuantityPolicy(threshold=10, quantity=25)
    # 0 and 9 are below 10 -> order 25; 10 (boundary) and 50 -> order 0
    assert policy.order_quantity(np.array([0, 9, 10, 50])).tolist() == [25, 25, 0, 0]


def test_order_up_to_orders_target_minus_stock():
    policy = OrderUpToPolicy(threshold=10, target=30)
    # 30 - 0 = 30, 30 - 9 = 21; at or above the threshold -> 0
    assert policy.order_quantity(np.array([0, 9, 10, 50])).tolist() == [30, 21, 0, 0]


def test_order_up_to_with_target_equal_to_threshold():
    # smallest valid taget (target == threshold) is accepted: 10 = 4 = 6
    assert OrderUpToPolicy(threshold=10, target=10).order_quantity(4) == 6


# One bad setting per case.
# The lambdas delay construction, so the error is raised inside pytest.raises.
# Spec rules: threshold >= 0, quantity > 0, target >= threshold; 2.5 checks that
# settings must be integers.
@pytest.mark.parametrize(
    "make",
    [
        lambda: FixedQuantityPolicy(threshold=-1, quantity=5),
        lambda: FixedQuantityPolicy(threshold=10, quantity=0),
        lambda: FixedQuantityPolicy(threshold=10, quantity=2.5),  # type: ignore[arg-type]
        lambda: OrderUpToPolicy(threshold=10, target=9),
    ],
)
# Not covered: negative threshold for OrderUpTo, bools (True), float target, and
# threshold = 0 (valid per spec, should be accepted).
def test_invalid_parameters_raise(make):
    # CHECK: passes only if policies.py raises ValueError (not TypeError) for 2.5
    with pytest.raises(ValueError):
        make()


def test_build_policies_from_config_section():
    # Takes the [policies] section of the TOML (same values as storage.toml), not the
    # whole config
    policies = build_policies(
        {
            "fixed_quantity": {"threshold": 20, "quantity": 40},
            "order_up_to": {"threshold": 20, "target": 60},
        }
    )
    # Only order_up_to is checked in detail; fixed_quantity's class and quantity are
    # not. A missing key (bare KeyError) is not tested either.
    assert set(policies) == {"fixed_quantity", "order_up_to"}
    order_up_to = policies["order_up_to"]
    assert isinstance(order_up_to, OrderUpToPolicy)
    assert order_up_to.target == 60
