"""Generate future demand with NumPy.

We used Poisson distribution as daily demand is a whole number of customers' purchases
that varies randomly from day to day around a stable average.
A Poisson distribution uses the historical daily average to generate random,
non-negative whole-number demand for each day.

We generate demand once and give every policy the same customers,
so nobody wins just by getting lucky.
"""

import numpy as np


def generate_demand(means: dict[str, float], days: int, seed: int) -> np.ndarray:
    """This function returns a demand array with one row per day
    and one column per product.

    Products are ordered by ID to match the engine. The same inputs and seed
    produce the same array each time.

    """
    if days < 1:
        raise ValueError(f"days must be at least 1, got {days}")
    lam = np.array([means[product_id] for product_id in sorted(means)], dtype=float)
    if (lam < 0).any():
        raise ValueError("mean daily demand must be non-negative")
    rng = np.random.default_rng(seed)
    # lam has one entry per product; NumPy reuses it for every day (row).
    return rng.poisson(lam=lam, size=(days, lam.size))
