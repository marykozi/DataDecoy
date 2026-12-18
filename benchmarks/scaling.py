"""Time the CART engine on artificial numeric tables of increasing size.

Run: python benchmarks/scaling.py [--big]   (--big adds 1 000 000 rows, a few minutes)
"""

import sys
import time

import numpy as np

from datadecoy.engine import cart


def correlated_numbers(n, p, seed=0):
    rng = np.random.default_rng(seed)
    factors = rng.standard_normal((n, 5))
    return factors @ rng.standard_normal((5, p)) + rng.standard_normal((n, p))


def main(big=False):
    sizes = [(10_000, 20, 30), (100_000, 20, 30), (10_000, 200, 200), (10_000, 200, 20)]
    if big:
        sizes.insert(2, (1_000_000, 20, 30))
    print(f"{'rows':>10} {'columns':>8} {'predictors':>11} {'seconds':>8}")
    for n, p, max_predictors in sizes:
        x = correlated_numbers(n, p)
        start = time.perf_counter()
        cart(x, ["cont"] * p, seed=1, max_predictors=max_predictors)
        print(f"{n:>10,} {p:>8} {min(p - 1, max_predictors):>11} {time.perf_counter() - start:>8.1f}")


if __name__ == "__main__":
    main(big="--big" in sys.argv)
