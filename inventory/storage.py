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
