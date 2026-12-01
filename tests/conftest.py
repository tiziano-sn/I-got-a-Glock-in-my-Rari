"""Conftest.py contains the building blocks for the tests

We run the tests with python -m pytest

PAPER EXAMPLE (use it in any test; all money in cents)

To check that the simulation does its maths correctly, we invented a tiny shop
(2 products, 3 days) and worked out every number BY HAND, on paper. The tests
in test_simulation.py run this tiny shop through our real code and check that
the computer gets exactly the same answers as the paper. If it does, we can
trust it on the real shop with 8 products and 60 days.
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
    """This def creates and returns a tiny product catalog for the paper example."""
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


# turns the tiny demand into a fixture so that it can be used in any test. the fixture is a
# function that returns the tiny demand array. the fixture is decorated with @pytest.fixture
#  so that pytest knows to treat it as a fixture. the function is named tiny_demand and returns a numpy array of shape (3, 2) representing the demand for each product on each day.
# the docstring explains what the fixture represents and how it can be used in tests.
@pytest.fixture
def tiny_demand() -> np.ndarray:
    """this represents the demand for the paper example, in units sold per day per product. its equal for every test, so we can put it in conftest.py"""
    return np.array([[3, 1], [4, 7], [2, 0]])
