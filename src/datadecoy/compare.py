import numpy as np
import pandas as pd
from scipy import stats


def similarity(real: np.ndarray, syn: np.ndarray, kinds: list[str]) -> dict[str, float]:
    """Worst-case KS (numeric), total variation (categorical) and Spearman change between real and synthetic."""
    # descriptive distances, to be read against two independent real samples; not tests of equivalence
    out = {"max_ks": np.nan, "max_tv": np.nan, "max_spearman_change": np.nan}
    ks, tv = [], []
    for j, kind in enumerate(kinds):
        a, b = real[:, j], syn[:, j]
        a, b = a[~np.isnan(a)], b[~np.isnan(b)]
        if not len(a) or not len(b):
            continue
        if kind == "cat":
            p = pd.Series(a).value_counts(normalize=True)
            q = pd.Series(b).value_counts(normalize=True)
            tv.append(0.5 * p.subtract(q, fill_value=0).abs().sum())
        elif np.unique(a).size > 1:
            ks.append(stats.ks_2samp(a, b, method="asymp").statistic)
    if ks:
        out["max_ks"] = float(max(ks))
    if tv:
        out["max_tv"] = float(max(tv))
    if real.shape[1] > 1:
        d = (pd.DataFrame(real).corr("spearman") - pd.DataFrame(syn).corr("spearman")).abs().to_numpy()
        upper = d[np.triu_indices_from(d, 1)]
        if np.isfinite(upper).any():
            out["max_spearman_change"] = float(np.nanmax(upper))
    return out
