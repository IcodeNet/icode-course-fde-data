"""Tests for step 0.2. They read the recorded files beside main.py and lines made in the test: no network, no model."""

from datetime import UTC, datetime

import pytest

from main import (
    Event,
    Line,
    Shipment,
    audit,
    claimed_total,
    late_events,
    load_check,
    load_events,
    load_lines,
    load_shipments,
    money,
    normalise_ref,
    pence,
    repeated_lines,
    unmatched_lines,
)

CUTOFF = datetime(2026, 11, 1, tzinfo=UTC)


def line(invoice_no="INV-1", line_no=1, ref="ACM-100001", amount="10.00", carrier="Acme Haulage", file="a.csv"):
    return Line(
        source_file=file,
        carrier=carrier,
        invoice_no=invoice_no,
        line_no=line_no,
        consignment_ref=ref,
        charge="delivery",
        amount=amount,
        currency="GBP",
    )


def shipment(ref):
    return Shipment(consignment_ref=ref, customer="acme-garden-supplies", weight_kg=500, delivered_on="2026-10-01")


def event(event_id, happened, received):
    return Event(
        event_id=event_id,
        consignment_ref="ACM-100001",
        kind="arrived",
        event_time=datetime.fromisoformat(happened),
        received_time=datetime.fromisoformat(received),
    )


def keys(found):
    return [(item.invoice_no, item.line_no, item.source_file) for item in found]


# The claim, as the spreadsheet made it. This test passes from the start.


def test_the_spreadsheet_adds_every_line_whatever_its_file_or_currency():
    check, lines = load_check(), load_lines()
    assert check.lines == len(lines) == 14
    assert money(claimed_total(lines), check.currency) == "£" + check.total
    assert pence("1,204.50") == pence("1204.50") == 120450


# repeated_lines


def test_money_puts_the_sign_before_the_symbol_and_shows_the_amount_without_it():
    assert money(129450, "GBP") == "£1,294.50"
    assert money(-1, "GBP") == "-£0.01"
    assert money(-199, "EUR") == "-€1.99"
    assert money(-129450, "GBP") == "-£1,294.50"
    assert money(0, "GBP") == "£0.00"


def test_a_line_sent_again_in_another_file_is_a_copy_even_when_written_differently():
    first = line(amount="1,204.50", file="october.csv")
    again = line(amount="1204.50", file="october-resent.csv")
    assert keys(repeated_lines([first, line(line_no=2), again])) == [("INV-1", 1, "october-resent.csv")]


def test_the_first_line_with_a_key_is_not_a_copy():
    assert repeated_lines([line(), line(line_no=2), line(invoice_no="INV-2")]) == []


def test_every_later_copy_is_reported_in_order():
    found = repeated_lines([line(file="a.csv"), line(file="b.csv"), line(line_no=2), line(file="c.csv")])
    assert keys(found) == [("INV-1", 1, "b.csv"), ("INV-1", 1, "c.csv")]


def test_a_line_repeated_inside_one_file_is_a_copy():
    found = repeated_lines([line(file="october.csv"), line(line_no=2, file="october.csv"), line(file="october.csv")])
    assert keys(found) == [("INV-1", 1, "october.csv")]


def test_invoice_numbers_are_compared_exactly_as_written():
    assert repeated_lines([line(invoice_no="INV-1"), line(invoice_no="inv-1")]) == []


def test_two_carriers_may_use_the_same_invoice_number():
    assert repeated_lines([line(carrier="Acme Haulage"), line(carrier="Acme Northern Freight")]) == []


def test_octobers_resent_file_repeats_two_lines():
    assert keys(repeated_lines(load_lines())) == [
        ("INV-7002", 1, "acme-haulage-2026-10-resent.csv"),
        ("INV-7002", 2, "acme-haulage-2026-10-resent.csv"),
    ]


# unmatched_lines


@pytest.mark.parametrize("ref", ["ACM-100001", "acm 100001", "100001", " ACM100001 "])
def test_a_reference_written_another_way_still_matches(ref):
    assert unmatched_lines([line(ref=ref)], [shipment("ACM-100001")]) == []


def test_the_shipments_own_references_are_normalised_too():
    assert unmatched_lines([line(ref="ACM-100001")], [shipment("acm 100001")]) == []


@pytest.mark.parametrize("ref", ["ACM-100002", "ACM-1OOOO1", "AC-100001"])
def test_a_reference_with_no_shipment_is_unmatched(ref):
    assert unmatched_lines([line(ref=ref)], [shipment("ACM-100001")]) == [line(ref=ref)]


def test_two_lines_with_the_same_unmatched_reference_are_both_returned():
    lines = [line(line_no=1, ref="ACM-100099"), line(line_no=2, ref="acm 100099")]
    assert [item.line_no for item in unmatched_lines(lines, [shipment("ACM-100001")])] == [1, 2]


def test_unmatched_lines_keep_their_order():
    lines = [line(line_no=1, ref="X-1"), line(line_no=2, ref="100001"), line(line_no=3, ref="X-2")]
    assert [item.line_no for item in unmatched_lines(lines, [shipment("ACM-100001")])] == [1, 3]


def test_october_has_two_lines_with_no_shipment():
    found = unmatched_lines(load_lines(), load_shipments())
    assert [item.consignment_ref for item in found] == ["ACM-104299", "ACM-1O4236"]


def test_normalise_ref_keeps_a_typing_mistake_different():
    assert normalise_ref("ACM-1O4236") != normalise_ref("ACM-104236")


# late_events


def test_an_event_before_the_cutoff_received_after_it_is_late():
    late = event("EV-1", "2026-10-14T13:05:00+00:00", "2026-11-02T07:31:00+00:00")
    assert late_events([late], CUTOFF) == [late]


def test_an_event_received_exactly_at_the_cutoff_is_late():
    edge = event("EV-1", "2026-10-31T22:10:00+00:00", "2026-11-01T00:00:00+00:00")
    assert late_events([edge], CUTOFF) == [edge]


def test_an_event_received_before_the_cutoff_is_on_time():
    assert late_events([event("EV-1", "2026-10-31T23:58:00+00:00", "2026-10-31T23:59:59+00:00")], CUTOFF) == []


def test_an_event_that_happened_at_or_after_the_cutoff_belongs_to_the_next_period():
    at = event("EV-1", "2026-11-01T00:00:00+00:00", "2026-11-01T00:00:04+00:00")
    after = event("EV-2", "2026-11-03T08:00:00+00:00", "2026-11-03T08:00:01+00:00")
    assert late_events([at, after], CUTOFF) == []


def test_times_in_other_offsets_are_compared_as_moments():
    # 00:30 in Paris in winter (+01:00) is 23:30 UTC the day before: before the cutoff.
    paris = event("EV-1", "2026-11-01T00:30:00+01:00", "2026-11-01T09:00:00+01:00")
    assert late_events([paris], CUTOFF) == [paris]


def test_three_october_events_reached_us_after_the_check():
    found = late_events(load_events(), load_check().ran_at)
    assert [item.event_id for item in found] == ["EV-004", "EV-005", "EV-006"]


# The whole audit.


def test_the_audit_finds_four_reasons_the_check_is_not_evidence():
    check = load_check()
    assert audit(check, load_lines(), load_shipments(), load_events()) == [
        "2 lines repeat an earlier line (INV-7002 line 1, INV-7002 line 2), £1,294.50: counted twice."
        " Module 3 removes copies by their key.",
        "2 lines match no shipment (ACM-104299, ACM-1O4236), so no rate was checked against them."
        " Module 3 joins on messy keys.",
        "2 lines are in EUR, €697.60, added to the total as if they were GBP. Module 2 keeps every amount with its"
        " currency.",
        "3 events from before the check reached us after it ran (EV-004, EV-005, EV-006), so it never saw them."
        " Module 5 handles late events.",
    ]


def test_clean_files_give_no_findings():
    check = load_check()
    assert audit(check, [line()], [shipment("ACM-100001")], []) == []
