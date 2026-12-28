"""Tests for step 5.3. They read the invented events and contract beside main.py, and events written in code."""

import random
from datetime import datetime, timedelta

import pytest

from main import Event, Month, load_contract, load_events, status, watermark

EVENTS, CONTRACT = load_events(), load_contract()
OCTOBER_IDS = sorted(event.event_id for event in EVENTS if event.event_id not in ("EV-007", "EV-016"))
OCTOBER = Month(counts={"arrived": 7, "departed": 4, "signed": 3}, event_ids=OCTOBER_IDS)
NOVEMBER = Month(counts={"arrived": 1, "departed": 0, "signed": 0}, event_ids=["EV-007"])


def at(text: str) -> datetime:
    return datetime.fromisoformat(text)


def event(event_id: str, happened: str, received: str, kind: str = "departed") -> Event:
    return Event.model_validate(
        {
            "event_id": event_id,
            "consignment_ref": "ACM-104239",
            "kind": kind,
            "postcode": "DE21 9ZQ",
            "event_time": happened,
            "received_time": received,
        }
    )


# The given contract


def test_the_contract_promises_events_within_72_hours():
    assert (CONTRACT.version, CONTRACT.max_delay_hours) == ("v2", 72)


# watermark


def test_the_watermark_is_now_minus_the_lateness_limit():
    assert watermark(at("2026-11-04T00:00:00+00:00"), CONTRACT) == at("2026-11-01T00:00:00+00:00")


def test_the_watermark_reads_the_limit_from_the_contract():
    contract = CONTRACT.model_copy(update={"max_delay_hours": 24})
    assert watermark(at("2026-11-04T00:00:00+00:00"), contract) == at("2026-11-03T00:00:00+00:00")


def test_the_watermark_does_not_depend_on_the_events_seen():
    assert status(EVENTS, at("2026-11-02T08:00:00+00:00"), CONTRACT).watermark == at("2026-10-30T08:00:00+00:00")


# status: October


def test_october_is_still_open_when_a_november_event_has_arrived():
    # EV-007 happened at midnight on 1 November, but October's events may arrive until 72 hours after its end.
    state = status(EVENTS, at("2026-11-02T08:00:00+00:00"), CONTRACT)
    assert state.closed == {}
    assert state.open == {"2026-10": OCTOBER, "2026-11": NOVEMBER}
    assert state.late == []


def test_october_is_open_one_second_before_its_watermark():
    state = status(EVENTS, at("2026-11-03T23:59:59+00:00"), CONTRACT)
    assert list(state.open) == ["2026-10", "2026-11"]
    assert state.closed == {}


def test_october_closes_when_the_watermark_reaches_its_end():
    state = status(EVENTS, at("2026-11-04T00:00:00+00:00"), CONTRACT)
    assert state.closed == {"2026-10": OCTOBER}
    assert state.open == {"2026-11": NOVEMBER}
    assert state.late == []


def test_the_departure_received_on_2_november_is_on_time_for_october():
    # Step 0.2's check ran too early to see EV-004; the watermark waits for it.
    state = status(EVENTS, at("2026-11-04T00:00:00+00:00"), CONTRACT)
    assert "EV-004" in state.closed["2026-10"].event_ids


def test_an_event_received_after_october_closed_is_late_and_not_in_october():
    state = status(EVENTS, at("2026-11-06T12:00:00+00:00"), CONTRACT)
    assert state.closed == {"2026-10": OCTOBER}
    assert state.late == ["EV-016"]


def test_events_not_received_yet_do_not_count():
    state = status(EVENTS, at("2026-11-01T00:00:03+00:00"), CONTRACT)
    assert "EV-004" not in state.open["2026-10"].event_ids
    assert "EV-005" in state.open["2026-10"].event_ids
    assert "2026-11" not in state.open
    assert state.late == []


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_order_the_events_arrive_in_does_not_change_the_result(seed: int):
    shuffled = EVENTS.copy()
    random.Random(seed).shuffle(shuffled)
    for text in ("2026-11-02T08:00:00+00:00", "2026-11-04T00:00:00+00:00", "2026-11-06T12:00:00+00:00"):
        assert status(shuffled, at(text), CONTRACT) == status(EVENTS, at(text), CONTRACT)


# status: the lateness limit, and events written in code


def test_a_shorter_limit_closes_october_sooner_and_makes_the_departure_of_2_november_late():
    contract = CONTRACT.model_copy(update={"max_delay_hours": 24})
    state = status(EVENTS, at("2026-11-02T08:00:00+00:00"), contract)
    assert "2026-10" in state.closed
    assert "EV-004" not in state.closed["2026-10"].event_ids
    assert state.late == ["EV-004"]


def test_an_event_received_exactly_when_its_month_closes_is_on_time():
    events = [event("EV-901", "2026-10-31T23:00:00+00:00", "2026-11-04T00:00:00+00:00")]
    state = status(events, at("2026-11-05T00:00:00+00:00"), CONTRACT)
    assert state.closed["2026-10"].event_ids == ["EV-901"]
    assert state.late == []


def test_closed_months_come_in_order_whatever_order_the_events_are_in():
    events = [
        event("EV-902", "2026-10-02T09:00:00+01:00", "2026-10-02T09:00:05+01:00"),
        event("EV-901", "2026-09-02T09:00:00+01:00", "2026-09-02T09:00:05+01:00"),
    ]
    state = status(events, at("2026-11-05T00:00:00+00:00"), CONTRACT)
    assert list(state.closed) == ["2026-09", "2026-10"]


def test_a_month_with_only_late_events_is_closed_and_empty():
    events = [event("EV-901", "2026-10-31T23:00:00+00:00", "2026-11-04T00:00:01+00:00")]
    state = status(events, at("2026-11-05T00:00:00+00:00"), CONTRACT)
    assert state.closed == {"2026-10": Month(counts={"arrived": 0, "departed": 0, "signed": 0}, event_ids=[])}
    assert state.late == ["EV-901"]


def test_late_events_are_listed_by_the_time_they_were_received():
    events = [
        event("EV-901", "2026-10-02T09:00:00+01:00", "2026-11-08T00:00:00+00:00"),
        event("EV-902", "2026-10-01T09:00:00+01:00", "2026-11-07T00:00:00+00:00"),
        event("EV-903", "2026-10-03T09:00:00+01:00", "2026-11-07T00:00:00+00:00"),
    ]
    assert status(events, at("2026-11-09T00:00:00+00:00"), CONTRACT).late == ["EV-902", "EV-903", "EV-901"]


def test_a_september_event_in_summer_time_closes_with_september():
    # September ends at 23:00 UTC on 30 September, so it closes 72 hours later, at 23:00 UTC on 3 October.
    events = [event("EV-901", "2026-09-30T22:30:00+00:00", "2026-09-30T22:30:05+00:00")]
    assert list(status(events, at("2026-10-03T23:00:00+00:00"), CONTRACT).closed) == ["2026-09"]
    assert list(status(events, at("2026-10-03T23:00:00+00:00") - timedelta(seconds=1), CONTRACT).open) == ["2026-09"]


def test_no_events_give_no_months():
    state = status([], at("2026-11-04T00:00:00+00:00"), CONTRACT)
    assert (state.closed, state.open, state.late) == ({}, {}, [])
