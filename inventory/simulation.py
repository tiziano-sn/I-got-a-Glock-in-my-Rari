"""The day-by-day simulation engine.                    OWNER: Person C
                                                        (storage hook: Person D)
Spec: "Daily event order", "Measures", "Simulation conventions".

ONE function runs any policy; no copy-pasted versions per policy.

TODO
[ ] run_simulation(products, demand, policy, costs, storage_rule=None)
        -> list of daily rows (one dict per day per product)
    Day 1 starts with initial_stock and nothing on order. Then each day:
      1. receive yesterday's orders            stock += pending
      2. sold = min(demand, stock)
      3. lost = demand - sold
      4. holding cost on end-of-day stock
      5. requested = policy.order_quantity(stock) for each product
         if storage_rule is not None:
             orders = storage.allocate(requested, stock, capacity, rule, products)
         fixed order cost only for products with an order > 0
    Final day: orders are recorded + charged, but reported as
    "outstanding orders", NOT added to final stock.
[ ] summarise(daily_rows, products) -> per-product and shop totals:
      revenue, COGS, gross profit, holding cost, ordering cost,
      operating result, units sold, units lost, fulfilment rate
      (sold / demand; "n/a" when demand is 0), final stock,
      final inventory value (reported separately, NOT subtracted as COGS)
[ ] Tip: use NumPy arrays (days x products) for stock/sales/lost to do the
    sums with .sum(axis=0) instead of long Python loops.

Tests: tests/test_simulation.py  (hand-calculated small example,
stock conservation, stock never negative, orders arrive next morning)
"""
