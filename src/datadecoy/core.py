import hashlib
import tomllib
from collections.abc import Callable
from os import PathLike
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from . import engine as engines
from .compare import similarity
from .io import DataDecoyError, check_output_path, file_format, read_table, write_table
from .profile import apply_rules, profile_column, to_engine
from .xlsx import synthesize_workbook

ROUGHNESS: dict[str, dict[str, Any]] = {
    # small_floor: smallest pocket allowed when a table is too small for min_leaf (None = no adaptation)
    "standard": {"min_leaf": 10, "noise_scale": 1.0, "trim": False, "small_floor": 3},
    "rough": {"min_leaf": 25, "noise_scale": 3.0, "trim": True, "small_floor": None},
}
ENGINES: dict[str, Callable[..., np.ndarray]] = {"cart": engines.cart, "regression": engines.regression}
SETTINGS = {"seed", "engine", "roughness", "overwrite"}


def load_config(path: str | PathLike[str]) -> dict:
    """Read settings from a TOML file; unknown keys are an error."""
    with open(path, "rb") as f:
        config = tomllib.load(f)
    unknown = set(config) - SETTINGS
    if unknown:
        raise DataDecoyError(f"Unknown settings in {Path(path).name}: {', '.join(sorted(unknown))}")
    return config


def _check(engine, roughness):
    if engine not in ENGINES:
        raise DataDecoyError(f"Unknown engine '{engine}'. Available: {', '.join(ENGINES)}")
    if roughness not in ROUGHNESS:
        raise DataDecoyError(f"Unknown roughness '{roughness}'. Available: {', '.join(ROUGHNESS)}")


def synthesize_table(
    body: pd.DataFrame,
    seed: int,
    engine: str = "cart",
    roughness: str = "standard",
    typed: bool = False,
    names: list[str] | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Synthesise one table of text cells (rows x columns). Returns (synthetic body, summary)."""
    _check(engine, roughness)
    level = ROUGHNESS[roughness]
    names = list(body.columns) if names is None else list(names)
    profiles = [profile_column(body[c]) for c in body.columns]
    modeled = [j for j, col in enumerate(profiles) if col.kind in ("categorical", "numeric", "datetime")]
    out = pd.DataFrame(index=body.index, columns=body.columns, dtype=object)
    summary = {
        "rows": len(body),
        "columns": body.shape[1],
        "kinds": pd.Series([c.kind for c in profiles]).value_counts().to_dict(),
        "column_kinds": [c.kind for c in profiles],
        "kept_verbatim": [names[j] for j, col in enumerate(profiles) if col.kind == "identifier"],
        "warnings": [
            f"column '{names[j]}': day and month order is ambiguous; read as {col.date_format}"
            for j, col in enumerate(profiles)
            if col.date_ambiguous
        ],
    }
    min_leaf = level["min_leaf"]
    if engine == "cart" and len(body) < 2 * min_leaf:
        if level["small_floor"] is not None and len(body) >= 2 * level["small_floor"]:
            # small tables: shrink the pockets (n / 5, at least small_floor). Links are kept better, but synthetic
            # rows sit closer to individual real rows (feasibility at n = 10-15 in DEVELOPMENT_LOG)
            min_leaf = max(level["small_floor"], len(body) // 5)
            summary["warnings"].append(
                f"only {len(body)} rows: pockets of {min_leaf} similar rows were used, so "
                "synthetic rows resemble individual real rows more closely; use roughness "
                "'rough' for sensitive data"
            )
        else:
            summary["warnings"].append(
                f"only {len(body)} rows: too few to learn links between columns at "
                f"roughness '{roughness}'; columns were synthesised independently"
            )
    if modeled:
        X = np.column_stack([to_engine(body.iloc[:, j], profiles[j]) for j in modeled])
        kinds = [
            "cat" if profiles[j].kind == "categorical" else "cont" if profiles[j].noise else "discrete" for j in modeled
        ]
        S = ENGINES[engine](X, kinds, seed, min_leaf=min_leaf, noise_scale=level["noise_scale"])
        summary["similarity"] = similarity(X, S, kinds)
        for k, j in enumerate(modeled):
            out.iloc[:, j] = apply_rules(S[:, k], profiles[j], trim=level["trim"], typed=typed)
    for j, col in enumerate(profiles):
        if col.kind == "identifier":
            out.iloc[:, j] = body.iloc[:, j].to_numpy()  # TODO v0.2.0: replace identifiers
        elif col.kind in ("empty", "constant"):
            out.iloc[:, j] = apply_rules(np.zeros(len(body)), col, typed=typed)
    return out, summary


def sha256(path: str | PathLike[str]) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def synthesize_file(
    src: str | PathLike[str],
    dst: str | PathLike[str],
    seed: int | None = None,
    engine: str = "cart",
    roughness: str = "standard",
    overwrite: bool = False,
) -> dict:
    """Write a synthetic replica of src to dst. Returns a summary dict, including the seed used."""
    _check(engine, roughness)
    dst = check_output_path(src, dst, overwrite)
    seed = int(np.random.SeedSequence().generate_state(1)[0]) if seed is None else int(seed)
    before = sha256(src)
    result = {"source": str(src), "output": str(dst), "seed": seed, "engine": engine, "roughness": roughness}
    if file_format(src) == "xlsx":
        try:
            result["sheets"] = synthesize_workbook(src, dst, seed, engine, roughness, synthesize_table)
        except DataDecoyError:
            raise
        except Exception as e:
            raise DataDecoyError(f"Cannot process workbook {Path(src).name}: {e}") from e
    else:
        header, body = read_table(src)
        if body.empty:
            syn, summary = body, {"rows": 0, "columns": len(header)}
        else:
            syn, summary = synthesize_table(body, seed, engine, roughness, names=header)
        write_table(header, syn, dst, file_format(src))
        result["sheets"] = {"": summary}
    if sha256(src) != before:
        raise DataDecoyError("Source file changed during synthesis")  # should be impossible; checked anyway
    return result
