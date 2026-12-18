import re
from collections import Counter
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .io import MISSING_TOKENS

SCI = re.compile(r"^[+-]?\d*\.?(\d*)[eE][+-]?\d+$")
THOUSANDS = re.compile(r"^[+-]?\d{1,3}(,\d{3})+(\.\d+)?$")
LEADING_ZERO = re.compile(r"^[+-]?0\d")  # "007" is a code, not the number 7
# Below this many distinct values an integer column is treated as discrete (counts, scores, codes) and copied
# from similar rows without noise; above it, it gets local noise like a continuous column.
DISCRETE_MAX_LEVELS = 20
# Tried in order; a column is a date column only if every value parses with one format. Day-first comes before
# month-first, so a column where every day is 12 or less is read day-first (reported as ambiguous).
DATE_FORMATS = [
    "%Y-%m-%d",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M",
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y/%m/%d",
    "%Y.%m.%d",
    "%d/%m/%Y",
    "%m/%d/%Y",
    "%d/%m/%Y %H:%M:%S",
    "%m/%d/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%m/%d/%Y %H:%M",
    "%d.%m.%Y",
    "%d-%m-%Y",
    "%m-%d-%Y",
    "%d/%m/%y",
    "%m/%d/%y",
    "%d-%b-%Y",
    "%d-%b-%y",
    "%d %b %Y",
    "%d %B %Y",
    "%b %d, %Y",
    "%B %d, %Y",
    "%b %Y",
    "%B %Y",
    "%Y%m%d",
    "%H:%M:%S",
    "%H:%M",
]


# Column profile
# ---


@dataclass
class Column:
    kind: str  # empty, constant, identifier, categorical, numeric, datetime
    missing_rate: float = 0.0
    missing_token: str | None = None
    value: str | None = None
    categories: list = field(default_factory=list)
    integer: bool = False
    decimals: int = 0
    step: float = 1.0
    sci_digits: int | None = None
    sci_char: str = "e"
    percent: bool = False
    thousands: bool = False
    date_format: str | None = None
    date_ambiguous: bool = False
    min: float = np.nan
    max: float = np.nan
    values: np.ndarray | None = None  # numeric view of the observed values, used to set bounds
    noise: bool = False


def is_missing(cells: pd.Series) -> pd.Series:
    return cells.map(lambda v: v is None or str(v).strip() in MISSING_TOKENS)


def _decimals(text):
    return len(text.split(".", 1)[1]) if "." in text else 0


def _trailing_zeros(v):
    v, k = abs(int(v)), 0
    while v and v % 10 == 0:
        v, k = v // 10, k + 1
    return k


def _seconds(text, fmt):
    return (pd.to_datetime(text, format=fmt) - pd.Timestamp(0)).dt.total_seconds().to_numpy(float)


def _date_format(text):
    unique = pd.Series(text.unique())
    if not unique.str.contains(r"\d").all():
        return None, False
    found = []
    for fmt in DATE_FORMATS:
        parsed = pd.to_datetime(unique, format=fmt, errors="coerce")
        if parsed.notna().all() and (fmt != "%Y%m%d" or parsed.dt.year.between(1900, 2100).all()):
            found.append(fmt)
            if len(found) == 2:
                break
    if not found:
        return None, False
    # ambiguous when the second matching format is the first with day and month swapped
    swapped = found[0].replace("%d", "%_").replace("%m", "%d").replace("%_", "%m")
    return found[0], len(found) == 2 and found[1] == swapped


def _numbers(text):
    """Parse a text column as numbers; returns (numbers, percent, thousands) or None."""
    if text.str.match(LEADING_ZERO).any():
        return None
    percent = bool(text.str.endswith("%").all())
    plain = text.str.rstrip("%") if percent else text
    thousands = bool(plain.str.match(THOUSANDS).any())
    if thousands:
        plain = plain.str.replace(",", "", regex=False)
    numbers = pd.to_numeric(plain, errors="coerce")
    if numbers.isna().any() or not np.isfinite(numbers).all():
        return None
    return numbers, percent, thousands


def profile_column(cells: pd.Series) -> Column:
    """Classify a column of text cells and record its format (D7, D15)."""
    miss = is_missing(cells)
    n = len(cells)
    tokens = Counter("" if v is None else str(v) for v in cells[miss])
    col = Column(
        kind="empty",
        missing_rate=miss.mean() if n else 0.0,
        missing_token=tokens.most_common(1)[0][0] if tokens else None,
    )
    text = cells[~miss].astype(str).str.strip()
    if text.empty:
        return col
    if text.nunique() == 1:
        col.kind, col.value = "constant", text.iloc[0]
        return col

    # eight-digit values are dates (20240131) when they all parse as dates, otherwise numbers
    compact_dates = text.str.fullmatch(r"\d{8}").all()
    parsed = None if compact_dates else _numbers(text)
    fmt, ambiguous = (None, False) if parsed is not None else _date_format(text)
    if parsed is None and compact_dates and fmt is None:
        parsed = _numbers(text)
    if parsed is not None:
        numbers, col.percent, col.thousands = parsed
        col.kind = "numeric"
        plain = text.str.rstrip("%").str.replace(",", "", regex=False)
        sci = plain.str.match(SCI)
        if sci.any():
            col.sci_digits = int(plain[sci].str.extract(SCI, expand=False).str.len().max())
            col.sci_char = "E" if plain[sci].str.contains("E").any() else "e"
        col.decimals = int(plain[~sci].map(_decimals).max()) if (~sci).any() else 0
        col.integer = col.decimals == 0 and col.sci_digits is None and bool((numbers == np.round(numbers)).all())
        if col.integer:
            nonzero = numbers[numbers != 0]
            # integers reported to fixed precision (1 230 000) keep that precision
            col.step = 10.0 ** min(_trailing_zeros(v) for v in nonzero) if len(nonzero) else 1.0
        col.values = numbers.to_numpy(float)
        col.noise = not col.integer or numbers.nunique() > DISCRETE_MAX_LEVELS
    elif fmt is not None:
        col.kind, col.date_format, col.date_ambiguous = "datetime", fmt, ambiguous
        col.values = _seconds(text, fmt)
        col.noise = text.nunique() > DISCRETE_MAX_LEVELS
    elif text.nunique() == len(text):
        # every value unique and not numeric: names, IDs or labels, not a category to resample; kept until v0.2.0
        col.kind = "identifier"
        return col
    else:
        col.kind = "categorical"
        col.categories = sorted(text.unique())
        return col
    col.min, col.max = float(np.min(col.values)), float(np.max(col.values))
    return col


def to_engine(cells: pd.Series, col: Column) -> np.ndarray:
    """Numeric vector for the engine (NaN for missing); categoricals become codes."""
    miss = is_missing(cells).to_numpy()
    out = np.full(len(cells), np.nan)
    text = cells[~miss].astype(str).str.strip()
    if col.kind == "categorical":
        out[~miss] = pd.Categorical(text, categories=col.categories).codes
    elif col.kind == "numeric":
        out[~miss] = _numbers(text)[0].to_numpy(float)
    elif col.kind == "datetime":
        out[~miss] = _seconds(text, col.date_format)
    return out


# Format rules
# ---


def bounds(col: Column, trim: bool) -> tuple[float, float]:
    if trim and col.values is not None:
        lo, hi = np.percentile(col.values, [1, 99])
        return float(lo), float(hi)
    return col.min, col.max


def _date_resolution(fmt):
    if "%f" in fmt:
        return None
    if "%S" in fmt:
        return "s"
    if "%M" in fmt:
        return "min"
    if "%d" in fmt:
        return "D"
    return "MS"  # month and year only


def apply_rules(x: np.ndarray, col: Column, trim: bool = False, typed: bool = False) -> list:
    """Engine output -> cells in the column's original format. typed=True gives numbers/dates for Excel."""
    n = len(x)
    missing = "" if col.missing_token is None else col.missing_token
    if col.kind in ("empty", "constant"):
        return [None if typed else missing] * n if col.kind == "empty" else [col.value] * n
    if col.kind == "categorical":
        return [(None if typed else missing) if np.isnan(v) else col.categories[int(v)] for v in x]
    out: list[object] = []
    suffix = "%" if col.percent else ""
    lo, hi = bounds(col, trim)
    for v in x:
        if np.isnan(v):
            out.append(None if typed else missing)
            continue
        v = min(max(v, lo), hi)
        if col.kind == "datetime":
            stamp = pd.Timestamp(0) + pd.Timedelta(seconds=v)
            res = _date_resolution(col.date_format)
            if res == "MS":
                stamp = stamp.normalize().replace(day=1)
            elif res:
                stamp = stamp.floor(res)
            out.append(stamp.to_pydatetime() if typed else stamp.strftime(col.date_format))
        elif col.sci_digits is not None:
            out.append(float(f"{v:.{col.sci_digits}e}") if typed else f"{v:.{col.sci_digits}{col.sci_char}}")
        elif col.integer:
            v = int(round(v / col.step) * col.step)
            text = f"{v:,}" if col.thousands else str(v)
            out.append(v if typed and not col.percent and not col.thousands else f"{text}{suffix}")
        else:
            v = round(v, col.decimals) + 0.0  # + 0.0 turns -0.0 into 0.0
            text = f"{v:,.{col.decimals}f}" if col.thousands else f"{v:.{col.decimals}f}"
            out.append(v if typed and not col.percent and not col.thousands else f"{text}{suffix}")
    return out
