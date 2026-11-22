"""The day-by-day simulation engine.                    OWNER: Person C
                                                        (storage hook: Person D)
ONE function runs any policy; there are no copy-pasted versions per policy.

Products are columns, days are rows: every quantity is a (days, n_products)
NumPy array, columns in sorted(product_id) order (same as demand.py).
All money is integer cents.

Final-day orders are recorded in `ordered` and charged the fixed order cost,
but they never arrive: they are reported as `outstanding_order`, separate
from `final_stock`.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from inventory.policies import ReplenishmentPolicy

# (requested orders, end-of-day stock) -> orders actually placed.
# Person D plugs storage allocation in here; None means no capacity limit.
OrderLimiter = Callable[[np.ndarray, np.ndarray], np.ndarray]


@dataclass
class SimulationResult:
    """Daily arrays for one policy run, each of shape (days, n_products)."""

    policy_name: str
    product_ids: list[str]
    opening_stock: np.ndarray  # on hand at start of day, before deliveries
    received: np.ndarray
    demand: np.ndarray
    sold: np.ndarray
    lost: np.ndarray
    closing_stock: np.ndarray
    ordered: np.ndarray  # placed at end of day, arrives next morning
    revenue: np.ndarray
    cogs: np.ndarray
    holding_cost: np.ndarray
    order_cost: np.ndarray


def run_simulation(
    products: dict[str, dict],
    demand: np.ndarray,
    policy: ReplenishmentPolicy,
    holding_cost_cents: int,
    order_cost_cents: int,
    limit_orders: OrderLimiter | None = None,
) -> SimulationResult:
    """Simulate every day for one policy against a fixed demand array."""
    product_ids = sorted(products)
    days, n_products = demand.shape
    if days < 1 or n_products != len(product_ids):
        raise ValueError(
            f"demand shape {demand.shape} does not match {len(product_ids)} products"
        )

    def column(key: str) -> np.ndarray:
        return np.array([products[pid][key] for pid in product_ids], dtype=np.int64)

    stock = column("initial_stock")
    pending = np.zeros(n_products, dtype=np.int64)  # day 1: nothing on order
    names = ("opening_stock", "received", "sold", "closing_stock", "ordered")
    daily = {name: np.zeros((days, n_products), dtype=np.int64) for name in names}

    for day in range(days):
        daily["opening_stock"][day] = stock
        # 1. receive yesterday's orders
        daily["received"][day] = pending
        stock = stock + pending
        # 2. sell what we can; 3. the rest of demand is lost (computed below)
        sold = np.minimum(demand[day], stock)
        daily["sold"][day] = sold
        stock = stock - sold
        # 4. holding cost is charged on this end-of-day stock (computed below)
        daily["closing_stock"][day] = stock
        # 5. place orders for tomorrow morning
        orders = policy.order_quantity(stock)
        if limit_orders is not None:
            orders = limit_orders(orders, stock)
        daily["ordered"][day] = orders
        pending = orders

    # Money follows from the quantities, so compute it for all days at once.
    sold = daily["sold"]
    return SimulationResult(
        policy_name=policy.name,
        product_ids=product_ids,
        demand=demand,
        lost=demand - sold,
        revenue=sold * column("selling_price"),
        cogs=sold * column("purchase_cost"),
        holding_cost=daily["closing_stock"] * holding_cost_cents,
        order_cost=(daily["ordered"] > 0) * order_cost_cents,
        **daily,
    )


def summarise(result: SimulationResult, products: dict[str, dict]) -> dict[str, dict]:
    """Totals per product and for the whole shop (key "SHOP").

    Money in cents. fulfilment_rate is None (n/a) when demand was zero.
    final_inventory_value is unsold stock at purchase cost, reported
    separately and NOT subtracted as cost of goods sold.
    """
    cost = np.array([products[pid]["purchase_cost"] for pid in result.product_ids])
    totals = {
        "units_demanded": result.demand.sum(axis=0),
        "units_sold": result.sold.sum(axis=0),
        "units_lost": result.lost.sum(axis=0),
        "revenue": result.revenue.sum(axis=0),
        "cogs": result.cogs.sum(axis=0),
        "holding_cost": result.holding_cost.sum(axis=0),
        "order_cost": result.order_cost.sum(axis=0),
        "final_stock": result.closing_stock[-1],
        "outstanding_order": result.ordered[-1],
    }
    totals["gross_profit"] = totals["revenue"] - totals["cogs"]
    totals["operating_result"] = (
        totals["gross_profit"] - totals["holding_cost"] - totals["order_cost"]
    )
    totals["final_inventory_value"] = totals["final_stock"] * cost

    summary: dict[str, dict] = {
        pid: {key: int(values[i]) for key, values in totals.items()}
        for i, pid in enumerate(result.product_ids)
    }
    summary["SHOP"] = {key: int(values.sum()) for key, values in totals.items()}
    for row in summary.values():
        demanded = row["units_demanded"]
        row["fulfilment_rate"] = row["units_sold"] / demanded if demanded else None
    return summary


def daily_rows(result: SimulationResult) -> list[dict]:
    """Flatten the arrays into one dict per (day, product) for CSV/database."""
    quantities = (
        "opening_stock",
        "received",
        "demand",
        "sold",
        "lost",
        "closing_stock",
        "ordered",
    )
    money = ("revenue", "cogs", "holding_cost", "order_cost")
    return [
        {
            "policy": result.policy_name,
            "day": day + 1,
            "product_id": pid,
            **{field: int(getattr(result, field)[day, i]) for field in quantities},
            # Money keys end in _cents, matching the daily_results table columns.
            **{
                f"{field}_cents": int(getattr(result, field)[day, i]) for field in money
            },
        }
        for day in range(result.demand.shape[0])
        for i, pid in enumerate(result.product_ids)
    ]
