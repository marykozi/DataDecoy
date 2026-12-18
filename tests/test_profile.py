import numpy as np
import pandas as pd
import pytest

from datadecoy.profile import apply_rules, profile_column, to_engine


def cells(*values):
    return pd.Series(list(values), dtype=object)


def test_numeric_decimals_and_missing_token():
    col = profile_column(cells("1.50", "2.25", "NA", "3.10"))
    assert col.kind == "numeric"
    assert col.decimals == 2
    assert not col.integer
    assert col.missing_token == "NA"
    assert col.missing_rate == 0.25
    assert apply_rules(np.array([1.5, np.nan]), col) == ["1.50", "NA"]


def test_percent_suffix_and_range():
    col = profile_column(cells("10.5%", "99.0%", "50.2%"))
    assert col.kind == "numeric"
    assert col.percent
    assert apply_rules(np.array([120.0, 5.04]), col) == ["99.0%", "10.5%"]


def test_integer_step_keeps_reported_precision():
    col = profile_column(cells("1230000", "450000", "98000", "1500000", "77000"))
    assert col.integer
    assert col.step == 1000
    assert apply_rules(np.array([123456.7]), col) == ["123000"]


def test_scientific_notation():
    col = profile_column(cells("1.23E+05", "4.50E-03", "7.00E+00"))
    assert col.sci_digits == 2
    assert col.sci_char == "E"
    assert apply_rules(np.array([2.3456]), col) == ["2.35E+00"]


def test_discrete_and_continuous_integers():
    assert not profile_column(cells(*map(str, [0, 1, 2, 3, 1, 2]))).noise
    assert profile_column(cells(*map(str, range(100, 160)))).noise


def test_datetime_iso():
    col = profile_column(cells("2024-01-05", "2024-03-01", "2024-12-31"))
    assert col.kind == "datetime"
    out = apply_rules(to_engine(cells("2024-02-10"), col), col)
    assert out == ["2024-02-10"]


@pytest.mark.parametrize(
    ("values", "fmt", "ambiguous"),
    [
        (["31/01/2024", "15/03/2024", "02/12/2024"], "%d/%m/%Y", False),
        (["01/31/2024", "03/15/2024", "12/02/2024"], "%m/%d/%Y", False),
        (["01/02/2024", "03/04/2024", "05/06/2024"], "%d/%m/%Y", True),
        (["31.01.2024", "15.03.2024", "02.12.2024"], "%d.%m.%Y", False),
        (["31-Jan-2024", "15-Mar-2024", "02-Dec-2024"], "%d-%b-%Y", False),
        (["Jan 31, 2024", "Mar 15, 2024", "Dec 2, 2024"], "%b %d, %Y", False),
        (["20240131", "20240315", "20241202"], "%Y%m%d", False),
        (["2024-01-31 14:05", "2024-03-15 08:00", "2024-12-02 23:59"], "%Y-%m-%d %H:%M", False),
        (["14:05", "08:00", "23:59"], "%H:%M", False),
    ],
)
def test_date_formats(values, fmt, ambiguous):
    col = profile_column(cells(*values))
    assert col.kind == "datetime"
    assert col.date_format == fmt
    assert col.date_ambiguous == ambiguous
    back = apply_rules(to_engine(cells(values[0]), col), col)
    assert back == [values[0]]


def test_eight_digit_numbers_that_are_not_dates_stay_numeric():
    assert profile_column(cells("12345678", "99999999", "55555555")).kind == "numeric"


def test_leading_zero_codes_are_not_numbers():
    col = profile_column(cells("007", "012", "007", "013", "012"))
    assert col.kind == "categorical"
    assert "007" in col.categories


def test_thousands_separator():
    col = profile_column(cells("1,234", "12,500", "980", "2,000,000"))
    assert col.kind == "numeric"
    assert col.thousands
    assert apply_rules(np.array([1234567.0]), col) == ["1,234,567"]


def test_categorical_constant_identifier_empty():
    assert profile_column(cells("a", "b", "a", "c", "b")).kind == "categorical"
    assert profile_column(cells("x", "x", "NA")).kind == "constant"
    assert profile_column(cells(*[f"ID{i}" for i in range(6)])).kind == "identifier"
    assert profile_column(cells("NA", "", None)).kind == "empty"


def test_mixed_text_and_numbers_is_categorical():
    # censored values such as "<0.5" make the column text; synthesis then resamples observed values
    assert profile_column(cells("<0.5", "1.2", "3.4", "1.2", "<0.5")).kind == "categorical"


def test_negative_zero_is_not_printed():
    col = profile_column(cells("-1.0", "1.0", "0.5"))
    assert apply_rules(np.array([-0.01]), col) == ["0.0"]
