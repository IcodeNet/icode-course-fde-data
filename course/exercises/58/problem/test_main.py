"""Tests for step 5.5. They read the invented events, detention lines and terms beside main.py, and frames written in
code."""

from datetime import datetime, timedelta
from decimal import Decimal

import polars as pl
import pytest

from main import LATENESS, detention, load_events, load_lines, load_terms, received_by, visits

EVENTS, LINES, TERMS = load_events(), load_lines(), load_terms()


def at(text: str) -> datetime:
    return datetime.fromisoformat(text)


def as_of(now: str) -> tuple[pl.DataFrame, datetime]:
    """The visits from the events received by `now`, and the watermark at `now`."""
    moment = at(now)
    return visits(received_by(EVENTS, moment)), moment - LATENESS


def events(*rows: tuple[str, str, str, str]) -> pl.DataFrame:
    """Events written in code: (id, kind, postcode, event time), all for ACM-104900."""
    frame = pl.DataFrame(
        {
            "event_id": [row[0] for row in rows],
            "consignment_ref": ["ACM-104900"] * len(rows),
            "kind": [row[1] for row in rows],
            "postcode": [row[2] for row in rows],
            "event_time": [row[3] for row in rows],
        },
        schema={name: pl.String for name in ("event_id", "consignment_ref", "kind", "postcode", "event_time")},
    )
    return frame.with_columns(pl.col("event_time").str.to_datetime(time_zone="UTC")).with_columns(
        received_time=pl.col("event_time")
    )


def line(amount: str, currency: str = "GBP", delivered_on: str = "2026-10-21") -> pl.DataFrame:
    return pl.DataFrame(
        {
            "carrier": ["Acme Haulage"],
            "invoice_no": ["INV-7901"],
            "line_no": [1],
            "consignment_ref": ["ACM-104900"],
            "delivered_on": [delivered_on],
            "charge": ["detention"],
            "amount": [amount],
            "currency": [currency],
        }
    )


OPEN = at("2026-10-25T00:00:00+00:00")


# visits


def test_each_arrival_is_paired_with_the_departure_that_follows_it():
    found = visits(EVENTS).filter(pl.col("consignment_ref") == "ACM-104238")
    assert found.select("arrived", "departed", "minutes").rows() == [
        (at("2026-10-21T07:00:00+00:00"), at("2026-10-21T07:20:00+00:00"), 20),
        (at("2026-10-21T13:00:00+00:00"), at("2026-10-21T14:40:00+00:00"), 100),
    ]


def test_an_arrival_with_no_departure_yet_has_no_minutes():
    found = visits(received_by(EVENTS, at("2026-11-02T12:00:00+00:00")))
    [row] = found.filter(pl.col("consignment_ref") == "ACM-104239").rows(named=True)
    assert (row["departed"], row["minutes"]) == (None, None)


def test_every_arrival_is_a_visit_in_order():
    assert visits(EVENTS).columns == ["consignment_ref", "postcode", "arrived", "departed", "minutes"]
    assert visits(EVENTS).select("consignment_ref", "minutes").rows() == [
        ("ACM-104230", 30),
        ("ACM-104231", None),
        ("ACM-104233", 183),
        ("ACM-104235", None),
        ("ACM-104237", None),
        ("ACM-104238", 20),
        ("ACM-104238", 100),
        ("ACM-104239", 190),
    ]


def test_the_order_of_the_events_does_not_change_the_visits():
    assert visits(EVENTS.reverse()).equals(visits(EVENTS))
    assert visits(EVENTS.sample(fraction=1.0, shuffle=True, seed=3)).equals(visits(EVENTS))


def test_events_are_paired_by_when_they_happened_not_by_their_ids():
    frame = events(
        ("EV-905", "arrived", "NG7 9ZX", "2026-10-21T09:00:00Z"),
        ("EV-901", "departed", "NG7 9ZX", "2026-10-21T10:00:00Z"),
    )
    assert visits(frame).get_column("minutes").to_list() == [60]


def test_a_departure_at_another_address_does_not_end_a_visit():
    frame = events(
        ("EV-901", "arrived", "NG7 9ZX", "2026-10-21T09:00:00Z"),
        ("EV-902", "departed", "LE11 9ZY", "2026-10-21T10:30:00Z"),
    )
    assert visits(frame).select("postcode", "departed").rows() == [("NG7 9ZX", None)]


def test_a_departure_with_no_arrival_starts_no_visit_and_a_signature_plays_no_part():
    frame = events(
        ("EV-901", "departed", "NG7 9ZX", "2026-10-21T08:00:00Z"),
        ("EV-902", "arrived", "NG7 9ZX", "2026-10-21T09:00:00Z"),
        ("EV-903", "signed", "NG7 9ZX", "2026-10-21T09:30:00Z"),
        ("EV-904", "departed", "NG7 9ZX", "2026-10-21T10:15:00Z"),
    )
    assert visits(frame).select("arrived", "minutes").rows() == [(at("2026-10-21T09:00:00+00:00"), 75)]


def test_an_arrival_followed_by_another_arrival_has_no_departure():
    frame = events(
        ("EV-901", "arrived", "NG7 9ZX", "2026-10-21T09:00:00Z"),
        ("EV-902", "arrived", "NG7 9ZX", "2026-10-21T13:00:00Z"),
        ("EV-903", "departed", "NG7 9ZX", "2026-10-21T14:30:00Z"),
    )
    assert visits(frame).get_column("minutes").to_list() == [None, 90]


# detention: October's lines


def test_on_2_november_one_line_is_backed_one_is_not_and_one_waits_for_evidence():
    found = detention(LINES, *as_of("2026-11-02T12:00:00+00:00"), TERMS)
    assert [(f.invoice_no, f.line_no, f.status) for f in found] == [
        ("INV-7002", 2, "backed"),
        ("INV-7006", 2, "not backed"),
        ("INV-7006", 4, "waiting for evidence"),
    ]


def test_the_late_departure_of_step_0_2_backs_its_detention_line():
    [first, *_] = detention(LINES, *as_of("2026-11-02T12:00:00+00:00"), TERMS)
    assert (first.billed_minutes, first.waited_minutes, first.chargeable_minutes) == (90, 183, 123)
    assert first.reason == "waited 183 minutes in 1 visit(s), 123 beyond the free 60 a visit; the line bills 90"


def test_two_visits_to_one_address_are_two_waits_each_with_its_free_time():
    second = detention(LINES, *as_of("2026-11-02T12:00:00+00:00"), TERMS)[1]
    assert (second.waited_minutes, second.chargeable_minutes, second.status) == (120, 40, "not backed")
    assert second.reason == "waited 120 minutes in 2 visit(s), 40 beyond the free 60 a visit; the line bills 60"


def test_a_line_waiting_for_a_departure_says_when_its_month_is_complete():
    third = detention(LINES, *as_of("2026-11-02T12:00:00+00:00"), TERMS)[2]
    assert (third.waited_minutes, third.chargeable_minutes) == (None, None)
    assert third.reason == (
        "no departure yet for ACM-104239; 2026-10 is complete when the watermark reaches 2026-11-01T00:00:00+00:00"
    )


def test_once_october_is_complete_a_missing_departure_is_not_backed():
    third = detention(LINES, *as_of("2026-11-05T00:00:00+00:00"), TERMS)[2]
    assert third.status == "not backed"
    assert third.reason == (
        "no departure for ACM-104239, and 2026-10 is complete: the watermark has reached 2026-11-01T00:00:00+00:00"
    )


def test_october_is_still_open_one_second_before_its_watermark():
    visits_now, mark = as_of("2026-11-04T00:00:00+00:00")
    assert detention(LINES, visits_now, mark - timedelta(seconds=1), TERMS)[2].status == "waiting for evidence"
    assert detention(LINES, visits_now, mark, TERMS)[2].status == "not backed"


def test_the_late_departure_of_step_5_4_backs_its_line():
    third = detention(LINES, *as_of("2026-11-06T12:00:00+00:00"), TERMS)[2]
    assert (third.waited_minutes, third.chargeable_minutes, third.status) == (190, 130, "backed")


# detention: lines written in code


def test_billed_minutes_are_exact():
    frame = events(
        ("EV-901", "arrived", "NG7 9ZX", "2026-10-21T09:00:00Z"),
        ("EV-902", "departed", "NG7 9ZX", "2026-10-21T10:56:00Z"),
    )
    [finding] = detention(line("55.50"), visits(frame), OPEN, TERMS)
    assert finding.billed_minutes == Decimal("55.5")
    assert finding.reason.endswith("the line bills 55.5")
    assert finding.status == "backed"


def test_billed_minutes_are_exact_where_a_float_is_not():
    # 70.10 has no exact binary fraction, so a float holds 70.0999999999999943..., which Decimal keeps.
    [finding] = detention(line("70.10"), visits(events()), OPEN, TERMS)
    assert finding.billed_minutes == Decimal("70.1")


@pytest.mark.parametrize(("departed", "status"), [("10:59", "not backed"), ("11:00", "backed")])
def test_a_line_is_backed_when_the_chargeable_minutes_are_at_least_the_billed_ones(departed: str, status: str):
    # Arrived at 09:00 and billed 60 minutes: 60 are free, so the visit must last 120 minutes.
    frame = events(
        ("EV-901", "arrived", "NG7 9ZX", "2026-10-21T09:00:00Z"),
        ("EV-902", "departed", "NG7 9ZX", f"2026-10-21T{departed}:00Z"),
    )
    assert detention(line("60.00"), visits(frame), OPEN, TERMS)[0].status == status


def test_a_visit_within_the_free_time_backs_nothing():
    frame = events(
        ("EV-901", "arrived", "NG7 9ZX", "2026-10-21T09:00:00Z"),
        ("EV-902", "departed", "NG7 9ZX", "2026-10-21T09:50:00Z"),
    )
    [finding] = detention(line("10.00"), visits(frame), OPEN, TERMS)
    assert (finding.waited_minutes, finding.chargeable_minutes, finding.status) == (50, 0, "not backed")


def test_a_consignment_with_no_events_waits_while_its_month_is_open():
    assert detention(line("60.00"), visits(events()), OPEN, TERMS)[0].status == "waiting for evidence"


def test_a_line_in_another_currency_is_refused():
    with pytest.raises(ValueError, match="INV-7901 line 1 is in EUR, and the detention terms are in GBP"):
        detention(line("60.00", currency="EUR"), visits(events()), OPEN, TERMS)
