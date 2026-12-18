import datetime as dt
import zipfile
from pathlib import Path

import numpy as np
import openpyxl
import pytest
from openpyxl.chart import BarChart, Reference
from openpyxl.comments import Comment

from datadecoy import synthesize_file
from datadecoy.core import sha256
from datadecoy.xlsx import find_blocks, split_block

PIVOT_WORKBOOK = Path(__file__).parent / "data" / "pivot_workbook.xlsx"  # artificial data, pivot made in Excel
EXCEL_MADE = Path(__file__).parent / "data" / "excel_made.xlsx"  # artificial data; chart and pivot made in Excel


@pytest.fixture
def report(tmp_path):
    """A report-style workbook: title, merged two-row header, formula row, side table, note, hidden sheet."""
    rng = np.random.default_rng(1)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Report"
    ws["A1"] = "Summary (artificial)"
    ws.merge_cells("B3:C3")
    ws["B3"] = "Measurements"
    for j, h in enumerate(["Run", "Viability", "Titer", "Date", "Grade"], start=1):
        ws.cell(4, j, h)
    for i in range(40):
        ws.cell(5 + i, 1, f"R{i:03d}")
        ws.cell(5 + i, 2, round(float(85 + 4 * rng.standard_normal()), 1))
        ws.cell(5 + i, 3, int(round(float(np.exp(10 + 0.3 * rng.standard_normal())), -2)))
        ws.cell(5 + i, 4, dt.datetime(2025, 1, 1) + dt.timedelta(days=int(rng.integers(0, 300))))
        ws.cell(5 + i, 4).number_format = "dd-mmm-yyyy"
        ws.cell(5 + i, 5, ["A", "B", "C"][int(rng.integers(0, 3))])
    ws["A45"] = "Mean"
    ws["B45"] = "=AVERAGE(B5:B44)"
    ws["C45"] = "=AVERAGE(C5:C44)"
    ws["B5"].comment = Comment("checked", "tester")
    ws["H4"], ws["I4"] = "Site", "Runs"
    for k, s in enumerate(["North", "South", "East"]):
        ws.cell(5 + k, 8, s)
        ws.cell(5 + k, 9, int(rng.integers(10, 30)))
    ws["A48"] = "Note: values below 70 need review."
    chart = BarChart()
    chart.add_data(Reference(ws, min_col=2, min_row=4, max_row=44), titles_from_data=True)
    ws.add_chart(chart, "K2")
    hidden = wb.create_sheet("Codes")
    hidden.sheet_state = "hidden"
    hidden.append(["Code", "Meaning"])
    hidden.append(["P", "Pass"])
    hidden.append(["F", "Fail"])
    wb.properties.creator = "Real Person"
    wb.properties.lastModifiedBy = "Real Person"
    path = tmp_path / "report.xlsx"
    wb.save(path)
    return path


def test_block_detection(report):
    ws = openpyxl.load_workbook(report)["Report"]
    blocks = find_blocks(ws, set())
    assert (1, 1, 1, 1) in blocks
    assert (48, 1, 48, 1) in blocks
    main = next(b for b in blocks if b[0] == 3 and b[1] == 1)
    header_rows, rows, cols, names = split_block(ws, main)
    assert header_rows == [3, 4]
    assert rows[0] == 5
    assert rows[-1] == 44
    assert names[:3] == ["Run", "Viability", "Titer"]
    assert split_block(ws, (1, 1, 1, 1)) is None


def test_report_workbook_cloned_and_replaced(report, tmp_path):
    out = tmp_path / "out.xlsx"
    before = sha256(report)
    synthesize_file(report, out, seed=2)
    assert sha256(report) == before
    a, b = openpyxl.load_workbook(report), openpyxl.load_workbook(out)
    assert a.sheetnames == b.sheetnames
    assert b["Codes"].sheet_state == "hidden"
    ra, rb = a["Report"], b["Report"]
    assert set(map(str, ra.merged_cells.ranges)) == set(map(str, rb.merged_cells.ranges))
    for coord in ["A1", "B3", "A4", "B4", "A45", "B45", "C45", "A48", "H4", "H5", "H6", "H7"]:
        assert ra[coord].value == rb[coord].value, coord  # titles, headers, formulas, notes, labels unchanged
    assert [rb.cell(r, 1).value for r in range(5, 45)] == [ra.cell(r, 1).value for r in range(5, 45)]
    real = [ra.cell(r, 2).value for r in range(5, 45)]
    syn = [rb.cell(r, 2).value for r in range(5, 45)]
    assert syn != real
    assert min(real) <= min(syn)
    assert max(syn) <= max(real)
    assert all(round(v, 1) == v for v in syn)
    assert all(isinstance(rb.cell(r, 4).value, dt.datetime) for r in range(5, 45))
    assert rb["D5"].number_format == "dd-mmm-yyyy"
    assert all(rb.cell(r, 3).value % 100 == 0 for r in range(5, 45))
    assert {rb.cell(r, 5).value for r in range(5, 45)} <= {"A", "B", "C"}
    assert rb["B5"].comment is not None
    assert [[c.value for c in row] for row in b["Codes"].iter_rows()] == [
        ["Code", "Meaning"],
        ["P", "Pass"],
        ["F", "Fail"],
    ]
    assert b.properties.lastModifiedBy is None
    assert b.properties.creator in (None, "openpyxl")
    with zipfile.ZipFile(out) as z:
        charts = [n for n in z.namelist() if n.startswith("xl/charts/chart")]
        assert charts
        assert not any(b"numCache" in z.read(n) for n in charts)


def test_workbook_seed_reproducible(report, tmp_path):
    synthesize_file(report, tmp_path / "a.xlsx", seed=7)
    synthesize_file(report, tmp_path / "b.xlsx", seed=7)
    va = [[c.value for c in r] for r in openpyxl.load_workbook(tmp_path / "a.xlsx")["Report"].iter_rows()]
    vb = [[c.value for c in r] for r in openpyxl.load_workbook(tmp_path / "b.xlsx")["Report"].iter_rows()]
    assert va == vb


def test_pivot_cache_rebuilt_from_synthetic_data(tmp_path):
    out = tmp_path / "pivot.xlsx"
    synthesize_file(PIVOT_WORKBOOK, out, seed=4)  # verify() inside checks cache records against the sheet
    wb = openpyxl.load_workbook(out)
    pivots = [p for ws in wb.worksheets for p in ws._pivots]
    assert pivots
    assert all(p.cache.refreshOnLoad for p in pivots)
    source = pivots[0].cache.cacheSource.worksheetSource
    raw = wb[source.sheet]
    titers = {raw.cell(r, 5).value for r in range(2, 40)}
    with zipfile.ZipFile(out) as z:
        records = z.read("xl/pivotCache/pivotCacheRecords1.xml").decode()
    assert all(f'v="{t}"' in records for t in titers)


def test_excel_made_chart_and_pivot(tmp_path):
    with zipfile.ZipFile(EXCEL_MADE) as z:
        assert b"numCache" in z.read("xl/charts/chart1.xml")  # the fixture really carries a chart data copy
    out = tmp_path / "out.xlsx"
    synthesize_file(EXCEL_MADE, out, seed=5)
    with zipfile.ZipFile(out) as z:
        chart = z.read("xl/charts/chart1.xml")
        definition = z.read("xl/pivotCache/pivotCacheDefinition1.xml")
        core = z.read("docProps/core.xml")
    assert b"numCache" not in chart
    assert b"<c:f>Raw!$D$2:$D$25</c:f>" in chart
    assert b"refreshedBy" not in definition
    assert b'refreshOnLoad="1"' in definition
    assert b"tester" not in core
