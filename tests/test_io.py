import pandas as pd
import pytest

from datadecoy import synthesize_file
from datadecoy.io import DataDecoyError, check_output_path, read_table, write_table


def test_csv_header_kept_exactly_including_duplicates(tmp_path):
    path = tmp_path / "dup.csv"
    path.write_text("x,x,,y\n1,2,3,4\n5,6,7,8\n")
    header, body = read_table(path)
    assert header == ["x", "x", "", "y"]
    assert body.shape == (2, 4)


def test_tsv_and_missing_tokens_stay_as_text(tmp_path):
    path = tmp_path / "t.tsv"
    path.write_text("a\tb\n1\tNA\n2\t\n")
    header, body = read_table(path)
    assert body.iloc[0, 1] == "NA"
    assert body.iloc[1, 1] == ""


def test_errors(tmp_path):
    with pytest.raises(DataDecoyError, match="Unsupported"):
        read_table(tmp_path / "data.json")
    empty = tmp_path / "empty.csv"
    empty.write_text("")
    with pytest.raises(DataDecoyError, match="Empty"):
        read_table(empty)
    with pytest.raises(DataDecoyError, match="Not a file"):
        read_table(tmp_path / "missing.csv")
    bad = tmp_path / "bad.xlsx"
    bad.write_text("not a workbook")
    with pytest.raises(DataDecoyError, match="Cannot process"):
        synthesize_file(bad, tmp_path / "out.xlsx", seed=1)


def test_output_path_guards(mixed_csv, tmp_path):
    with pytest.raises(DataDecoyError, match="source"):
        check_output_path(mixed_csv, mixed_csv, overwrite=True)
    existing = tmp_path / "exists.csv"
    existing.write_text("a\n1\n")
    with pytest.raises(DataDecoyError, match="exists"):
        check_output_path(mixed_csv, existing)
    with pytest.raises(DataDecoyError, match="same format"):
        check_output_path(mixed_csv, tmp_path / "out.xlsx")


def test_write_leaves_no_temp_files(tmp_path):
    write_table(["a", "b"], pd.DataFrame([["1", "2"]]), tmp_path / "o.csv", "csv")
    assert [p.name for p in tmp_path.iterdir()] == ["o.csv"]
    assert (tmp_path / "o.csv").read_text() == "a,b\n1,2\n"


def test_output_path_guard_follows_symlinks(mixed_csv, tmp_path):
    link = tmp_path / "alias.csv"
    try:
        link.symlink_to(mixed_csv)
    except OSError:
        pytest.skip("symlinks not available (Windows without developer mode)")
    with pytest.raises(DataDecoyError, match="source"):
        check_output_path(mixed_csv, link, overwrite=True)
