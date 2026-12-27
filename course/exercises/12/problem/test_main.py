"""Tests for step 1.2. They read the invented file beside main.py and small files written in a temporary folder."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from main import HERE, NORTHERN, CastFailure, Field, cast_by_contract, read_text_pandas, read_text_polars, typed_frame

FILE = HERE / "northern-2026-10.csv"


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "file.csv"
    path.write_text(text, encoding="utf-8")
    return path


# read_text_polars: every column as text, exactly as written.


def test_polars_reads_every_column_as_text():
    frame = read_text_polars(FILE)
    assert frame.columns == [field.name for field in NORTHERN]
    assert set(frame.schema.values()) == {pl.String()}


def test_polars_keeps_leading_zeros():
    frame = read_text_polars(FILE)
    assert frame["invoice_no"].to_list()[:3] == ["0007012", "0007012", "0007013"]
    assert frame["account_no"].to_list()[:3] == ["000731", "000731", "004417"]


def test_polars_keeps_values_that_look_like_numbers_as_written():
    frame = read_text_polars(FILE)
    assert frame["weight_kg"].to_list()[6] == "1.5e3"
    assert frame["amount"].to_list()[2] == "1,204.50"


def test_polars_keeps_na_as_text_and_an_empty_field_as_missing():
    frame = read_text_polars(FILE)
    assert frame["service"].to_list()[0] == "NA"
    assert frame["weight_kg"].to_list()[3] is None


def test_polars_reads_a_column_of_digits_only_as_text(tmp_path: Path):
    # Every value in the column is digits, so a reader that guesses would make it a number.
    frame = read_text_polars(write(tmp_path, "account_no\n000731\n004417\n"))
    assert frame["account_no"].to_list() == ["000731", "004417"]


# read_text_pandas: the same, in pandas.


def test_pandas_reads_every_column_as_text():
    frame = read_text_pandas(FILE)
    assert list(frame.columns) == [field.name for field in NORTHERN]
    assert frame["invoice_no"].tolist()[:3] == ["0007012", "0007012", "0007013"]
    assert frame["account_no"].tolist()[:3] == ["000731", "000731", "004417"]
    assert frame["weight_kg"].tolist()[6] == "1.5e3"


def test_pandas_keeps_na_as_text():
    assert read_text_pandas(FILE)["service"].tolist() == ["NA", "NA", "ND", "ND", "ST", "ST", "NA"]


@pytest.mark.parametrize("word", ["NA", "N/A", "null", "NULL", "None", "nan"])
def test_pandas_keeps_every_word_it_would_read_as_missing(tmp_path: Path, word: str):
    assert read_text_pandas(write(tmp_path, f"service,amount\n{word},1.00\n"))["service"].tolist() == [word]


def test_pandas_reads_an_empty_field_as_missing():
    assert read_text_pandas(FILE)["weight_kg"].isna().tolist() == [False, False, False, True, False, False, False]


def test_pandas_and_polars_read_the_same_values():
    pandas = read_text_pandas(FILE)
    # pandas writes a missing value as NaN; Polars as None. Compare them as None.
    records = pandas.astype(object).where(pandas.notna(), None).to_dict("records")
    assert records == read_text_polars(FILE).to_dicts()


# cast_by_contract: every value by its kind, and every failure kept with its reason.


def test_the_rows_that_fit_are_cast_to_their_kinds():
    first = cast_by_contract(read_text_polars(FILE), NORTHERN).rows[0]
    assert first == {
        "invoice_no": "0007012",
        "line_no": 1,
        "account_no": "000731",
        "service": "NA",
        "consignment_ref": "104240",
        "delivered_on": date(2026, 10, 2),
        "weight_kg": Decimal("820"),
        "amount": Decimal("412.50"),
    }


def test_an_amount_with_commas_between_thousands_is_read_exactly():
    assert cast_by_contract(read_text_polars(FILE), NORTHERN).rows[2]["amount"] == Decimal("1204.50")


def test_every_failure_is_kept_with_its_row_column_value_and_reason():
    assert cast_by_contract(read_text_polars(FILE), NORTHERN).failures == [
        CastFailure(row=5, column="delivered_on", value="31/10/2026", reason="not a date written YYYY-MM-DD"),
        CastFailure(row=6, column="amount", value="12O.00", reason="not an amount with two decimal places"),
        CastFailure(row=7, column="delivered_on", value="2026-09-31", reason="not a real date"),
        CastFailure(row=7, column="weight_kg", value="1.5e3", reason="not a weight written in digits"),
        CastFailure(row=7, column="amount", value="41.255", reason="not an amount with two decimal places"),
    ]


def test_a_value_that_fails_becomes_none_in_its_row_and_the_row_is_kept():
    rows = cast_by_contract(read_text_polars(FILE), NORTHERN).rows
    assert len(rows) == 7
    assert rows[5]["amount"] is None
    assert rows[5]["weight_kg"] == Decimal("640")
    assert rows[6]["weight_kg"] is None and rows[6]["amount"] is None and rows[6]["delivered_on"] is None
    assert rows[6]["invoice_no"] == "0007015"


def test_an_empty_value_is_missing_and_not_a_failure():
    cast = cast_by_contract(read_text_polars(FILE), NORTHERN)
    assert cast.rows[3]["weight_kg"] is None
    assert all(failure.row != 4 for failure in cast.failures)


def test_failures_come_in_the_order_of_the_rows_then_of_the_fields(tmp_path: Path):
    frame = read_text_polars(write(tmp_path, "b,a\nx,1\n2.5,y\n"))
    fields = [Field(name="a", kind="count"), Field(name="b", kind="money")]
    assert [(failure.row, failure.column) for failure in cast_by_contract(frame, fields).failures] == [
        (1, "b"),
        (2, "a"),
        (2, "b"),
    ]


def test_each_row_has_one_key_per_field_in_the_order_of_the_fields(tmp_path: Path):
    frame = read_text_polars(write(tmp_path, "b,a\n1.00,2\n"))
    fields = [Field(name="a", kind="count"), Field(name="b", kind="money")]
    assert list(cast_by_contract(frame, fields).rows[0].items()) == [("a", 2), ("b", Decimal("1.00"))]


@pytest.mark.parametrize("text", [" 820", "820 ", "8,20", "-1", "1e3", "1O"])
def test_a_count_accepts_digits_only(tmp_path: Path, text: str):
    frame = read_text_polars(write(tmp_path, f'line_no\n"{text}"\n'))
    [failure] = cast_by_contract(frame, [Field(name="line_no", kind="count")]).failures
    assert (failure.value, failure.reason) == (text, "not a whole number")


def test_a_ref_and_a_text_are_kept_exactly_as_written(tmp_path: Path):
    frame = read_text_polars(write(tmp_path, 'ref,note\n" 104240",001 \n'))
    rows = cast_by_contract(frame, [Field(name="ref", kind="ref"), Field(name="note", kind="text")]).rows
    assert rows == [{"ref": " 104240", "note": "001 "}]


def test_no_failures_on_a_file_that_fits(tmp_path: Path):
    frame = read_text_polars(write(tmp_path, "line_no,amount\n1,-3.10\n2,0.00\n"))
    fields = [Field(name="line_no", kind="count"), Field(name="amount", kind="money")]
    cast = cast_by_contract(frame, fields)
    assert cast.failures == []
    assert cast.rows == [{"line_no": 1, "amount": Decimal("-3.10")}, {"line_no": 2, "amount": Decimal("0.00")}]


def test_the_typed_table_has_each_kinds_type():
    frame = typed_frame(cast_by_contract(read_text_polars(FILE), NORTHERN), NORTHERN)
    assert frame.schema["invoice_no"] == pl.String()
    assert frame.schema["line_no"] == pl.Int64()
    assert frame.schema["amount"] == pl.Decimal(12, 2)
    assert frame.schema["delivered_on"] == pl.Date()
    assert frame["invoice_no"].to_list()[0] == "0007012"
