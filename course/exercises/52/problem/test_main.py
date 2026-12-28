"""Tests for step 5.2. They read the invented events beside main.py, and moments written in code."""

import random
from datetime import UTC, datetime, timedelta, timezone

import pytest

from main import Event, bounds, by_period, load_events, period

EVENTS = load_events()
BST = timezone(timedelta(hours=1))


def utc(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone(UTC)


# period


@pytest.mark.parametrize(
    ("moment", "month"),
    [
        # British Summer Time: midnight on 1 October in the UK is 23:00 UTC on 30 September.
        ("2026-09-30T22:59:59+00:00", "2026-09"),
        ("2026-09-30T23:00:00+00:00", "2026-10"),
        ("2026-09-30T23:40:00+00:00", "2026-10"),
        # The clocks go back at 01:00 UTC on 25 October 2026; GMT is UTC, so October ends at midnight UTC.
        ("2026-10-25T00:30:00+00:00", "2026-10"),
        ("2026-10-31T23:59:59+00:00", "2026-10"),
        ("2026-11-01T00:00:00+00:00", "2026-11"),
        # The same moment with another offset is the same month.
        ("2026-10-01T00:40:00+01:00", "2026-10"),
        ("2026-11-01T01:00:00+01:00", "2026-11"),
        # Summer time starts again on 28 March 2027, so April starts at 23:00 UTC on 31 March.
        ("2027-03-31T23:00:00+00:00", "2027-04"),
        ("2026-12-31T23:59:59+00:00", "2026-12"),
    ],
)
def test_the_period_is_the_month_in_uk_time(moment: str, month: str):
    assert period(datetime.fromisoformat(moment)) == month


def test_a_moment_with_no_offset_is_refused():
    with pytest.raises(ValueError, match=r"2026-10-31T23:30:00 has no offset from UTC, so it is not a moment"):
        period(datetime(2026, 10, 31, 23, 30))


# bounds


@pytest.mark.parametrize(
    ("month", "start", "end"),
    [
        ("2026-10", "2026-09-30T23:00:00+00:00", "2026-11-01T00:00:00+00:00"),
        ("2026-09", "2026-08-31T23:00:00+00:00", "2026-09-30T23:00:00+00:00"),
        ("2026-11", "2026-11-01T00:00:00+00:00", "2026-12-01T00:00:00+00:00"),
        ("2026-12", "2026-12-01T00:00:00+00:00", "2027-01-01T00:00:00+00:00"),
        ("2027-03", "2027-03-01T00:00:00+00:00", "2027-03-31T23:00:00+00:00"),
    ],
)
def test_a_month_starts_and_ends_at_midnight_in_uk_time(month: str, start: str, end: str):
    assert bounds(month) == (utc(start), utc(end))


def test_the_bounds_are_in_utc():
    start, end = bounds("2026-10")
    assert start.utcoffset() == end.utcoffset() == timedelta(0)


@pytest.mark.parametrize("month", ["2026-09", "2026-10", "2026-11", "2027-03"])
def test_the_start_belongs_to_the_month_and_the_end_to_the_next(month: str):
    start, end = bounds(month)
    assert period(start) == month
    assert period(end - timedelta(microseconds=1)) == month
    assert period(end) != month


# by_period: October's events

OCTOBER = [
    "EV-009",
    "EV-010",
    "EV-001",
    "EV-002",
    "EV-003",
    "EV-004",
    "EV-011",
    "EV-012",
    "EV-013",
    "EV-014",
    "EV-015",
    "EV-016",
    "EV-008",
    "EV-005",
    "EV-006",
]


def test_each_event_is_in_the_month_it_happened_in_uk_time():
    assert by_period(EVENTS) == {"2026-10": OCTOBER, "2026-11": ["EV-007"]}


def test_an_event_just_after_midnight_on_1_october_in_summer_time_is_octobers():
    # EV-009 happened at 23:40 UTC on 30 September, which is 00:40 on 1 October in the UK.
    [event] = [event for event in EVENTS if event.event_id == "EV-009"]
    assert event.event_time.astimezone(UTC).month == 9
    assert "EV-009" in by_period(EVENTS)["2026-10"]


def test_the_late_departure_belongs_to_october_though_it_reached_us_in_november():
    [event] = [event for event in EVENTS if event.event_id == "EV-004"]
    assert period(event.received_time) == "2026-11"
    assert "EV-004" in by_period(EVENTS)["2026-10"]


def test_the_order_the_events_are_read_in_does_not_change_the_result():
    shuffled = EVENTS.copy()
    random.Random(5).shuffle(shuffled)
    assert by_period(shuffled) == by_period(EVENTS)


def test_events_at_the_same_moment_are_ordered_by_id():
    moment = datetime(2026, 10, 14, 12, 0, tzinfo=BST)
    events = [
        Event(
            event_id=event_id,
            consignment_ref="ACM-104233",
            kind="arrived",
            postcode="LE11 9ZY",
            event_time=moment,
            received_time=moment + timedelta(days=offset),
        )
        for event_id, offset in (("EV-902", 0), ("EV-901", 3))
    ]
    assert by_period(events) == {"2026-10": ["EV-901", "EV-902"]}


def test_no_events_give_no_months():
    assert by_period([]) == {}
