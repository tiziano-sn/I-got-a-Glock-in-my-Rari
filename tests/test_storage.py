"""Tests for inventory/storage.py (extension B).

Covered: request exactly equal to free space, free space 0, request above
free space, the two rules prioritising different products, equal-margin
ties, initial stock above capacity, the array adapter for the engine, and
full simulations where total stock never exceeds capacity on any day.
"""

# Tests for storage.py: initial-stock check, allocate(), the array limiter, and full
# simulations. Pure test file: no BUGs found, a few CHECKs
import numpy as np
import pytest

from inventory.policies import FixedQuantityPolicy, OrderUpToPolicy
from inventory.simulation import run_simulation
from inventory.storage import allocate, check_initial_stock, make_order_limiter

# both allocation rules from storage.toml; looped over in the simulation tests
RULES = ("product_id_ascending", "unit_margin_descending")


# check_inital_stock: boundary trio 270 < 300, 300 = 300 (ok), 301 > 300 -> error
def test_initial_stock_below_capacity():
    """Accept initial stock below capacity."""
    products = {
        "P001": {"initial_stock": 180},
        "P002": {"initial_stock": 90},
    }

    check_initial_stock(products, 300)  # must not raise


def test_initial_stock_equal_to_capacity():
    """Accept initial stock exactly equal to capacity."""
    products = {
        "P001": {"initial_stock": 180},
        "P002": {"initial_stock": 120},
    }

    check_initial_stock(products, 300)  # must not raise


def test_initial_stock_above_capacity():
    """Reject initial stock exceeding capacity."""
    products = {
        "P001": {"initial_stock": 180},
        "P002": {"initial_stock": 121},
    }

    with pytest.raises(ValueError, match="exceeds storage capacity"):
        check_initial_stock(products, 300)


def test_allocate_by_product_id():
    """Allocate limited space by ascending product ID."""
    # free = 300 - 270 = 30. Margins: P001 = 100, P002 = 300.
    # requested lists P002 first on purpose: order must come from the rule, not the
    # dict.
    products = {
        "P001": {"purchase_cost": 100, "selling_price": 200},
        "P002": {"purchase_cost": 100, "selling_price": 400},
    }
    stock = {"P001": 140, "P002": 130}
    requested = {"P002": 20, "P001": 20}

    result = allocate(
        requested,
        stock,
        300,
        "product_id_ascending",
        products,
    )

    assert result == {"P001": 20, "P002": 10}


def test_allocate_by_unit_margin():
    """Prioritise the product with the highest unit margin."""
    # Same numbers as above; P002 (higher margin) is served first
    products = {
        "P001": {"purchase_cost": 100, "selling_price": 200},
        "P002": {"purchase_cost": 100, "selling_price": 400},
    }
    stock = {"P001": 140, "P002": 130}
    requested = {"P001": 20, "P002": 20}

    result = allocate(
        requested,
        stock,
        300,
        "unit_margin_descending",
        products,
    )

    assert result == {"P001": 10, "P002": 20}


def test_allocate_exact_free_space():
    """Approve all requested units when they exactly fit."""
    # 20 + 10 = 30 = free space, so both rules approve everything
    products = {
        "P001": {"purchase_cost": 100, "selling_price": 200},
        "P002": {"purchase_cost": 100, "selling_price": 400},
    }
    stock = {"P001": 140, "P002": 130}
    requested = {"P001": 20, "P002": 10}

    for rule in ("product_id_ascending", "unit_margin_descending"):
        result = allocate(requested, stock, 300, rule, products)

        assert result == {"P001": 20, "P002": 10}


def test_allocate_no_free_space():
    """Approve zero units when storage is full."""
    # stock 180 + 120 = 300 = capacity, so no free space is 0
    products = {
        "P001": {"purchase_cost": 100, "selling_price": 200},
        "P002": {"purchase_cost": 100, "selling_price": 400},
    }
    stock = {"P001": 180, "P002": 120}
    requested = {"P001": 20, "P002": 20}

    for rule in ("product_id_ascending", "unit_margin_descending"):
        result = allocate(requested, stock, 300, rule, products)

        assert result == {"P001": 0, "P002": 0}


def test_allocate_equal_margins():
    """Break equal-margin ties by ascending product ID."""
    # both margins = 100 -> tie broken by ascending product ID (rule from README)
    products = {
        "P001": {"purchase_cost": 100, "selling_price": 200},
        "P002": {"purchase_cost": 200, "selling_price": 300},
    }
    stock = {"P001": 140, "P002": 130}
    requested = {"P002": 20, "P001": 20}

    result = allocate(
        requested,
        stock,
        300,
        "unit_margin_descending",
        products,
    )

    assert result == {"P001": 20, "P002": 10}


# --- make_order_limiter (array adapter for run_simulation) -----------------

# Product "A" sorts first but "B" has the higher margin (300 vs 100), so the
# two rules disagree whenever space is short.
# dict lists B before A on purpose: the limiter must sort IDs itself
LIMITER_PRODUCTS = {
    "B": {"purchase_cost": 100, "selling_price": 400, "initial_stock": 4},
    "A": {"purchase_cost": 100, "selling_price": 200, "initial_stock": 5},
}


def test_limiter_returns_sorted_int_array_matching_allocate():
    """Arrays are in sorted product order (A, B) and equal allocate()."""
    # stock A=3, B=2 -> free space 10 - 5 = 5; requested A=4, B=6 (10 > 5)
    requested = np.array([4, 6])
    stock = np.array([3, 2])

    by_id = make_order_limiter(LIMITER_PRODUCTS, 10, "product_id_ascending")
    by_margin = make_order_limiter(LIMITER_PRODUCTS, 10, "unit_margin_descending")
    result_id = by_id(requested, stock)
    result_margin = by_margin(requested, stock)

    # product_id: A gets its 4, B the remaining 1
    assert result_id.tolist() == [4, 1]
    # margin: B gets all 5, A nothing left
    assert result_margin.tolist() == [0, 5]
    # CHECK: int64 holds only if storage.py sets the dtype explicitly
    assert result_id.dtype == np.int64
    assert result_margin.dtype == np.int64

    # cross-check: the array adopter must agree with allocate() on dicts
    for rule, result in (
        ("product_id_ascending", result_id),
        ("unit_margin_descending", result_margin),
    ):
        expected = allocate(
            {"A": 4, "B": 6}, {"A": 3, "B": 2}, 10, rule, LIMITER_PRODUCTS
        )
        assert result.tolist() == [expected["A"], expected["B"]]
    # inputs are not modified
    assert requested.tolist() == [4, 6]
    assert stock.tolist() == [3, 2]


def test_limiter_passes_orders_through_when_they_fit():
    """Orders that fit in the free space are returned unchanged."""
    limiter = make_order_limiter(LIMITER_PRODUCTS, 10, "unit_margin_descending")

    # free space 10 - 5 = 5, requested 2 + 3 = 5
    assert limiter(np.array([2, 3]), np.array([3, 2])).tolist() == [2, 3]


def test_limiter_unknown_rule_raises():
    """An unknown rule is rejected (by allocate) when the limiter is used."""
    # CHECK: the error comes when the limiter is called, not when it is built.
    # If allocate() returns early when orders fit, a typo in the config rule could go
    # unnoticed in a run where space never binds. Validate up front.
    limiter = make_order_limiter(LIMITER_PRODUCTS, 10, "largest_first")
    with pytest.raises(ValueError, match="Unknown allocation rule"):
        limiter(np.array([4, 6]), np.array([3, 2]))


# --- full simulations with the limiter ----------------------------------------


def test_simulation_never_exceeds_capacity():
    """With the limiter, stock + orders stay within capacity every day."""
    products = {
        "P001": {"purchase_cost": 100, "selling_price": 150, "initial_stock": 5},
        "P002": {"purchase_cost": 100, "selling_price": 300, "initial_stock": 4},
        "P003": {"purchase_cost": 100, "selling_price": 200, "initial_stock": 3},
    }
    demand = np.array(
        [[4, 3, 2], [2, 5, 3], [6, 1, 4], [0, 4, 1], [3, 3, 3], [5, 0, 2]]
    )
    capacity = 15
    policy = OrderUpToPolicy(threshold=4, target=8)

    # Sanity check: proves the test is not vacuous (no limiter -> capacity broken).
    # CHECK: 4th/5th args are positional (1, 100). 100 = order cost in cents;
    # confirm what 1 is in simulation.py. Keyword args would be clearer.
    # Sanity check: without the limit the policy would break capacity
    # (day 1: closing 1+1+1 = 3, orders 7+7+7 = 21 -> 24 > 15).
    free = run_simulation(products, demand, policy, 1, 100)
    assert (free.closing_stock.sum(axis=1) + free.ordered.sum(axis=1)).max() > capacity

    for rule in RULES:
        limiter = make_order_limiter(products, capacity, rule)
        result = run_simulation(products, demand, policy, 1, 100, limiter)

        # Check 1 (spec: "enforce capacity before ordering"): closing + orders
        total_after_orders = result.closing_stock.sum(axis=1) + result.ordered.sum(
            axis=1
        )
        assert (total_after_orders <= capacity).all()
        # Check 2: (spec: "units arriving the next morning"): opening +received
        # next morning: opening stock + deliveries never exceed capacity
        morning = result.opening_stock.sum(axis=1) + result.received.sum(axis=1)
        assert (morning <= capacity).all()
        assert (result.opening_stock >= 0).all()
        assert (result.closing_stock >= 0).all()
        assert (result.ordered >= 0).all()
        # the limit binds on day 1: exactly the free space 15 - 3 = 12 is ordered
        assert result.ordered[0].sum() == 12


def test_binding_rules_differ_and_order_cost_only_for_real_orders():
    """The rules allocate differently; order cost only where units > 0.

    Products A (margin 100, initial 5) and B (margin 300, initial 4),
    capacity 9, FixedQuantity(threshold=3, quantity=5), order cost 100.

    Day 1 (both rules): sell A 3, B 2 -> close [2, 2], free 9 - 4 = 5,
    policy asks [5, 5].
      product_id: [5, 0]        unit_margin: [0, 5]
    Day 2, demand [1, 1]:
      product_id: open [2, 2] + recv [5, 0] -> sell 1, 1 -> close [6, 1],
        free 2, policy asks [0, 5] -> [0, 2]
      unit_margin: open [2, 2] + recv [0, 5] -> sell 1, 1 -> close [1, 6],
        free 2, policy asks [5, 0] -> [2, 0]
    """
    # docsting trace verified by hand: all numbers match
    demand = np.array([[3, 2], [1, 1]])
    policy = FixedQuantityPolicy(threshold=3, quantity=5)

    by_id = run_simulation(
        LIMITER_PRODUCTS,
        demand,
        policy,
        1,
        100,
        make_order_limiter(LIMITER_PRODUCTS, 9, "product_id_ascending"),
    )
    by_margin = run_simulation(
        LIMITER_PRODUCTS,
        demand,
        policy,
        1,
        100,
        make_order_limiter(LIMITER_PRODUCTS, 9, "unit_margin_descending"),
    )

    assert by_id.product_ids == ["A", "B"]
    assert by_id.ordered.tolist() == [[5, 0], [0, 2]]
    assert by_id.closing_stock.tolist() == [[2, 2], [6, 1]]
    # Spec rule: fixed cost only for approved units > 0. On day 1 B asks for 5 but gets
    # 0 under product_id, so no cost is charged for it.
    assert by_id.order_cost.tolist() == [[100, 0], [0, 100]]

    assert by_margin.ordered.tolist() == [[0, 5], [2, 0]]
    assert by_margin.closing_stock.tolist() == [[2, 2], [1, 6]]
    assert by_margin.order_cost.tolist() == [[0, 100], [100, 0]]
