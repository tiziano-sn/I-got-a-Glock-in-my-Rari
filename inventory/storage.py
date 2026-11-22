"""EXTENSION B: storage capacity + allocation rules.     OWNER: Person D

Spec: "Choose exactly one extension" (B) + "Simulation conventions".
Config: [storage] capacity_units = 300,
        allocation_rules = ["product_id_ascending", "unit_margin_descending"]

One item = one storage unit. Every ordered unit arrives next morning before
anything is sold, so the check is:
    end_of_day_total_stock + total_ordered  <=  capacity

TODO
[ ] check_initial_stock(products, capacity)
      raise an error if the sum of initial_stock > capacity
[ ] allocate(requested, stock, capacity, rule, products) -> dict product_id -> int
      free_space = capacity - total stock
      if sum(requested) <= free_space: return requested unchanged
      otherwise hand out the free space in the order given by the rule:
        "product_id_ascending"    P001 first, then P002, ...
        "unit_margin_descending"  highest (price - cost) first
      a product may get less than it asked for, or 0
[ ] Comparison to produce (with the SAME demand array):
      for each policy: unconstrained  vs  each allocation rule
      -> rows in policy_comparison.csv

Tests: tests/test_storage.py  (boundary: free space exactly equal to the
request, free space 0, initial stock above capacity is rejected)
"""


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
    if rule not in ("product_id_ascending", "unit_margin_descending"):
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
