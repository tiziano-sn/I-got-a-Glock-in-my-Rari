"""Replenishment policies: one base class + two subclasses.   OWNER: Person C

Spec: "Measures and inheritance". This is the main inheritance example
you will be asked about in the oral exam.

TODO
[ ] class ReplenishmentPolicy            (base class)
      __init__(self, threshold)        check threshold >= 0
      order_quantity(self, stock) -> int
          returns 0 if stock >= threshold (trigger is STRICTLY below),
          otherwise calls self._quantity_to_order(stock)
      _quantity_to_order(self, stock)  -> raise NotImplementedError here
[ ] class FixedQuantityPolicy(ReplenishmentPolicy)
      below threshold -> always order `quantity` (quantity > 0)
[ ] class OrderUpToPolicy(ReplenishmentPolicy)
      below threshold -> order (target - stock)   (target >= threshold)
[ ] build_policies(config) -> dict name -> policy object

The simulation only ever calls policy.order_quantity(stock), so it never
needs to know which subclass it has. That is the point of inheritance here.

Tests: tests/test_policies.py
"""
