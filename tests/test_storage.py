"""Tests for inventory/storage.py (extension B).  OWNER: Person D

[ ] boundary: request exactly equal to free space -> fully granted
[ ] boundary: free space 0 -> every order becomes 0
[ ] request above free space -> total ordered == free space
[ ] the two rules give priority to different products
[ ] initial stock above capacity is rejected
[ ] with capacity on, total stock never exceeds capacity on any day
"""


import pytest

from inventory.storage import allocate, check_initial_stock


def test_initial_stock_below_capacity():
    """Accept initial stock below capacity."""
    products = {
        "P001": {"initial_stock": 180},
        "P002": {"initial_stock": 90},
    }

    assert check_initial_stock(products, 300) is None


def test_initial_stock_equal_to_capacity():
    """Accept initial stock exactly equal to capacity."""
    products = {
        "P001": {"initial_stock": 180},
        "P002": {"initial_stock": 120},
    }

    assert check_initial_stock(products, 300) is None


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
