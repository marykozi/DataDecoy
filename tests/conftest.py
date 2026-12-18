import numpy as np
import pandas as pd
import pytest


def mixed_frame(n, seed):
    """Artificial table covering the column types DataDecoy must handle; no real data."""
    rng = np.random.default_rng(seed)
    z = rng.multivariate_normal([0, 0, 0], [[1, 0.8, 0.5], [0.8, 1, 0.4], [0.5, 0.4, 1]], n)
    df = pd.DataFrame(
        {
            "sample": [f"S{i:04d}" for i in range(n)],
            "normal": np.round(50 + 10 * z[:, 0], 2),
            "lognormal": np.round(np.exp(1 + 0.6 * z[:, 1]), 3),
            "count": rng.poisson(np.exp(1.5 + 0.5 * z[:, 2])),
            "binary": (z[:, 0] + rng.normal(0, 1, n) > 0).astype(int),
            "group": rng.choice(["A", "B", "C", "D"], n, p=[0.5, 0.3, 0.15, 0.05]),
            "constant": "7.0",
            "with_missing": np.round(z[:, 2] + rng.normal(0, 0.5, n), 2),
            "percent": np.round(np.clip(60 + 15 * z[:, 0] + rng.normal(0, 8, n), 0, 100), 1),
            "date": (pd.Timestamp("2024-01-01") + pd.to_timedelta(rng.integers(0, 365, n), "D")).strftime("%Y-%m-%d"),
        }
    )
    df["with_missing"] = df["with_missing"].astype(object)
    df.loc[rng.random(n) < 0.2, "with_missing"] = None
    return df


def as_text(df, missing="NA"):
    return df.map(lambda v: missing if v is None or (isinstance(v, float) and np.isnan(v)) else str(v))


def omics_frame(genes, samples, seed):
    rng = np.random.default_rng(seed)
    base = rng.lognormal(4, 1.5, genes)
    counts = rng.negative_binomial(5, 5 / (5 + base[:, None] * rng.lognormal(0, 0.2, samples)), (genes, samples))
    df = pd.DataFrame(counts, columns=[f"sample_{j + 1}" for j in range(samples)])
    df.insert(0, "gene", [f"GENE{i}" for i in range(genes)])
    return df


@pytest.fixture
def mixed_csv(tmp_path):
    path = tmp_path / "mixed.csv"
    as_text(mixed_frame(300, 1)).to_csv(path, index=False)
    return path


@pytest.fixture
def workbook(tmp_path):
    path = tmp_path / "book.xlsx"
    df = mixed_frame(120, 2)
    with pd.ExcelWriter(path) as xl:
        df.drop(columns="date").to_excel(xl, sheet_name="measurements", index=False)
        df.iloc[:15, :4].to_excel(xl, sheet_name="small", index=False)
        pd.DataFrame().to_excel(xl, sheet_name="empty", index=False)
    return path
