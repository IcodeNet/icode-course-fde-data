"""Tests for step 6.2. They read the invented checks and recorded loads beside main.py, and rows written in code."""

import pytest

from main import Check, Row, load_checks, load_recorded, run_check, run_checks

CHECKS = load_checks()
LOADS = load_recorded()
COMPLETE, VALID, UNIQUE, RANGE = CHECKS


def rows(*refs: str) -> list[Row]:
    return [
        {"carrier": "Acme Haulage", "invoice_no": f"INV-9{n:03}", "line_no": "1", "consignment_ref": ref}
        for n, ref in enumerate(refs)
    ]


def line(invoice_no: str = "INV-9001", line_no: str = "1", amount: str = "100.00", currency: str = "GBP") -> Row:
    return {
        "carrier": "Acme Haulage",
        "invoice_no": invoice_no,
        "line_no": line_no,
        "amount": amount,
        "currency": currency,
    }


# The given checks


def test_four_checks_each_with_a_severity_and_an_owner():
    assert [(check.kind, check.severity) for check in CHECKS] == [
        ("completeness", "stop"),
        ("validity", "stop"),
        ("uniqueness", "stop"),
        ("range", "warn"),
    ]
    assert all(check.owner for check in CHECKS)


# run_checks on the recorded loads


def test_octobers_load_passes_every_check():
    report = run_checks("acme-haulage-2026-10 v1", CHECKS, LOADS["acme-haulage-2026-10 v1"])
    assert report.outcome == "pass"
    assert [result.message for result in report.results] == ["passed"] * 4


def test_novembers_load_only_warns_on_a_line_over_10000_pounds():
    report = run_checks("acme-haulage-2026-11 v1", CHECKS, LOADS["acme-haulage-2026-11 v1"])
    assert report.outcome == "warn"
    [failed] = [result for result in report.results if not result.passed]
    assert (failed.check, failed.severity, failed.rows, failed.message) == (RANGE.name, "warn", [4], "1 of 6 rows fail")
    assert failed.owner == "Head of Finance, acme-logistics"


def test_decembers_load_stops_on_three_checks_with_the_rows_and_owners():
    report = run_checks("acme-haulage-2026-12 v1", CHECKS, LOADS["acme-haulage-2026-12 v1"])
    assert report.outcome == "stop"
    assert [(r.check, r.passed, r.rows) for r in report.results] == [
        (COMPLETE.name, False, [2]),
        (VALID.name, False, [3]),
        (UNIQUE.name, False, [4, 5]),
        (RANGE.name, True, []),
    ]


def test_an_empty_load_fails_every_check_and_stops():
    report = run_checks("acme-haulage-2027-01 v1", CHECKS, LOADS["acme-haulage-2027-01 v1"])
    assert report.outcome == "stop"
    assert [(r.passed, r.message) for r in report.results] == [
        (False, "no rows: a check on an empty load proves nothing")
    ] * 4


def test_the_report_names_its_load():
    assert run_checks("a load", CHECKS, LOADS["acme-haulage-2026-10 v1"]).load == "a load"


# run_check: completeness


def test_one_missing_in_two_hundred_is_within_one_in_a_hundred():
    result = run_check(COMPLETE, rows(*["ACM-104231"] * 199, ""))
    assert (result.passed, result.rows, result.message) == (True, [200], "passed")


def test_one_missing_in_a_hundred_reaches_the_limit_and_fails():
    result = run_check(COMPLETE, rows(*["ACM-104231"] * 99, ""))
    assert (result.passed, result.message) == (False, "1 of 100 rows fail")


def test_a_reference_of_only_spaces_is_missing():
    assert run_check(COMPLETE, rows("ACM-104231", "   ")).rows == [2]


def test_completeness_on_two_columns_counts_a_row_missing_either():
    both = Check(
        name="both",
        kind="completeness",
        columns=["consignment_ref", "carrier"],
        max_missing_share="0.01",
        severity="stop",
        owner="o",
    )
    found = rows("ACM-104231", "ACM-104232")
    found[1]["carrier"] = ""
    result = run_check(both, found)
    assert (result.passed, result.rows) == (False, [2])


# run_check: validity, uniqueness and range


def test_validity_compares_values_exactly():
    result = run_check(VALID, [line(currency="GBP"), line(currency="gbp"), line(currency="USD"), line(currency="GBP ")])
    assert (result.passed, result.rows) == (False, [2, 3, 4])


def test_uniqueness_lists_every_row_of_a_repeated_key_and_ignores_spaces_around_values():
    result = run_check(UNIQUE, [line(), line("INV-9002"), line(line_no=" 1"), line("INV-9002", "2")])
    assert (result.passed, result.rows) == (False, [1, 3])


@pytest.mark.parametrize(
    ("amount", "passes"),
    [("10,000.00", True), ("-10,000.00", True), ("10,000.01", False), ("-10,000.01", False), ("4,35", False)],
)
def test_range_includes_both_bounds_and_refuses_what_is_not_an_amount(amount: str, passes: bool):
    assert run_check(RANGE, [line(amount=amount)]).passed is passes


def test_a_result_carries_its_checks_severity_and_owner():
    result = run_check(UNIQUE, [line(), line()])
    assert (result.check, result.severity, result.owner) == (UNIQUE.name, "stop", UNIQUE.owner)


def test_a_failed_warn_check_alone_does_not_stop_the_load():
    warn_only = Check(name="w", kind="validity", columns=["currency"], allowed=["EUR"], severity="warn", owner="o")
    assert run_checks("l", [warn_only, UNIQUE], [line()]).outcome == "warn"


def test_a_failed_stop_check_stops_the_load_whatever_else_passes():
    assert run_checks("l", [RANGE, VALID], [line(currency="USD")]).outcome == "stop"
