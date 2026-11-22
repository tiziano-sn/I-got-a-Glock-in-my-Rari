"""Tests for inventory/policies.py.              OWNER: Person C"""

import numpy as np
import pytest

from inventory.policies import FixedQuantityPolicy, OrderUpToPolicy, build_policies


def test_no_order_at_threshold_trigger_is_strictly_below():
    assert FixedQuantityPolicy(threshold=10, quantity=5).order_quantity(10) == 0
    assert OrderUpToPolicy(threshold=10, target=30).order_quantity(10) == 0


def test_fixed_quantity_orders_exact_quantity():
    policy = FixedQuantityPolicy(threshold=10, quantity=25)
    assert policy.order_quantity(np.array([0, 9, 10, 50])).tolist() == [25, 25, 0, 0]


def test_order_up_to_orders_target_minus_stock():
    policy = OrderUpToPolicy(threshold=10, target=30)
    assert policy.order_quantity(np.array([0, 9, 10, 50])).tolist() == [30, 21, 0, 0]


def test_order_up_to_with_target_equal_to_threshold():
    assert OrderUpToPolicy(threshold=10, target=10).order_quantity(4) == 6


@pytest.mark.parametrize(
    "make",
    [
        lambda: FixedQuantityPolicy(threshold=-1, quantity=5),
        lambda: FixedQuantityPolicy(threshold=10, quantity=0),
        lambda: FixedQuantityPolicy(threshold=10, quantity=2.5),  # type: ignore[arg-type]
        lambda: OrderUpToPolicy(threshold=10, target=9),
    ],
)
def test_invalid_parameters_raise(make):
    with pytest.raises(ValueError):
        make()


def test_build_policies_from_config_section():
    policies = build_policies(
        {
            "fixed_quantity": {"threshold": 20, "quantity": 40},
            "order_up_to": {"threshold": 20, "target": 60},
        }
    )
    assert set(policies) == {"fixed_quantity", "order_up_to"}
    order_up_to = policies["order_up_to"]
    assert isinstance(order_up_to, OrderUpToPolicy)
    assert order_up_to.target == 60
