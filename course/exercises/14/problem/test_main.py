"""Tests for step 1.3. They read the invented file beside main.py and small tables written in code."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from main import HERE, NORTHERN, Contract, Field, Problem, load, quarantine_table, read_text, row_problems

NAME = "northern-2026-11.csv"
FILE = HERE / NAME
SMALL = Contract(
    id="small",
    version="v1",
    owner="Accounts lead, Acme Northern Freight",
    fields=[
        Field(name="invoice_no", kind="text"),
        Field(name="line_no", kind="count"),
        Field(name="service", kind="text", allowed=["NA", "ND", "ST"]),
        Field(name="note", kind="text", required=False),
    ],
    key=["invoice_no", "line_no"],
)


def frame(*rows: tuple[str | None, ...]) -> pl.DataFrame:
    """A small table read as text, with SMALL's columns."""
    columns = [field.name for field in SMALL.fields]
    return pl.DataFrame(
        [dict(zip(columns, row, strict=True)) for row in rows], schema=dict.fromkeys(columns, pl.String)
    )


def good(invoice: str = "0007101", line: str = "1") -> dict[str, str | None]:
    return {"invoice_no": invoice, "line_no": line, "service": "ND", "note": None}


# row_problems: each field's first broken rule, in the order of the fields.


def test_a_row_that_keeps_every_rule_has_no_problems():
    assert row_problems("f.csv", 1, good(), SMALL) == []


def test_an_empty_required_field_breaks_the_required_rule():
    row = good() | {"invoice_no": None}
    assert row_problems("f.csv", 3, row, SMALL) == [
        Problem(
            file="f.csv",
            row=3,
            rule="required",
            column="invoice_no",
            value="",
            message="invoice_no is empty, and the contract requires it",
        )
    ]


def test_an_empty_optional_field_breaks_no_rule():
    assert row_problems("f.csv", 1, good() | {"note": None}, SMALL) == []


def test_a_value_that_does_not_fit_its_kind_breaks_the_kind_rule_with_the_reason():
    [problem] = row_problems("f.csv", 2, good() | {"line_no": "1a"}, SMALL)
    assert (problem.rule, problem.column, problem.value, problem.message) == (
        "kind",
        "line_no",
        "1a",
        "not a whole number",
    )


def test_a_value_outside_the_agreed_list_breaks_the_allowed_rule():
    [problem] = row_problems("f.csv", 2, good() | {"service": "XD"}, SMALL)
    assert (problem.rule, problem.column, problem.value, problem.message) == (
        "allowed",
        "service",
        "XD",
        "XD is not one of NA, ND, ST",
    )


@pytest.mark.parametrize("service", ["nd", " ND", "ND "])
def test_the_agreed_list_compares_values_exactly_as_written(service: str):
    [problem] = row_problems("f.csv", 1, good() | {"service": service}, SMALL)
    assert problem.rule == "allowed"


def test_an_empty_field_with_an_agreed_list_breaks_only_the_required_rule():
    assert [problem.rule for problem in row_problems("f.csv", 1, good() | {"service": None}, SMALL)] == ["required"]


def test_a_field_that_does_not_fit_its_kind_is_not_checked_against_its_list():
    contract = SMALL.model_copy(update={"fields": [Field(name="line_no", kind="count", allowed=["1", "2"])]})
    assert [problem.rule for problem in row_problems("f.csv", 1, {"line_no": "x"}, contract)] == ["kind"]


def test_every_broken_field_is_reported_in_the_order_of_the_fields():
    row = {"invoice_no": None, "line_no": "one", "service": "XD", "note": None}
    assert [(problem.rule, problem.column) for problem in row_problems("f.csv", 1, row, SMALL)] == [
        ("required", "invoice_no"),
        ("kind", "line_no"),
        ("allowed", "service"),
    ]


# load: every row accepted or quarantined, and the counts add up.


def test_the_october_file_is_read_accepted_and_quarantined():
    result = load(NAME, read_text(FILE), NORTHERN)
    assert (result.rows_read, result.rows_accepted, result.rows_quarantined) == (10, 4, 6)


def test_every_quarantined_row_is_recorded_with_its_rule_column_value_and_file():
    result = load(NAME, read_text(FILE), NORTHERN)
    assert [(p.row, p.rule, p.column, p.value) for p in result.quarantine] == [
        (3, "allowed", "service", "XD"),
        (4, "required", "consignment_ref", ""),
        (5, "kind", "amount", "12O.00"),
        (6, "key", "invoice_no, line_no", "0007101, 1"),
        (7, "required", "account_no", ""),
        (7, "kind", "weight_kg", "1.5e3"),
        (9, "required", "invoice_no", ""),
    ]
    assert {problem.file for problem in result.quarantine} == {NAME}


def test_a_row_that_repeats_an_earlier_key_names_the_earlier_row():
    result = load(NAME, read_text(FILE), NORTHERN)
    [problem] = [problem for problem in result.quarantine if problem.rule == "key"]
    assert problem.message == "the key is already on row 1"


def test_the_accepted_rows_are_cast_to_their_kinds_in_the_order_of_the_file():
    result = load(NAME, read_text(FILE), NORTHERN)
    assert [(row["invoice_no"], row["line_no"]) for row in result.accepted] == [
        ("0007101", 1),
        ("0007101", 2),
        ("0007104", 2),
        ("0007105", 1),
    ]
    first = result.accepted[0]
    assert first["delivered_on"] == date(2026, 11, 3)
    assert first["amount"] == Decimal("412.50")
    assert first["note"] is None
    assert result.accepted[1]["note"] == "fuel surcharge"


def test_a_row_with_two_problems_counts_once():
    result = load("f.csv", frame(("A", "x", "XD", None)), SMALL)
    assert (result.rows_read, result.rows_accepted, result.rows_quarantined) == (1, 0, 1)
    assert len(result.quarantine) == 2


def test_the_counts_always_add_up_to_the_rows_read():
    rows = [("A", "1", "ND", None), ("A", "1", "ND", None), (None, "2", "XD", None), ("B", "1", "ST", "ok")]
    result = load("f.csv", frame(*rows), SMALL)
    assert result.rows_read == 4
    assert result.rows_accepted + result.rows_quarantined == result.rows_read
    assert (result.rows_accepted, result.rows_quarantined) == (2, 2)


def test_the_first_row_with_a_key_keeps_it_even_when_it_breaks_another_rule():
    result = load("f.csv", frame(("A", "1", "XD", None), ("A", "1", "ND", None)), SMALL)
    assert [(problem.row, problem.rule) for problem in result.quarantine] == [(1, "allowed"), (2, "key")]
    assert result.rows_accepted == 0


def test_every_later_row_with_the_same_key_names_the_first():
    result = load("f.csv", frame(("A", "1", "ND", None), ("A", "1", "ND", None), ("A", "1", "ST", None)), SMALL)
    assert [problem.message for problem in result.quarantine] == [
        "the key is already on row 1",
        "the key is already on row 1",
    ]


def test_a_row_with_an_empty_key_field_is_not_checked_for_its_key():
    result = load("f.csv", frame((None, "1", "ND", None), (None, "1", "ND", None)), SMALL)
    assert [problem.rule for problem in result.quarantine] == ["required", "required"]


def test_the_leading_zeros_of_a_text_key_are_kept():
    # 0007101 and 7101 are different invoice numbers.
    result = load("f.csv", frame(("0007101", "1", "ND", None), ("7101", "1", "ND", None)), SMALL)
    assert result.rows_accepted == 2


def test_spaces_at_each_end_of_a_key_value_do_not_make_a_new_key():
    # As in step 0.1: " 0007101" is invoice 0007101 to a person.
    result = load("f.csv", frame(("0007101", "1", "ND", None), (" 0007101 ", "1", "ND", None)), SMALL)
    assert [(problem.row, problem.rule, problem.value) for problem in result.quarantine] == [(2, "key", "0007101, 1")]


def test_a_count_in_a_key_is_compared_as_the_number_it_means():
    # line_no 01 is line 1.
    result = load("f.csv", frame(("0007101", "1", "ND", None), ("0007101", "01", "ND", None)), SMALL)
    assert [(problem.row, problem.rule, problem.value) for problem in result.quarantine] == [(2, "key", "0007101, 1")]


def test_a_key_is_compared_with_its_case():
    result = load("f.csv", frame(("INV-A", "1", "ND", None), ("inv-a", "1", "ND", None)), SMALL)
    assert result.rows_accepted == 2


def test_the_key_problem_comes_after_the_rows_own_problems():
    result = load("f.csv", frame(("A", "1", "ND", None), ("A", "1", "XD", None)), SMALL)
    assert [(problem.row, problem.rule) for problem in result.quarantine] == [(2, "allowed"), (2, "key")]


def test_the_quarantine_names_the_file_it_came_from():
    result = load("acme-northern-2026-11.csv", frame((None, "1", "ND", None)), SMALL)
    assert result.file == "acme-northern-2026-11.csv"
    assert result.quarantine[0].file == "acme-northern-2026-11.csv"


def test_an_empty_file_reads_nothing():
    result = load("f.csv", frame(), SMALL)
    assert (result.rows_read, result.rows_accepted, result.rows_quarantined) == (0, 0, 0)
    assert result.accepted == [] and result.quarantine == []


def test_the_quarantine_table_has_one_row_per_problem():
    table = quarantine_table(load(NAME, read_text(FILE), NORTHERN))
    assert table.height == 7
    assert table.columns == ["file", "row", "rule", "column", "value", "message"]


def test_a_quoted_empty_required_field_is_quarantined(tmp_path: Path):
    path = tmp_path / "f.csv"
    path.write_text('invoice_no,line_no,service,note\n"",1,ND,""\nA,1,"",ok\n', encoding="utf-8")
    result = load("f.csv", read_text(path), SMALL)
    assert [(problem.row, problem.rule, problem.column) for problem in result.quarantine] == [
        (1, "required", "invoice_no"),
        (2, "required", "service"),
    ]
    assert result.rows_accepted == 0


def test_an_amount_too_large_for_its_column_breaks_the_kind_rule():
    contract = SMALL.model_copy(update={"fields": [Field(name="amount", kind="money")], "key": []})
    table = pl.DataFrame({"amount": ["12,345,678,901.00"]})
    [problem] = load("f.csv", table, contract).quarantine
    assert (problem.rule, problem.message) == ("kind", "too large for an amount")
