"""Shared test helpers (pytest "fixtures"). Run all tests with:  python -m pytest

PAPER EXAMPLE (use it in any test; all money in cents)
-------------------------------------------------------
Products  P1: cost 100, price 250, initial stock 5
          P2: cost  50, price 100, initial stock 2
Costs     holding 1 per unit per day, fixed order cost 100 per product order
Policy    FixedQuantity(threshold=3, quantity=5)
Demand    P1: 3, 4, 2      P2: 1, 7, 0

      | P1: open recv avail sold lost close order | P2: open recv avail sold lost close order
Day 1 |       5    0    5    3    0    2     5    |      2    0    2    1    0    1     5
Day 2 |       2    5    7    4    0    3     0    |      1    5    6    6    1    0     5
Day 3 |       3    0    3    2    0    1     5*   |      0    5    5    0    0    5     0
(* final-day order: charged but outstanding, not in final stock)

                 P1                 P2                 SHOP
units sold       9                  7                  16
units lost       0                  1                  1
revenue          9*250 = 2250       7*100 = 700        2950
COGS             9*100 = 900        7*50  = 350        1250
gross profit     1350               350                1700
holding          2+3+1 = 6          1+0+5 = 6          12
ordering         2 orders = 200     2 orders = 200     400
operating result 1350-6-200 = 1144  350-6-200 = 144    1288
fulfilment       9/9 = 1.0          7/8 = 0.875        16/17
final stock      1                  5                  6
outstanding      5                  0                  5
inventory value  1*100 = 100        5*50 = 250         350
"""

import numpy as np
import pytest


@pytest.fixture
def tiny_products() -> dict[str, dict]:
    return {
        "P1": {
            "name": "A",
            "category": "X",
            "purchase_cost": 100,
            "selling_price": 250,
            "initial_stock": 5,
        },
        "P2": {
            "name": "B",
            "category": "X",
            "purchase_cost": 50,
            "selling_price": 100,
            "initial_stock": 2,
        },
    }


@pytest.fixture
def tiny_demand() -> np.ndarray:
    """Rows = days, columns = P1, P2 (sorted product_id order)."""
    return np.array([[3, 1], [4, 7], [2, 0]])
