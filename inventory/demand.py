"""Generate future demand with NumPy.                   OWNER: Person C

Spec: "Demand generation with NumPy".

TODO
[ ] generate_demand(means, days, seed) -> numpy array, shape (days, n_products)
      rng = numpy.random.default_rng(seed)
      rng.poisson(lam=..., size=(days, n_products))
      keep the product order fixed (e.g. sorted product_ids) and return it too
[ ] Generate the array ONCE and give the SAME array to every policy and
    every storage scenario (otherwise differences could be just luck).
[ ] For the report: explain in 2-3 sentences why Poisson fits
    (random whole-number counts that vary around an average).

Tests: same seed -> identical array; all values are integers >= 0.
"""
