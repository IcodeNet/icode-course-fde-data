"""Tests for step 6.1. They read the invented invoice file, shipments and rate card beside main.py, and frames written
in code."""

import polars as pl
import pytest

from main import LINEAGE_COLUMNS, Lineage, load_lines, load_rule, load_shipments, priced, trace, with_lineage

RULE = load_rule()


# with_lineage


def test_lineage_names_the_file_the_row_and_the_contract():
    frame = with_lineage(pl.DataFrame({"x": ["a", "b", "c"]}), "line", "f.csv", "c v1")
    assert frame.rows() == [("a", "f.csv", 1, "c v1"), ("b", "f.csv", 2, "c v1"), ("c", "f.csv", 3, "c v1")]
    assert frame.columns == ["x", "line_file", "line_row", "line_contract"]


def test_each_side_keeps_its_own_lineage_columns():
    frame = with_lineage(pl.DataFrame({"x": ["a"]}), "shipment", "s.csv", "shipments v2")
    assert frame.columns == ["x", "shipment_file", "shipment_row", "shipment_contract"]


def test_an_empty_frame_gets_its_lineage_columns_too():
    assert with_lineage(pl.DataFrame({"x": []}, schema={"x": pl.String}), "line", "f.csv", "v1").height == 0


def test_the_lines_rows_match_the_file():
    lines = load_lines()
    assert lines.get_column("line_row").to_list() == list(range(1, 12))
    [row] = lines.filter(pl.col("line_row") == 4).rows(named=True)
    assert (row["invoice_no"], row["line_no"], row["amount"]) == ("INV-7002", 1, "1,204.50")


# priced


def test_four_delivery_lines_in_pounds_are_priced_and_one_is_100_pounds_over():
    result = priced(load_lines(), load_shipments(), RULE)
    assert result.select("invoice_no", "line_no", "billed_minor", "agreed_minor", "difference_minor").rows() == [
        ("INV-7001", 1, 41250, 41250, 0),
        ("INV-7001", 3, 38800, 38800, 0),
        ("INV-7002", 1, 120450, 110450, 10000),
        ("INV-7002", 3, 29500, 29500, 0),
    ]


def test_every_priced_line_keeps_the_lineage_of_both_sides_through_the_join():
    result = priced(load_lines(), load_shipments(), RULE)
    for name in [*LINEAGE_COLUMNS, "rule_version"]:
        assert name in result.columns
        assert result.get_column(name).null_count() == 0
    assert result.select("line_row", "shipment_row").rows() == [(1, 1), (3, 2), (4, 3), (6, 4)]


def test_the_rule_version_is_the_version_of_the_rule_that_priced_the_line():
    changed = RULE.model_copy(update={"version": "2026-10-b"})
    first = priced(load_lines(), load_shipments(), RULE)
    second = priced(load_lines(), load_shipments(), changed)
    assert set(first.get_column("rule_version")) == {"2026-10"}
    assert set(second.get_column("rule_version")) == {"2026-10-b"}


def test_a_changed_tier_price_changes_the_difference_and_says_which_rule():
    tiers = [
        tier.model_copy(update={"price": tier.price + 10}) if tier.over_kg == 2000 else tier for tier in RULE.tiers
    ]
    changed = RULE.model_copy(update={"version": "2026-10-b", "tiers": tiers})
    lineage = trace(priced(load_lines(), load_shipments(), changed), "INV-7002", 1)
    assert (lineage.difference_minor, lineage.rule_version) == (9000, "2026-10-b")


def test_a_shipment_row_is_the_shipments_own_row_not_the_lines():
    shipments = load_shipments().reverse()
    shipments = with_lineage(shipments.drop(LINEAGE_COLUMNS[3:]), "shipment", "reversed.csv", "shipments v2")
    lineage = trace(priced(load_lines(), shipments, RULE), "INV-7002", 1)
    # ACM-104233 is the third of seven shipments, so the fifth row of the reversed file.
    assert (lineage.shipment_file, lineage.shipment_row) == ("reversed.csv", 5)


def test_a_line_priced_twice_is_named_as_such():
    lines = load_lines()
    twice = priced(pl.concat([lines, lines.filter(pl.col("line_row") == 4)]), load_shipments(), RULE)
    with pytest.raises(LookupError, match="INV-7002 line 1 was priced 2 times"):
        trace(twice, "INV-7002", 1)


# trace


def test_the_overcharge_traces_back_to_its_row_its_shipment_and_its_rule():
    lineage = trace(priced(load_lines(), load_shipments(), RULE), "INV-7002", 1)
    assert lineage == Lineage(
        invoice_no="INV-7002",
        line_no=1,
        difference_minor=10000,
        line_file="acme-haulage-2026-10.csv",
        line_row=4,
        line_contract="haulage-invoices v1",
        shipment_file="shipments.csv",
        shipment_row=3,
        shipment_contract="shipments v2",
        rule_version="2026-10",
    )


@pytest.mark.parametrize(("invoice_no", "line_no"), [("INV-7003", 3), ("INV-7002", 2), ("INV-9999", 1)])
def test_a_line_that_was_not_priced_cannot_be_traced(invoice_no: str, line_no: int):
    with pytest.raises(LookupError, match=f"{invoice_no} line {line_no} was not priced"):
        trace(priced(load_lines(), load_shipments(), RULE), invoice_no, line_no)
