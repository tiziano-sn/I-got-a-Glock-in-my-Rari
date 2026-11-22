"""EXTENSION B: storage capacity + allocation rules.     OWNER: Person D

Spec: "Choose exactly one extension" (B) + "Simulation conventions".
Config: [storage] capacity_units = 300,
        allocation_rules = ["product_id_ascending", "unit_margin_descending"]

One item = one storage unit. Every ordered unit arrives next morning before
anything is sold, so the capacity rule is:
    end_of_day_total_stock + total_ordered  <=  capacity

Implemented:
- check_initial_stock: rejects initial stock above capacity.
- allocate: if all requested orders fit in the free space they are granted
  unchanged; otherwise the free space is handed out product by product in
  the order given by the rule (a product may get less than asked, or 0):
    "product_id_ascending"    P001 first, then P002, ...
    "unit_margin_descending"  highest (selling_price - purchase_cost) first,
                              equal margins broken by ascending product id
- make_order_limiter: adapts allocate to the engine's array-based
  limit_orders hook (run_simulation(..., limit_orders=...)).
"""

from collections.abc import Callable

import numpy as np

ALLOCATION_RULES = ("product_id_ascending", "unit_margin_descending")


def check_initial_stock(products: dict, capacity: int) -> None:
    """Raise ValueError if initial stock exceeds storage capacity."""
    total_stock = 0

    for product in products.values():
        total_stock += product["initial_stock"]

    if total_stock > capacity:
        raise ValueError(
            f"Initial stock ({total_stock}) exceeds storage capacity ({capacity})."
        )


def allocate(
    requested: dict[str, int],
    stock: dict[str, int],
    capacity: int,
    rule: str,
    products: dict,
) -> dict[str, int]:
    """Allocate replenishment orders within the available storage space.

    Inputs must contain validated, non-negative integer quantities.
    Stock represents end-of-day inventory before next-morning deliveries.
    Equal margins are resolved by ascending product ID.
    Return a new dictionary without modifying the inputs.
    """
    if rule not in ALLOCATION_RULES:
        raise ValueError(f"Unknown allocation rule: {rule}")

    free_space = capacity - sum(stock.values())

    if free_space < 0:
        raise ValueError("Current stock exceeds storage capacity.")

    if sum(requested.values()) <= free_space:
        return requested.copy()

    if rule == "product_id_ascending":
        product_ids = sorted(requested)
    else:
        product_ids = sorted(
            requested,
            key=lambda product_id: (
                -(
                    products[product_id]["selling_price"]
                    - products[product_id]["purchase_cost"]
                ),
                product_id,
            ),
        )

    approved = {}

    for product_id in product_ids:
        quantity = min(requested[product_id], free_space)
        approved[product_id] = quantity
        free_space -= quantity

    return approved


def make_order_limiter(
    products: dict[str, dict], capacity: int, rule: str
) -> Callable[[np.ndarray, np.ndarray], np.ndarray]:
    """Build a limit_orders function for run_simulation.

    The returned function takes (requested orders, end-of-day stock) as int
    arrays in sorted(product_id) order and returns the approved orders as an
    int64 array in the same order, using allocate() with the given rule.
    """
    if rule not in ALLOCATION_RULES:
        raise ValueError(f"Unknown allocation rule: {rule}")

    product_ids = sorted(products)

    def limit_orders(requested: np.ndarray, stock: np.ndarray) -> np.ndarray:
        approved = allocate(
            {pid: int(q) for pid, q in zip(product_ids, requested, strict=True)},
            {pid: int(q) for pid, q in zip(product_ids, stock, strict=True)},
            capacity,
            rule,
            products,
        )
        return np.array([approved[pid] for pid in product_ids], dtype=np.int64)

    return limit_orders
