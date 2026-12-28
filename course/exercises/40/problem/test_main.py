"""Tests for step 4.1. They read the invented files beside main.py, and ask Polars the same questions to compare."""

import csv
import os
import shutil
from pathlib import Path

import duckdb
import polars as pl
import pytest

from main import HERE, connect, fingerprint, matched_totals, sql_path, to_parquet, unmatched

NORTHERN = HERE / "northern-2026-10.csv"
LINE_HEADER = "carrier,invoice_no,line_no,consignment_ref,ref_key,charge,amount,currency\n"


def polars_lines() -> pl.DataFrame:
    lines = pl.read_csv(HERE / "lines.csv", infer_schema=False, null_values=[""])
    pence = pl.col("amount").str.replace_all(",", "").cast(pl.Decimal(12, 2)) * 100
    return lines.with_columns(pl.col("line_no").cast(pl.Int64), minor=pence.cast(pl.Int64))


def polars_shipments() -> pl.DataFrame:
    return pl.read_csv(HERE / "shipments.csv", infer_schema=False).rename({"consignment_ref": "ref_key"})


# unmatched


def test_two_lines_match_no_shipment():
    assert unmatched(connect()) == [
        ("Acme Haulage", "INV-7003", 3, "ACM-104299"),
        ("Acme Haulage", "INV-7004", 1, "ACM-1O4236"),
    ]


def test_the_line_with_no_key_is_unmatched():
    # ACM-1O4236 has no key (NULL). A comparison with NULL is never true, so it must be asked with IS NULL.
    assert ("Acme Haulage", "INV-7004", 1, "ACM-1O4236") in unmatched(connect())


def test_sql_and_polars_find_the_same_unmatched_lines():
    anti = polars_lines().join(polars_shipments(), on="ref_key", how="anti").sort("invoice_no", "line_no")
    expected = anti.select("carrier", "invoice_no", "line_no", "consignment_ref").rows()
    assert unmatched(connect()) == expected


def test_the_unmatched_lines_come_back_in_invoice_and_line_order_whatever_the_files_order(tmp_path: Path):
    lines = tmp_path / "lines.csv"
    lines.write_text(
        LINE_HEADER
        + "Acme Haulage,INV-9,2,ACM-9,ACM-9,delivery,1.00,GBP\n"
        + "Acme Haulage,INV-9,1,ACM-8,ACM-8,delivery,1.00,GBP\n"
        + "Acme Haulage,INV-1,1,ACM-7,ACM-7,delivery,1.00,GBP\n",
        encoding="utf-8",
    )
    assert unmatched(connect(lines=lines)) == [
        ("Acme Haulage", "INV-1", 1, "ACM-7"),
        ("Acme Haulage", "INV-9", 1, "ACM-8"),
        ("Acme Haulage", "INV-9", 2, "ACM-9"),
    ]


def test_files_in_a_folder_with_an_apostrophe_in_its_name_are_read(tmp_path: Path):
    # The path goes into the SQL as text in single quotes: the apostrophe in O'Brien is doubled, so it does not end it.
    folder = tmp_path / "O'Brien"
    folder.mkdir()
    for name in ("lines.csv", "shipments.csv"):
        shutil.copyfile(HERE / name, folder / name)
    con = connect(lines=folder / "lines.csv", shipments=folder / "shipments.csv")
    assert matched_totals(con) == {"EUR": 69760, "GBP": 278213}
    assert len(unmatched(con)) == 2


def test_an_amount_with_a_third_decimal_place_is_refused_not_rounded(tmp_path: Path):
    # DECIMAL(12, 2) would round 41.255 to 41.26 without a word; step 2.1 refuses it, and so does the given view.
    lines = tmp_path / "lines.csv"
    lines.write_text(LINE_HEADER + "Acme Haulage,INV-1,1,ACM-104231,ACM-104231,delivery,41.255,GBP\n", encoding="utf-8")
    with pytest.raises(duckdb.InvalidInputException, match="41.255"):
        matched_totals(connect(lines=lines))


@pytest.mark.parametrize("amount", ["4,35", "1,04.50"])
def test_an_amount_whose_commas_are_not_between_groups_of_three_digits_is_refused(tmp_path: Path, amount: str):
    # Step 2.1 refuses both. 4,35 is a decimal comma (four euros thirty-five): with the commas removed first, it would
    # be read as 435.00, a hundred times too much.
    lines = tmp_path / "lines.csv"
    lines.write_text(
        LINE_HEADER + f'Acme Euro Transport,INV-1,1,ACM-104231,ACM-104231,delivery,"{amount}",EUR\n', encoding="utf-8"
    )
    with pytest.raises(duckdb.InvalidInputException, match=f"the amount {amount} is not an amount"):
        matched_totals(connect(lines=lines))


def test_an_amount_with_commas_between_groups_of_three_digits_is_read(tmp_path: Path):
    lines = tmp_path / "lines.csv"
    lines.write_text(
        LINE_HEADER + 'Acme Haulage,INV-1,1,ACM-104231,ACM-104231,delivery,"1,204.50",GBP\n', encoding="utf-8"
    )
    assert matched_totals(connect(lines=lines)) == {"GBP": 120450}


def test_a_line_matches_when_every_shipment_is_there(tmp_path: Path):
    lines = tmp_path / "lines.csv"
    lines.write_text(
        "carrier,invoice_no,line_no,consignment_ref,ref_key,charge,amount,currency\n"
        "Acme Haulage,INV-1,1,acm 104231,ACM-104231,delivery,1.00,GBP\n",
        encoding="utf-8",
    )
    assert unmatched(connect(lines=lines)) == []


# matched_totals


def test_the_matched_lines_add_up_per_currency():
    assert matched_totals(connect()) == {"EUR": 69760, "GBP": 278213}


def test_sql_and_polars_add_up_the_matched_lines_the_same():
    joined = polars_lines().join(polars_shipments(), on="ref_key", how="inner")
    sums = joined.group_by("currency").agg(pl.col("minor").sum()).sort("currency")
    assert matched_totals(connect()) == dict(sums.rows())


def test_a_credit_note_is_added_with_its_sign():
    # CN-7101 gives back £45.00 on ACM-104236, which is matched: GBP includes -4500.
    con = connect()
    without = con.execute(
        "SELECT SUM(minor) FROM lines l JOIN shipments s ON l.ref_key = s.consignment_ref "
        "WHERE l.currency = 'GBP' AND l.invoice_no <> 'CN-7101'"
    ).fetchone()
    assert without is not None and matched_totals(con)["GBP"] == without[0] - 4500


# to_parquet


def test_the_parquet_file_is_named_by_the_csvs_fingerprint(tmp_path: Path):
    target = to_parquet(NORTHERN, tmp_path)
    assert target == tmp_path / (fingerprint(NORTHERN.read_bytes()).removeprefix("sha256:") + ".parquet")
    assert target.exists()


def test_every_column_is_text_and_every_value_is_what_the_csv_holds(tmp_path: Path):
    target = to_parquet(NORTHERN, tmp_path)
    types = {name: kind for name, kind, *_ in duckdb.sql(f"DESCRIBE SELECT * FROM {sql_path(target)}").fetchall()}
    assert set(types.values()) == {"VARCHAR"}
    with NORTHERN.open(encoding="utf-8", newline="") as file:
        written = [tuple(value or None for value in row.values()) for row in csv.DictReader(file)]
    assert duckdb.sql(f"SELECT * FROM {sql_path(target)}").fetchall() == written


def test_leading_zeros_and_odd_values_survive(tmp_path: Path):
    rows = pl.read_parquet(to_parquet(NORTHERN, tmp_path))
    assert rows["invoice_no"][0] == "0007012" and rows["account_no"][0] == "000731"
    assert rows["consignment_ref"][0] == "104240"
    assert rows["weight_kg"].to_list()[6] == "1.5e3"
    assert rows["amount"].to_list()[2] == "1,204.50"


def test_the_same_csv_is_written_only_once(tmp_path: Path):
    target = to_parquet(NORTHERN, tmp_path)
    target.write_bytes(b"already written")
    assert to_parquet(NORTHERN, tmp_path) == target
    assert target.read_bytes() == b"already written"


def test_a_csv_in_a_folder_with_an_apostrophe_in_its_name_is_written(tmp_path: Path):
    source = tmp_path / "O'Brien" / "northern.csv"
    source.parent.mkdir()
    shutil.copyfile(NORTHERN, source)
    target = to_parquet(source, tmp_path / "it's here")
    assert pl.read_parquet(target).height == 7


def crash(*args: object, **kwargs: object) -> None:
    """A stand-in for `os.replace` and `os.rename` (which `Path.replace` and `Path.rename` call): the computer stops
    just before the rename, after the Parquet file is written under its temporary name."""
    raise OSError("the computer stopped before the rename")


def test_a_crash_before_the_rename_leaves_no_file_under_the_final_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # However the COPY is run (a connection, duckdb.sql, duckdb.execute), a crash-safe to_parquet writes under a
    # temporary name and renames last, so a crash before the rename leaves nothing under the final name.
    folder = tmp_path / "out"
    monkeypatch.setattr(os, "replace", crash)
    monkeypatch.setattr(os, "rename", crash)
    with pytest.raises(OSError, match="stopped before the rename"):
        to_parquet(NORTHERN, folder)
    target = folder / (fingerprint(NORTHERN.read_bytes()).removeprefix("sha256:") + ".parquet")
    assert not target.exists()
    # The next call does not take a part-written file as "already written": it writes the whole file.
    monkeypatch.undo()
    assert to_parquet(NORTHERN, folder) == target
    assert pl.read_parquet(target).height == 7


def test_a_write_that_finishes_leaves_only_the_parquet_file(tmp_path: Path):
    target = to_parquet(NORTHERN, tmp_path / "out")
    assert [path.name for path in (tmp_path / "out").iterdir()] == [target.name]


def test_a_changed_csv_is_a_new_parquet_file(tmp_path: Path):
    changed = tmp_path / "northern.csv"
    changed.write_bytes(NORTHERN.read_bytes().replace(b"412.50", b"412.51"))
    first, second = to_parquet(NORTHERN, tmp_path / "out"), to_parquet(changed, tmp_path / "out")
    assert first != second and first.exists() and second.exists()
