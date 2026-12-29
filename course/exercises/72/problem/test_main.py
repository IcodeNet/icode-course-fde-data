"""Tests for step 7.2. They read the invented lines and control totals beside main.py, and lines written in code."""

import pytest

from main import GROUPS, CheckedLine, Control, Report, build_report, explain, group_of, load_controls, load_lines

LINES, CONTROLS = load_lines(), load_controls()


def checked(
    billed_minor: int = 10000,
    agreed_minor: int | None = 10000,
    finding: str = "priced",
    currency: str = "GBP",
    line_no: int = 1,
    month: str = "2026-10",
    reason: str = "",
) -> CheckedLine:
    return CheckedLine.model_validate(
        {
            "carrier": "Acme Haulage",
            "month": month,
            "invoice_no": "INV-9001",
            "line_no": line_no,
            "charge": "delivery",
            "billed_minor": billed_minor,
            "currency": currency,
            "finding": finding,
            "agreed_minor": agreed_minor,
            "reason": reason,
            "line_file": "acme-haulage-2026-12.csv",
            "line_row": line_no,
            "rule_version": "2026-12",
        }
    )


def control(lines_minor: int, currency: str = "GBP", month: str = "2026-10") -> Control:
    return Control(carrier="Acme Haulage", month=month, currency=currency, lines_minor=lines_minor)


def members(report: Report) -> dict[str, list[tuple[str, int]]]:
    return {group.name: [(line.invoice_no, line.line_no) for line in group.lines] for group in report.groups}


# The given files


def test_the_control_totals_are_step_7_1s_sums_of_the_lines():
    for total in CONTROLS:
        assert total.lines_minor == sum(
            line.billed_minor
            for line in LINES
            if (line.carrier, line.month, line.currency) == (total.carrier, total.month, total.currency)
        )


# group_of


@pytest.mark.parametrize(
    ("line", "group"),
    [
        (checked(10000, 10000), "agreed"),
        (checked(10001, 10000), "overcharged"),
        (checked(9999, 10000), "undercharged"),
        (checked(10000, None, "unmatched"), "unmatched"),
        (checked(10000, None, "waiting for evidence"), "waiting for evidence"),
        (checked(10000, None, "refused"), "refused"),
    ],
)
def test_each_line_has_one_group(line: CheckedLine, group: str):
    assert group_of(line) == group


def test_a_priced_line_with_no_agreed_amount_is_an_error():
    with pytest.raises(ValueError, match="INV-9001 line 1 is priced with no agreed amount"):
        group_of(checked(agreed_minor=None))


# explain


def test_an_overcharge_is_explained_from_its_lineage_to_the_penny():
    [line] = [line for line in LINES if (line.invoice_no, line.line_no) == ("INV-7002", 1)]
    assert explain(line) == (
        "row 4 of acme-haulage-2026-10.csv: billed £1,204.50, agreed £1,104.50 by rule 2026-10: £100.00 over"
    )


def test_an_undercharge_says_under_without_a_minus_sign():
    assert explain(checked(5760, 6400, currency="EUR")) == (
        "row 1 of acme-haulage-2026-12.csv: billed €57.60, agreed €64.00 by rule 2026-12: €6.40 under"
    )


def test_an_agreed_line_and_a_line_not_priced():
    assert explain(LINES[0]) == "row 1 of acme-haulage-2026-10.csv: billed £412.50, agreed by rule 2026-10"
    assert explain(LINES[8]) == (
        "row 9 of acme-haulage-2026-10.csv: billed £515.00, not priced: ACM-104299 matches no shipment (step 3.3)"
    )


# build_report on October's lines


def test_one_report_per_carrier_month_and_currency_that_ties_to_step_7_1():
    reports = build_report(LINES, CONTROLS)
    assert [(r.carrier, r.month, r.currency, r.control_minor, r.billed_minor, r.ties) for r in reports] == [
        ("Acme Haulage", "2026-10", "EUR", 69760, 69760, True),
        ("Acme Haulage", "2026-10", "GBP", 331713, 331713, True),
    ]


def test_octobers_pound_lines_in_their_groups_in_the_files_order():
    gbp = build_report(LINES, CONTROLS)[1]
    assert members(gbp) == {
        "agreed": [
            ("INV-7001", 1),
            ("INV-7001", 2),
            ("INV-7001", 3),
            ("INV-7002", 2),
            ("INV-7002", 3),
            ("INV-7004", 2),
        ],
        "overcharged": [("INV-7002", 1)],
        "undercharged": [],
        "unmatched": [("INV-7003", 3), ("INV-7004", 1)],
        "waiting for evidence": [],
        "refused": [],
    }
    assert [(g.billed_minor, g.difference_minor) for g in gbp.groups] == [
        (126763, 0),
        (120450, 10000),
        (0, 0),
        (84500, 0),
        (0, 0),
        (0, 0),
    ]


def test_octobers_euro_lines_are_refused_because_the_contract_is_in_pounds():
    eur = build_report(LINES, CONTROLS)[0]
    assert {name: lines for name, lines in members(eur).items() if lines} == {
        "refused": [("INV-7003", 1), ("INV-7003", 2)],
    }
    assert eur.groups[-1].lines[0].explanation == (
        "row 7 of acme-haulage-2026-10.csv: billed €640.00, not priced: billed in EUR, which Acme Haulage's "
        "contract does not allow (step 0.2)"
    )
    assert (eur.groups[-1].billed_minor, eur.ties) == (69760, True)


def test_every_line_is_in_exactly_one_group():
    reports = build_report(LINES, CONTROLS)
    found = [(line.invoice_no, line.line_no) for report in reports for group in report.groups for line in group.lines]
    assert sorted(found) == sorted((line.invoice_no, line.line_no) for line in LINES)


def test_every_report_shows_all_six_groups_in_order_even_when_empty():
    for report in build_report(LINES, CONTROLS):
        assert tuple(group.name for group in report.groups) == GROUPS


# build_report: totals that tie, and totals that do not


def test_a_report_that_does_not_add_up_to_its_control_does_not_tie():
    [report] = build_report([checked(10000)], [control(10500)])
    assert (report.billed_minor, report.ties) == (10000, False)


def test_a_report_with_no_control_total_does_not_tie():
    [report] = build_report([checked()], [])
    assert (report.control_minor, report.ties) == (None, False)


def test_a_control_with_no_lines_gets_an_empty_report_that_does_not_tie():
    [report] = build_report([], [control(10000)])
    assert (report.billed_minor, report.ties, [len(g.lines) for g in report.groups]) == (0, False, [0] * 6)


def test_overcharges_and_undercharges_are_kept_apart_with_their_own_totals():
    lines = [
        checked(11000, 10000, line_no=1),
        checked(9000, 10000, line_no=2),
        checked(500, None, "waiting for evidence", line_no=3),
    ]
    [report] = build_report(lines, [control(20500)])
    assert [(g.name, g.billed_minor, g.difference_minor) for g in report.groups] == [
        ("agreed", 0, 0),
        ("overcharged", 11000, 1000),
        ("undercharged", 9000, -1000),
        ("unmatched", 0, 0),
        ("waiting for evidence", 500, 0),
        ("refused", 0, 0),
    ]
    assert report.ties is True


def test_lines_of_another_currency_or_month_go_in_their_own_report():
    lines = [checked(), checked(currency="EUR"), checked(month="2026-11")]
    reports = build_report(lines, [control(10000), control(10000, "EUR"), control(10000, month="2026-11")])
    assert [(r.month, r.currency, r.billed_minor, r.ties) for r in reports] == [
        ("2026-10", "EUR", 10000, True),
        ("2026-10", "GBP", 10000, True),
        ("2026-11", "GBP", 10000, True),
    ]


def test_a_report_line_carries_its_difference_and_explanation():
    [report] = build_report([checked(11000, 10000)], [control(11000)])
    [line] = report.groups[1].lines
    assert (line.difference_minor, line.explanation) == (1000, explain(checked(11000, 10000)))
