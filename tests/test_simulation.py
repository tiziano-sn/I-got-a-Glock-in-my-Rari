"""Tests for simulation and demand generation.   OWNER: Tiziano

The paper example in conftest.py provides the expected totals and daily quantities.
"""

import numpy as np
import pytest

from inventory.demand import generate_demand
from inventory.policies import FixedQuantityPolicy, OrderUpToPolicy
from inventory.simulation import daily_rows, run_simulation, summarise

POLICY = FixedQuantityPolicy(threshold=3, quantity=5)


def simulate(products, demand, policy=POLICY):
    return run_simulation(
        products, demand, policy, holding_cost_cents=1, order_cost_cents=100
    )


def test_paper_example_totals(tiny_products, tiny_demand):
    summary = summarise(simulate(tiny_products, tiny_demand), tiny_products)
    shop = summary["SHOP"]
    assert shop["revenue"] == 2950
    assert shop["cogs"] == 1250
    assert shop["gross_profit"] == 1700
    assert shop["holding_cost"] == 12
    assert shop["order_cost"] == 400
    assert shop["operating_result"] == 1288
    assert shop["units_sold"] == 16
    assert shop["units_lost"] == 1
    assert shop["fulfilment_rate"] == pytest.approx(16 / 17)
    assert shop["final_stock"] == 6
    assert shop["outstanding_order"] == 5
    assert shop["final_inventory_value"] == 350
    assert summary["P1"]["operating_result"] == 1144
    assert summary["P2"]["operating_result"] == 144
    assert summary["P2"]["fulfilment_rate"] == 0.875


def test_paper_example_daily_quantities(tiny_products, tiny_demand):
    result = simulate(tiny_products, tiny_demand)
    assert result.closing_stock.tolist() == [[2, 1], [3, 0], [1, 5]]
    assert result.ordered.tolist() == [[5, 5], [0, 5], [5, 0]]
    assert result.lost.tolist() == [[0, 0], [0, 1], [0, 0]]


def test_orders_arrive_next_morning(tiny_products, tiny_demand):
    result = simulate(tiny_products, tiny_demand)
    # No deliveries are due on the first morning.
    assert result.received[0].tolist() == [0, 0]
    assert (result.received[1:] == result.ordered[:-1]).all()


def test_final_day_order_is_outstanding_not_stock(tiny_products, tiny_demand):
    result = simulate(tiny_products, tiny_demand)
    summary = summarise(result, tiny_products)
    assert summary["P1"]["outstanding_order"] == 5
    # the 5 units ordered on the last day are still on the way
    assert summary["P1"]["final_stock"] == 1
    # but the 100 cent fee is charged anyway, when the order is placed
    assert result.order_cost[-1].tolist() == [100, 0]


@pytest.mark.parametrize(
    "policy", [FixedQuantityPolicy(20, 40), OrderUpToPolicy(20, 60)]
)
def test_stock_conservation_and_never_negative(policy):
    products = {
        pid: {"purchase_cost": 100, "selling_price": 200, "initial_stock": 30}
        for pid in ("P1", "P2", "P3")
    }
    demand = generate_demand({"P1": 5.0, "P2": 15.0, "P3": 40.0}, days=60, seed=1)
    result = simulate(products, demand, policy)

    for name in (
        "opening_stock",
        "received",
        "sold",
        "lost",
        "closing_stock",
        "ordered",
    ):
        assert (getattr(result, name) >= 0).all(), name
    initial = np.full(3, 30)
    assert (
        initial + result.received.sum(axis=0) - result.sold.sum(axis=0)
        == result.closing_stock[-1]
    ).all()
    assert (result.closing_stock[:-1] == result.opening_stock[1:]).all()
    assert (result.sold + result.lost == demand).all()


def test_zero_demand_gives_no_fulfilment_rate(tiny_products):
    summary = summarise(
        simulate(tiny_products, np.zeros((3, 2), dtype=int)), tiny_products
    )
    assert summary["SHOP"]["fulfilment_rate"] is None
    assert summary["SHOP"]["revenue"] == 0


def test_demand_is_reproducible_non_negative_integers():
    means = {"P2": 3.0, "P1": 10.0}
    first = generate_demand(means, days=60, seed=2026)
    assert first.shape == (60, 2)
    assert np.issubdtype(first.dtype, np.integer) and (first >= 0).all()
    assert np.array_equal(first, generate_demand(means, days=60, seed=2026))
    assert not np.array_equal(first, generate_demand(means, days=60, seed=7))
    # P1 comes first by ID and has the higher expected daily demand.
    assert first[:, 0].mean() > first[:, 1].mean()


def test_order_limiter_hook_replaces_requested_orders(tiny_products, tiny_demand):
    result = run_simulation(
        tiny_products,
        tiny_demand,
        POLICY,
        1,
        100,
        limit_orders=lambda requested, stock: requested * 0,
    )
    assert result.ordered.sum() == 0 and result.order_cost.sum() == 0


def test_daily_rows_shape(tiny_products, tiny_demand):
    rows = daily_rows(simulate(tiny_products, tiny_demand))
    assert len(rows) == 6
    assert rows[2] == {
        "policy": "fixed_quantity",
        "day": 2,
        "product_id": "P1",
        "opening_stock": 2,
        "received": 5,
        "demand": 4,
        "sold": 4,
        "lost": 0,
        "closing_stock": 3,
        "ordered": 0,
        "revenue_cents": 1000,
        "cogs_cents": 400,
        "holding_cost_cents": 3,
        "order_cost_cents": 0,
    }


def test_demand_shape_mismatch_raises(tiny_products):
    with pytest.raises(ValueError):
        simulate(tiny_products, np.zeros((3, 5), dtype=int))
