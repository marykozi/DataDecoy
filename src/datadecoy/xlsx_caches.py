"""Excel package parts that hold hidden copies of data: pivot caches and chart caches, plus output verification."""

import datetime as dt
import xml.etree.ElementTree as ET
import zipfile
from os import PathLike
from pathlib import PurePosixPath

import numpy as np
import openpyxl
from openpyxl.utils import get_column_letter, range_boundaries

from .io import DataDecoyError

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
CHART_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
ET.register_namespace("", NS)
ET.register_namespace("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships")


def q(tag):
    return f"{{{NS}}}{tag}"


def _child(el, path):
    found = el.find(path)
    if found is None:
        raise DataDecoyError(f"Unexpected Excel file structure: missing {path.split('}')[-1]}")
    return found


def _int(el, attr):
    value = el.get(attr)
    if value is None:
        raise DataDecoyError(f"Unexpected Excel file structure: missing attribute {attr}")
    return int(value)


# Pivot tables
# ---
# A pivot cache holds a full copy of the source rows and every distinct value. Excel accepts a rebuilt cache only
# if the shared items, pivot item lists, row/column items and location all agree (tested, DEVELOPMENT_LOG).


def _kind(v):
    if v is None:
        return "m"
    if isinstance(v, bool):
        return "b"
    if isinstance(v, (int, float, np.integer, np.floating)):
        return "n"
    if isinstance(v, (dt.datetime, dt.date)):
        return "d"
    return "s"


def _text(v):
    k = _kind(v)
    if k == "d":
        v = v if isinstance(v, dt.datetime) else dt.datetime.combine(v, dt.time())
        return v.strftime("%Y-%m-%dT%H:%M:%S")
    if k == "b":
        return "1" if v else "0"
    if k == "n":
        return str(int(v)) if float(v).is_integer() else repr(float(v))
    return "" if v is None else str(v)


def _key(v):
    return _kind(v), _text(v)


def _sort_key(v):
    k = _kind(v)
    return ("ndsbm".index(k), str(v).lower() if k == "s" else v if k in "nd" else 0)


def _shared_items(field, values):
    shared = _child(field, q("sharedItems"))
    listed = len(shared) > 0
    for child in list(shared):
        shared.remove(child)
    shared.attrib.clear()
    kinds = {_kind(v) for v in values}
    present = kinds - {"m"}
    nums = [v for v in values if _kind(v) == "n"]
    dates = [v for v in values if _kind(v) == "d"]
    if "s" not in present:
        shared.set("containsSemiMixedTypes", "0")
        shared.set("containsString", "0")
    if "m" in kinds:
        shared.set("containsBlank", "1")
    if len(present) > 1:
        shared.set("containsMixedTypes", "1")
    if nums:
        shared.set("containsNumber", "1")
        if all(float(v).is_integer() for v in nums):
            shared.set("containsInteger", "1")
        shared.set("minValue", _text(min(nums)))
        shared.set("maxValue", _text(max(nums)))
    if dates:
        if present == {"d"}:
            shared.set("containsNonDate", "0")
        shared.set("containsDate", "1")
        shared.set("minDate", _text(min(dates)))
        shared.set("maxDate", _text(max(dates)))
    unique = []
    if listed:
        seen = set()
        for v in values:
            if _key(v) not in seen:
                seen.add(_key(v))
                unique.append(v)
                item = ET.SubElement(shared, q(_kind(v)))
                if v is not None:
                    item.set("v", _text(v))
        shared.set("count", str(len(unique)))
    return listed, unique


def _records(columns, listed, uniques):
    index = [{_key(v): i for i, v in enumerate(u)} for u in uniques]
    root = ET.Element(q("pivotCacheRecords"), count=str(len(columns[0]) if columns else 0))
    for r in range(len(columns[0]) if columns else 0):
        rec = ET.SubElement(root, q("r"))
        for f, col in enumerate(columns):
            v = col[r]
            if listed[f]:
                ET.SubElement(rec, q("x"), v=str(index[f][_key(v)]))
            elif v is None:
                ET.SubElement(rec, q("m"))
            else:
                ET.SubElement(rec, q(_kind(v)), v=_text(v))
    return ET.tostring(root, xml_declaration=True, encoding="UTF-8")


def _axis_items(n_items, tag):
    items = ET.Element(q(tag), count=str(n_items + 1))
    for k in range(n_items):
        x = ET.SubElement(ET.SubElement(items, q("i")), q("x"))
        if k:
            x.set("v", str(k))
    ET.SubElement(ET.SubElement(items, q("i"), t="grand"), q("x"))
    return items


def _rebuild_table(table, uniques, listed):
    n_display = {}
    for f, pf in enumerate(_child(table, q("pivotFields"))):
        items = pf.find(q("items"))
        if items is None:
            continue
        if not listed[f]:
            raise DataDecoyError(f"Pivot table '{table.get('name')}': unsupported field layout")
        special = [it for it in items if it.get("t") not in (None, "data")]  # openpyxl writes t="data" on items
        for child in list(items):
            items.remove(child)
        order = sorted(range(len(uniques[f])), key=lambda k: _sort_key(uniques[f][k]))
        for k in order:
            ET.SubElement(items, q("item"), x=str(k))
        items.extend(special)
        items.set("count", str(len(items)))
        n_display[f] = len(order)
    shape = {}
    for axis, tag in (("rowFields", "rowItems"), ("colFields", "colItems")):
        fields = table.find(q(axis))
        old = table.find(q(tag))
        idx = [_int(e, "x") for e in fields] if fields is not None else []
        if len(idx) > 1 or (idx and idx[0] < 0):
            # TODO: nested row/column fields and several value fields need the full item tree
            raise DataDecoyError(
                f"Pivot table '{table.get('name')}': more than one field on the {axis[:3]} axis is not supported yet"
            )
        if idx:
            pos = list(table).index(old)
            table.remove(old)
            table.insert(pos, _axis_items(n_display[idx[0]], tag))
            shape[tag] = n_display[idx[0]] + 1
        else:
            shape[tag] = len(old) if old is not None else 1
    for page in table.iter(q("pageField")):
        if page.get("item") is not None and _int(page, "item") >= n_display.get(_int(page, "fld"), 0):
            del page.attrib["item"]
    location = _child(table, q("location"))
    c0, r0, _, _ = range_boundaries(location.get("ref"))
    rows = _int(location, "firstDataRow") + shape["rowItems"]
    cols = _int(location, "firstDataCol") + shape["colItems"]
    location.set("ref", f"{get_column_letter(c0)}{r0}:{get_column_letter(c0 + cols - 1)}{r0 + rows - 1}")


# Package parts and charts
# ---


def _rels(name):
    p = PurePosixPath(name)
    return str(p.parent / "_rels" / (p.name + ".rels"))


def _targets(parts, name, kind):
    rels = parts.get(_rels(name))
    if rels is None:
        return []
    base = PurePosixPath(name).parent
    out = []
    for rel in ET.fromstring(rels):
        if rel.get("Type").endswith("/" + kind):
            target = rel.get("Target")
            out.append(target.lstrip("/") if target.startswith("/") else str(base / target))
    return out


def _sheet_values(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    return wb, {ws.title: ws for ws in wb.worksheets}


def _range_columns(ws, ref):
    c0, r0, c1, r1 = range_boundaries(ref)
    header = [ws.cell(r0, c).value for c in range(c0, c1 + 1)]
    columns = [[ws.cell(r, c).value for r in range(r0 + 1, r1 + 1)] for c in range(c0, c1 + 1)]
    return header, columns


def rebuild_caches(tmp: str | PathLike[str], dst: str | PathLike[str]) -> None:
    with zipfile.ZipFile(tmp) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    wb, sheets = _sheet_values(tmp)
    for name in [n for n in parts if n.startswith("xl/pivotCache/pivotCacheDefinition") and n.endswith(".xml")]:
        definition = ET.fromstring(parts[name])
        source = definition.find(f"{q('cacheSource')}/{q('worksheetSource')}")
        if source is None or source.get("sheet") not in sheets:
            raise DataDecoyError("Pivot table with a source other than a worksheet range is not supported yet")
        header, columns = _range_columns(sheets[source.get("sheet")], source.get("ref"))
        fields = _child(definition, q("cacheFields"))
        if [f.get("name") for f in fields] != [str(h) for h in header]:
            raise DataDecoyError(f"Pivot cache fields do not match the header of {source.get('ref')}")
        listed, uniques = zip(*[_shared_items(f, col) for f, col in zip(fields, columns, strict=True)], strict=True)
        definition.set("recordCount", str(len(columns[0]) if columns else 0))
        definition.attrib.pop("refreshedBy", None)
        parts[name] = ET.tostring(definition, xml_declaration=True, encoding="UTF-8")
        for records in _targets(parts, name, "pivotCacheRecords"):
            parts[records] = _records(columns, listed, uniques)
        for tname in [n for n in parts if n.startswith("xl/pivotTables/pivotTable") and n.endswith(".xml")]:
            if name in _targets(parts, tname, "pivotCacheDefinition"):
                table = ET.fromstring(parts[tname])
                _rebuild_table(table, uniques, listed)
                parts[tname] = ET.tostring(table, xml_declaration=True, encoding="UTF-8")
    for name in [n for n in parts if n.startswith("xl/charts/chart") and n.endswith(".xml")]:
        # charts keep a copy of the plotted values; without it Excel recomputes them from the (synthetic) cells
        root = ET.fromstring(parts[name])
        for parent in root.iter():
            for child in list(parent):
                if child.tag in (f"{{{CHART_NS}}}numCache", f"{{{CHART_NS}}}strCache"):
                    parent.remove(child)
        parts[name] = ET.tostring(root, xml_declaration=True, encoding="UTF-8")
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in parts.items():
            z.writestr(n, data)


# Verification
# ---


def verify(path: str | PathLike[str]) -> None:
    """Check that hidden copies of data in the output agree with its cells."""
    with zipfile.ZipFile(path) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    _, sheets = _sheet_values(path)
    for name in [n for n in parts if n.startswith("xl/pivotCache/pivotCacheDefinition") and n.endswith(".xml")]:
        definition = ET.fromstring(parts[name])
        source = _child(definition, f"{q('cacheSource')}/{q('worksheetSource')}")
        _, columns = _range_columns(sheets[source.get("sheet")], source.get("ref"))
        shared = [
            [_key(item.get("v") if item.tag != q("m") else None) for item in _child(f, q("sharedItems"))]
            for f in _child(definition, q("cacheFields"))
        ]
        for records in _targets(parts, name, "pivotCacheRecords"):
            for r, rec in enumerate(ET.fromstring(parts[records])):
                for f, cell in enumerate(rec):
                    expected = _text(columns[f][r])
                    got = shared[f][_int(cell, "v")][1] if cell.tag == q("x") else (cell.get("v") or "")
                    if got != expected:
                        raise DataDecoyError(f"Verification failed: pivot cache {name} disagrees with the sheet")
    for name in [n for n in parts if n.startswith("xl/charts/")]:
        if b"numCache" in parts[name] or b"strCache" in parts[name]:
            raise DataDecoyError(f"Verification failed: chart cache left in {name}")
    core = parts.get("docProps/core.xml", b"")
    if b"<dc:creator>" in core and b"<dc:creator>openpyxl</dc:creator>" not in core:
        raise DataDecoyError("Verification failed: document author left in properties")
    if b"lastModifiedBy>" in core and b"lastModifiedBy></" not in core:
        raise DataDecoyError("Verification failed: 'last modified by' left in document properties")
    if b"absPath" in parts.get("xl/workbook.xml", b""):
        raise DataDecoyError("Verification failed: the source folder path is stored in the workbook")
