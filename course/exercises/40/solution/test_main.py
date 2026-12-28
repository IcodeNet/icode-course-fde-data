"""Tests for step 4.1. They read the invented files beside main.py, and ask Polars the same questions to compare."""

import csv
from pathlib import Path

import duckdb
import polars as pl

from main import HERE, connect, fingerprint, matched_totals, to_parquet, unmatched

NORTHERN = HERE / "northern-2026-10.csv"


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
    types = {name: kind for name, kind, *_ in duckdb.sql(f"DESCRIBE SELECT * FROM '{target.as_posix()}'").fetchall()}
    assert set(types.values()) == {"VARCHAR"}
    with NORTHERN.open(encoding="utf-8", newline="") as file:
        written = [tuple(value or None for value in row.values()) for row in csv.DictReader(file)]
    assert duckdb.sql(f"SELECT * FROM '{target.as_posix()}'").fetchall() == written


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


def test_a_changed_csv_is_a_new_parquet_file(tmp_path: Path):
    changed = tmp_path / "northern.csv"
    changed.write_bytes(NORTHERN.read_bytes().replace(b"412.50", b"412.51"))
    first, second = to_parquet(NORTHERN, tmp_path / "out"), to_parquet(changed, tmp_path / "out")
    assert first != second and first.exists() and second.exists()
