import numpy as np
import pandas as pd
from scipy import stats
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

# CART
# ---


def _predictors(ranks, j, max_predictors):
    if j <= max_predictors:
        return list(range(j))
    # wide tables: use the earlier columns most rank-correlated with this one; cost grows with predictors squared
    corr = ranks.iloc[:, :j].corrwith(ranks.iloc[:, j]).abs().fillna(0)
    return sorted(corr.nlargest(max_predictors).index)


def _draw_from_leaves(y, real_leaf, syn_leaf, cont, noise_scale, rng):
    # one random donor per synthetic row from the real rows in the same leaf; donors carry their missing values,
    # so missingness linked to other columns is kept
    order = np.argsort(real_leaf, kind="stable")
    leaves, start, count = np.unique(real_leaf[order], return_index=True, return_counts=True)
    pos = np.searchsorted(leaves, syn_leaf)
    draw = y[order[start[pos] + (rng.random(syn_leaf.size) * count[pos]).astype(int)]]
    if cont:
        # noise sized to the leaf, not the whole column, so links to earlier columns survive (Silverman's rule)
        spread = pd.Series(y).groupby(real_leaf).agg(["std", "count"]).reindex(leaves)
        sd, known = spread["std"].fillna(0).to_numpy(), spread["count"].to_numpy()
        bandwidth = np.where(known > 1, noise_scale * 1.06 * sd * np.maximum(known, 1) ** -0.2, 0.0)
        draw = draw + rng.standard_normal(syn_leaf.size) * bandwidth[pos]
    return draw


def cart(
    X: np.ndarray,
    kinds: list[str],
    seed: int,
    n_out: int | None = None,
    min_leaf: int = 10,
    noise_scale: float = 1.0,
    max_predictors: int = 30,
) -> np.ndarray:
    """Sequential CART with local imitation (D8). X: floats, NaN = missing; kinds: 'cat', 'discrete' or 'cont'."""
    rng = np.random.default_rng(seed)
    n, p = X.shape
    n_out = n if n_out is None else n_out
    syn = np.empty((n_out, p))
    ranks = pd.DataFrame(X).rank() if p > max_predictors + 1 else None
    for j in range(p):
        y = X[:, j]
        observed = ~np.isnan(y)
        real_leaf, syn_leaf = np.zeros(n, int), np.zeros(n_out, int)
        if j > 0 and observed.sum() >= 2 * min_leaf and np.unique(y[observed]).size > 1:
            cols = _predictors(ranks, j, max_predictors)
            tree = (DecisionTreeClassifier if kinds[j] == "cat" else DecisionTreeRegressor)(
                min_samples_leaf=min_leaf, random_state=seed
            )
            tree.fit(X[observed][:, cols], y[observed])
            real_leaf, syn_leaf = tree.apply(X[:, cols]), tree.apply(syn[:, cols])
        syn[:, j] = _draw_from_leaves(y, real_leaf, syn_leaf, kinds[j] == "cont", noise_scale, rng)
    return syn


# Regression
# ---


def _normal_scores(y, kind, rng):
    out = np.full(y.size, np.nan)
    ok = ~np.isnan(y)
    if kind == "cat":
        # each category occupies its frequency interval on (0, 1); a random point inside gives the score.
        # This attenuates correlations involving categorical columns (known limitation).
        codes, counts = np.unique(y[ok], return_counts=True)
        cum = np.concatenate([[0], np.cumsum(counts) / counts.sum()])
        k = np.searchsorted(codes, y[ok])
        u = cum[k] + rng.random(ok.sum()) * (cum[k + 1] - cum[k])
    else:
        u = (stats.rankdata(y[ok]) - 0.5) / ok.sum()
    out[ok] = stats.norm.ppf(np.clip(u, 1e-9, 1 - 1e-9))
    return out


def _from_scores(z, y, kind):
    observed = y[~np.isnan(y)]
    u = stats.norm.cdf(z)
    if kind == "cat":
        codes, counts = np.unique(observed, return_counts=True)
        cum = np.cumsum(counts) / counts.sum()
        return codes[np.minimum(np.searchsorted(cum, u), codes.size - 1)]
    # continuous columns interpolate between observed values, so new values are not copies;
    # discrete columns take observed values
    return np.quantile(observed, u, method="linear" if kind == "cont" else "inverted_cdf")


def regression(
    X: np.ndarray, kinds: list[str], seed: int, n_out: int | None = None, q: float = 0.05, **_: object
) -> np.ndarray:
    """Correlation-based sequential regression on normal scores (D11). Keeps monotone links only."""
    rng = np.random.default_rng(seed)
    n, p = X.shape
    n_out = n if n_out is None else n_out
    scores = np.column_stack([_normal_scores(X[:, j], kinds[j], rng) for j in range(p)])
    frame = pd.DataFrame(scores)
    r = frame.corr().fillna(0).to_numpy()
    pairs_n = frame.notna().astype(int).T @ frame.notna().astype(int)
    iu = np.triu_indices(p, 1)
    linked = np.zeros((p, p), bool)
    if iu[0].size:
        # link only pairs whose correlation survives Benjamini-Hochberg at q (Fisher z test)
        z = np.arctanh(np.clip(r[iu], -0.999999, 0.999999)) * np.sqrt(np.maximum(pairs_n.to_numpy()[iu] - 3, 1))
        reject = stats.false_discovery_control(2 * stats.norm.sf(np.abs(z))) < q
        linked[iu[0][reject], iu[1][reject]] = True
        linked |= linked.T
    syn_scores = np.empty((n_out, p))
    for j in range(p):
        pred = [k for k in range(j) if linked[j, k]]
        rows = ~np.isnan(scores[:, [j] + pred]).any(axis=1)
        if not pred or rows.sum() <= len(pred) + 2:
            syn_scores[:, j] = rng.standard_normal(n_out)
            continue
        A = np.column_stack([np.ones(rows.sum()), scores[rows][:, pred]])
        beta = np.linalg.lstsq(A, scores[rows, j], rcond=None)[0]
        resid_sd = np.std(scores[rows, j] - A @ beta, ddof=A.shape[1])
        syn_scores[:, j] = np.column_stack([np.ones(n_out), syn_scores[:, pred]]) @ beta + rng.normal(
            0, resid_sd, n_out
        )
    syn = np.column_stack([_from_scores(syn_scores[:, j], X[:, j], kinds[j]) for j in range(p)]).astype(float)
    # missing cells: exact observed count, placed at random (MCAR)
    for j in range(p):
        n_missing = round(np.isnan(X[:, j]).mean() * n_out)
        syn[rng.choice(n_out, n_missing, replace=False), j] = np.nan
    return syn
