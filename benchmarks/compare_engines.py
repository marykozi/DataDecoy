"""Compare the two engines on an artificial table against two independent real samples.

Run: python benchmarks/compare_engines.py
"""

import numpy as np
import pandas as pd
from scipy import stats

from datadecoy import synthesize_table
from datadecoy.compare import similarity
from datadecoy.profile import profile_column, to_engine


def artificial_table(n, seed):
    rng = np.random.default_rng(seed)
    z = rng.multivariate_normal([0, 0, 0], [[1, 0.8, 0.5], [0.8, 1, 0.4], [0.5, 0.4, 1]], n)
    normal = 50 + 10 * z[:, 0]
    return pd.DataFrame(
        {
            "normal": np.round(normal, 2),
            "lognormal": np.round(np.exp(1 + 0.6 * z[:, 1]), 3),
            "count": rng.poisson(np.exp(1.5 + 0.5 * z[:, 2])),
            "binary": (z[:, 0] + rng.normal(0, 1, n) > 0).astype(int),
            "group": rng.choice(["A", "B", "C", "D"], n, p=[0.5, 0.3, 0.15, 0.05]),
            # strong but non-monotone link: correlation tests do not see it
            "u_shape": np.round((normal - 50) ** 2 / 20 + rng.normal(0, 1, n), 2),
            "percent": np.round(np.clip(60 + 1.5 * (normal - 50) + rng.normal(0, 8, n), 0, 100), 1),
        }
    ).astype(str)


def engine_view(body):
    profiles = [profile_column(body[c]) for c in body]
    X = np.column_stack([to_engine(body[c], p) for c, p in zip(body, profiles, strict=True)])
    kinds = ["cat" if p.kind == "categorical" else "cont" if p.noise else "discrete" for p in profiles]
    return X, kinds


def links(frame):
    x = frame[["normal", "percent", "u_shape"]].astype(float)
    linear = x["normal"].corr(x["percent"])
    u_shape = stats.spearmanr(np.abs(x["normal"] - x["normal"].median()), x["u_shape"])[0]
    return linear, u_shape


def main(n=500, seeds=5, reference_pairs=40):
    real = artificial_table(n, 42)
    X, kinds = engine_view(real)
    reference = pd.DataFrame(
        [similarity(X, engine_view(artificial_table(n, 1000 + s))[0], kinds) for s in range(reference_pairs)]
    )
    rows = {"real vs real (95th percentile)": reference.quantile(0.95).to_dict()}
    real_linear, real_u = links(real)
    for engine in ("cart", "regression"):
        results = []
        for seed in range(seeds):
            syn, _ = synthesize_table(real, seed=seed, engine=engine)
            sim = similarity(X, engine_view(syn)[0], kinds)
            sim["linear link"], sim["U-shaped link"] = links(syn)
            results.append(sim)
        rows[f"{engine} (median of {seeds} seeds)"] = pd.DataFrame(results).median().to_dict()
    table = pd.DataFrame(rows).T
    print(f"n = {n}; real linear link {real_linear:.2f}, real U-shaped link {real_u:.2f}\n")
    print(table.round(3).to_string())


if __name__ == "__main__":
    main()
