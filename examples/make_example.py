"""Write an artificial example table to examples/example.csv. No real data is involved."""

from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(2026)
n = 200
z = rng.multivariate_normal([0, 0], [[1, 0.7], [0.7, 1]], n)
df = pd.DataFrame(
    {
        "run": [f"RUN-{i:03d}" for i in range(1, n + 1)],
        "viability_pct": np.round(np.clip(88 + 4 * z[:, 0], 60, 100), 1),
        "titer": np.round(np.exp(10 + 0.4 * z[:, 1]), -2).astype(int),
        "colonies": rng.poisson(12, n),
        "operator": rng.choice(["op1", "op2", "op3"], n),
        "run_date": (pd.Timestamp("2025-01-01") + pd.to_timedelta(rng.integers(0, 365, n), "D")).strftime("%Y-%m-%d"),
    }
)
df.loc[rng.random(n) < 0.1, "colonies"] = None
df["colonies"] = df["colonies"].astype("Int64")
out = Path(__file__).with_name("example.csv")
df.to_csv(out, index=False, na_rep="NA")
print(f"wrote {out}")
