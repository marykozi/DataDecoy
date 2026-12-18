"""Excel workbooks: clone the workbook, replace the data in every table block, then rebuild caches and verify (D14)."""

import datetime as dt
import os
import tempfile
from collections import deque
from os import PathLike
from typing import Any

import numpy as np
import openpyxl
import pandas as pd
from openpyxl.utils import get_column_letter, range_boundaries

from .xlsx_caches import rebuild_caches, verify

# Table blocks
# ---


def cell_text(v: object) -> str | None:
    """A typed Excel value as the text a person would see, so profiling treats Excel and CSV alike."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, bool):
        return str(v).upper()
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() and abs(v) < 1e15 else f"{v:.15g}"
    if isinstance(v, (dt.datetime, pd.Timestamp)):
        return v.strftime("%Y-%m-%d") if v.time() == dt.time(0) else v.isoformat(sep=" ")
    if isinstance(v, dt.date):
        return v.isoformat()
    return str(v)


def _is_formula(v):
    return isinstance(v, str) and v.startswith("=")


def _cells(r0, c0, r1, c1):
    return ((r, c) for r in range(r0, r1 + 1) for c in range(c0, c1 + 1))


def find_blocks(ws, skip: set[tuple[int, int]]) -> list[tuple[int, int, int, int]]:
    """Bounding boxes (r0, c0, r1, c1) of groups of filled cells separated by empty rows or columns."""
    filled = {(c.row, c.column) for row in ws.iter_rows() for c in row if c.value is not None} - skip
    for merged in ws.merged_cells.ranges:
        if (merged.min_row, merged.min_col) in filled:
            filled |= set(_cells(merged.min_row, merged.min_col, merged.max_row, merged.max_col))
    boxes, seen = [], set()
    for start in sorted(filled):
        if start in seen:
            continue
        queue, rows, cols = deque([start]), [], []
        seen.add(start)
        while queue:
            r, c = queue.popleft()
            rows.append(r)
            cols.append(c)
            for nb in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                if nb in filled and nb not in seen:
                    seen.add(nb)
                    queue.append(nb)
        boxes.append([min(rows), min(cols), max(rows), max(cols)])
    merged_any = True
    while merged_any:  # merge boxes that overlap after taking bounding rectangles
        merged_any = False
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
                    boxes[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    boxes.pop(j)
                    merged_any = True
                    break
            if merged_any:
                break
    return sorted(tuple(b) for b in boxes)


def split_block(ws, box: tuple[int, int, int, int]):
    """Header rows, data rows and data columns of a block. Rows or columns made of formulas are not data."""
    r0, c0, r1, c1 = box

    def value(r, c):
        return ws.cell(r, c).value

    first_data = next(
        (
            r
            for r in range(r0, r1 + 1)
            if any(value(r, c) is not None and not isinstance(value(r, c), str) for c in range(c0, c1 + 1))
        ),
        None,
    )
    if first_data is None:  # text-only block: a table only if it has a header and at least two rows below it
        if r1 - r0 < 2 or c1 == c0:
            return None
        first_data = r0 + 1
    header_rows = list(range(r0, first_data))
    rows = list(range(first_data, r1 + 1))
    cols = [
        c
        for c in range(c0, c1 + 1)
        if not all(_is_formula(value(r, c)) for r in rows if value(r, c) is not None)
        and any(value(r, c) is not None for r in rows)
    ]
    rows = [r for r in rows if not any(_is_formula(value(r, c)) for c in cols)]
    if len(rows) < 2 or not cols:
        return None
    names = []
    for c in cols:
        labels = [str(value(r, c)) for r in header_rows if value(r, c) is not None]
        names.append(labels[-1] if labels else get_column_letter(c))
    return header_rows, rows, cols, names


# Workbook
# ---


def _pivot_areas(wb):
    areas = {}
    for ws in wb.worksheets:
        for p in ws._pivots:
            c0, r0, c1, r1 = range_boundaries(p.location.ref)
            areas.setdefault(ws.title, set()).update(_cells(r0, c0, r1, c1))
    return areas


def synthesize_workbook(
    src: str | PathLike[str], dst: str | PathLike[str], seed: int, engine: str, roughness: str, synthesize_table
) -> dict:
    """Write a synthetic copy of workbook src to dst. Returns a summary per sheet."""
    wb = openpyxl.load_workbook(src)
    pivot_areas = _pivot_areas(wb)
    blocks = [(ws, box) for ws in wb.worksheets for box in find_blocks(ws, pivot_areas.get(ws.title, set()))]
    # one child seed per block, so a change in one table does not change the others
    block_seeds = [int(s.generate_state(1)[0]) for s in np.random.SeedSequence(seed).spawn(len(blocks))]
    sheets: dict[str, dict[str, Any]] = {ws.title: {"tables": [], "kept": 0} for ws in wb.worksheets}
    for (ws, box), block_seed in zip(blocks, block_seeds, strict=True):
        parts = split_block(ws, box)
        ref = f"{get_column_letter(box[1])}{box[0]}:{get_column_letter(box[3])}{box[2]}"
        if parts is None:
            sheets[ws.title]["kept"] += 1
            continue
        header_rows, rows, cols, names = parts
        original = [[ws.cell(r, c).value for c in cols] for r in rows]
        body = pd.DataFrame(original).map(cell_text)
        syn, summary = synthesize_table(body, block_seed, engine, roughness, typed=True, names=names)
        # text -> original typed value, so categories such as TRUE or 1.5 keep their cell type
        typed: dict[str | None, object] = {}
        for row in original:
            for v in row:
                typed.setdefault(cell_text(v), v)
        for j, c in enumerate(cols):
            if summary["column_kinds"][j] in ("identifier", "constant", "empty"):
                continue
            for i, r in enumerate(rows):
                v = syn.iat[i, j]
                if v is None or (isinstance(v, float) and np.isnan(v)):
                    ws.cell(r, c).value = None
                else:
                    ws.cell(r, c).value = typed.get(v, v) if isinstance(v, str) else v
        summary["range"] = ref
        summary["header_rows"] = len(header_rows)
        sheets[ws.title]["tables"].append(summary)
    for ws in wb.worksheets:
        for p in ws._pivots:
            p.cache.refreshOnLoad = True
            p.cache.refreshedBy = None
            for r, c in pivot_areas.get(ws.title, set()):
                ws.cell(r, c).value = None  # Excel redraws the pivot from the rebuilt cache on open
    wb.properties.creator = None
    wb.properties.lastModifiedBy = None
    wb.calculation.fullCalcOnLoad = True
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(dst)), suffix=".xlsx")
    os.close(fd)
    try:
        wb.save(tmp)
        rebuild_caches(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    verify(dst)
    return sheets
