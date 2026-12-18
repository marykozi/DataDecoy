import os
import tempfile
from os import PathLike
from pathlib import Path

import pandas as pd

FORMATS = {".csv": "csv", ".tsv": "tsv", ".txt": "tsv", ".xlsx": "xlsx"}
MISSING_TOKENS = {"", "NA", "N/A", "NaN", "nan", "NULL", "null", "None", "#N/A"}


class DataDecoyError(Exception):
    pass


def file_format(path: str | PathLike[str]) -> str:
    fmt = FORMATS.get(Path(path).suffix.lower())
    if fmt is None:
        raise DataDecoyError(f"Unsupported file type: {Path(path).name}. Supported: {', '.join(FORMATS)}")
    return fmt


def read_table(path: str | PathLike[str]) -> tuple[list[str], pd.DataFrame]:
    """Read a CSV or TSV file as text cells. Returns (header, body); the first row is the header."""
    path = Path(path)
    fmt = file_format(path)
    if not path.is_file():
        raise DataDecoyError(f"Not a file: {path}")
    if path.stat().st_size == 0:
        raise DataDecoyError(f"Empty file: {path.name}")
    # read everything as text so decimals, leading zeros and missing-value markers survive as written
    raw = pd.read_csv(
        path,
        sep="," if fmt == "csv" else "\t",
        header=None,
        dtype=str,
        keep_default_na=False,
        na_filter=False,
        skip_blank_lines=False,
    )
    header = [str(h) for h in raw.iloc[0]]
    body = raw.iloc[1:].reset_index(drop=True)
    body.columns = range(body.shape[1])
    return header, body


def check_output_path(src: str | PathLike[str], dst: str | PathLike[str], overwrite: bool = False) -> Path:
    """Refuse to write onto the source, over an existing file unless asked, or in another format."""
    src, dst = Path(src).resolve(), Path(dst).resolve()
    if dst == src or (dst.exists() and src.exists() and os.path.samefile(src, dst)):
        raise DataDecoyError("Output path is the source file; DataDecoy never writes over its input")
    if dst.exists() and not overwrite:
        raise DataDecoyError(f"Output exists: {dst.name}. Choose another path or pass overwrite")
    if file_format(dst) != file_format(src):
        raise DataDecoyError("Output must have the same format as the input")
    return dst


def write_table(header: list[str], body: pd.DataFrame, dst: str | PathLike[str], fmt: str) -> None:
    """Write text cells to CSV or TSV."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    out = pd.DataFrame(body.to_numpy(), columns=header)
    # write to a temporary file in the same folder, then rename, so a failed run leaves no partial output
    fd, tmp = tempfile.mkstemp(dir=dst.parent, suffix=dst.suffix)
    os.close(fd)
    try:
        out.to_csv(tmp, sep="," if fmt == "csv" else "\t", index=False, na_rep="", lineterminator="\n")
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
