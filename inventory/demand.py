"""Generate future demand with NumPy.                   OWNER: Tiziano

Why Poisson: daily demand is a whole number of customers' purchases that
varies randomly from day to day around a stable average. A Poisson
distribution with mean = the historical daily average produces exactly
that: non-negative integer counts, most of them close to the average,
occasionally much higher or lower.

Generate the array ONCE per comparison and give the SAME array to every
policy and storage rule, so differences in results are not caused by luck.
"""

import numpy as np


def generate_demand(means: dict[str, float], days: int, seed: int) -> np.ndarray:
    """Return a (days, n_products) array of Poisson demand.

    Columns follow sorted(product_id), the same order the engine uses.
    The same means, days and seed always give the same array.
    """
    if days < 1:
        raise ValueError(f"days must be at least 1, got {days}")
    lam = np.array([means[product_id] for product_id in sorted(means)], dtype=float)
    if (lam < 0).any():
        raise ValueError("mean daily demand must be non-negative")
    rng = np.random.default_rng(seed)
    # lam has one entry per product; NumPy reuses it for every day (row).
    return rng.poisson(lam=lam, size=(days, lam.size))
