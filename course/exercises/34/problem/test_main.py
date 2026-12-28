"""Tests for step 3.3. They read the invented lines, shipments and pallets beside main.py, and frames written in
code."""

import polars as pl
import pytest

import main
from main import join_lines, load_lines, load_pallets, load_shipments, relationship, totals

LINES, SHIPMENTS, PALLETS = load_lines(), load_shipments(), load_pallets()


def keys(*values: str | None) -> pl.DataFrame:
    return pl.DataFrame({"ref_key": list(values)}, schema={"ref_key": pl.String})


def lines(*refs: str | None, minor: int = 100) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "invoice_no": [f"INV-{n}" for n in range(len(refs))],
            "consignment_ref": [ref or "?" for ref in refs],
            "ref_key": list(refs),
            "minor": [minor] * len(refs),
            "currency": ["GBP"] * len(refs),
        },
        schema={
            "invoice_no": pl.String,
            "consignment_ref": pl.String,
            "ref_key": pl.String,
            "minor": pl.Int64,
            "currency": pl.String,
        },
    )


def shipments(*refs: str) -> pl.DataFrame:
    return pl.DataFrame({"consignment_ref": list(refs), "ref_key": list(refs), "customer": ["acme-c"] * len(refs)})


# relationship


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        (("A", "B"), ("A", "B"), "one to one"),
        (("A", "A", "B"), ("A", "B"), "many to one"),
        (("A", "B"), ("A", "A"), "one to many"),
        (("A", "A"), ("A", "A", "B"), "many to many"),
    ],
)
def test_relationship_counts_the_rows_per_key_on_each_side(left, right, expected):
    assert relationship(keys(*left), keys(*right), "ref_key") == expected


def test_a_key_that_repeats_on_one_side_only_is_still_many_there():
    # B repeats on the right only; A is one on each side.
    assert relationship(keys("A", "B"), keys("A", "B", "B"), "ref_key") == "one to many"


def test_missing_keys_are_not_counted():
    assert relationship(keys("A", None, None), keys("A", None, None), "ref_key") == "one to one"


def test_octobers_lines_are_many_to_one_against_shipments_and_many_to_many_against_pallets():
    assert relationship(LINES, SHIPMENTS, "ref_key") == "many to one"
    assert relationship(LINES, PALLETS, "ref_key") == "many to many"


# join_lines: October


def test_a_join_that_would_count_a_charge_twice_is_refused():
    message = r"4 rows of the other side share a key \(ACM-104233, ACM-104237\): joining would count"
    with pytest.raises(ValueError, match=message):
        join_lines(LINES, PALLETS)


def test_eleven_of_octobers_lines_match_a_shipment():
    joined = join_lines(LINES, SHIPMENTS)
    assert joined.matched.height == 11
    assert joined.matched.get_column("ref_key").to_list() == [
        "ACM-104231",
        "ACM-104231",
        "ACM-104232",
        "ACM-104233",
        "ACM-104233",
        "ACM-104234",
        "ACM-104235",
        "ACM-104235",
        "ACM-104236",
        "ACM-104237",
        "ACM-104236",
    ]
    # The shipment's reference as written is left out: the line's own is the one the carrier sent.
    assert joined.matched.columns == [*LINES.columns, "customer", "weight_kg", "delivered_on"]


def test_a_matched_line_keeps_its_reference_as_written():
    matched = join_lines(LINES, SHIPMENTS).matched
    row = matched.filter(pl.col("invoice_no") == "INV-7002", pl.col("line_no") == 3).row(0, named=True)
    assert (row["consignment_ref"], row["ref_key"], row["weight_kg"]) == ("104234", "ACM-104234", 610)


def test_the_two_lines_that_match_nothing_are_kept():
    unmatched = join_lines(LINES, SHIPMENTS).unmatched
    assert unmatched.columns == LINES.columns
    assert unmatched.select("invoice_no", "line_no", "consignment_ref").rows() == [
        ("INV-7003", 3, "ACM-104299"),
        ("INV-7004", 1, "ACM-1O4236"),
    ]


def test_pence_are_written_per_currency():
    assert main.pence({"EUR": 5, "GBP": 7}) == "EUR 5, GBP 7"
    assert main.pence({}) == "none"


def test_the_money_is_the_same_after_the_join():
    joined = join_lines(LINES, SHIPMENTS)
    assert totals(LINES) == {"EUR": 69760, "GBP": 362713}
    assert totals(joined.matched) == {"EUR": 69760, "GBP": 278213}
    assert totals(joined.unmatched) == {"GBP": 84500}


# join_lines: the rules


def test_a_line_whose_key_is_missing_is_unmatched_even_if_a_shipment_has_no_key():
    other = pl.DataFrame(
        {"consignment_ref": ["?", "A"], "ref_key": [None, "A"]},
        schema={"consignment_ref": pl.String, "ref_key": pl.String},
    )
    joined = join_lines(lines(None, "A"), other)
    assert joined.matched.get_column("ref_key").to_list() == ["A"]
    assert joined.unmatched.get_column("ref_key").to_list() == [None]


def test_a_one_to_one_join_is_allowed():
    joined = join_lines(lines("A", "B"), shipments("A", "B"))
    assert joined.matched.height == 2 and joined.unmatched.height == 0


def test_lines_come_out_in_their_own_order():
    joined = join_lines(lines("C", "X", "A", "Y", "B"), shipments("A", "B", "C"))
    assert joined.matched.get_column("ref_key").to_list() == ["C", "A", "B"]
    assert joined.unmatched.get_column("ref_key").to_list() == ["X", "Y"]


def test_one_repeated_shipment_is_enough_to_refuse():
    with pytest.raises(ValueError, match=r"2 rows of the other side share a key \(B\)"):
        join_lines(lines("A"), shipments("A", "B", "B"))


def test_the_money_check_stops_a_join_even_if_the_relationship_check_is_wrong(monkeypatch):
    monkeypatch.setattr(main, "relationship", lambda left, right, on: "many to one")
    message = "the join changed the lines: rows 1 before, 2 after; pence GBP 100 before, GBP 200 after"
    with pytest.raises(ValueError, match=message):
        join_lines(lines("A"), shipments("A", "A"))
