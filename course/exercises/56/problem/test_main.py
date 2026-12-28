"""Tests for step 5.4. They read the invented events and reports beside main.py, and events written in code."""

from datetime import datetime

import pytest

from main import Event, Report, correct, latest, load_events, load_reported

EVENTS, REPORTED = load_events(), load_reported()
BY_ID = {event.event_id: event for event in EVENTS}
NOW = datetime.fromisoformat("2026-11-06T12:00:00+00:00")
LATER = datetime.fromisoformat("2026-11-09T08:00:00+00:00")


def event(event_id: str, kind: str, happened: str, received: str) -> Event:
    return Event.model_validate(
        {
            "event_id": event_id,
            "consignment_ref": "ACM-104231",
            "kind": kind,
            "postcode": "NG7 9ZX",
            "event_time": happened,
            "received_time": received,
        }
    )


# The given reports


def test_october_was_reported_once_with_14_events():
    [october] = REPORTED
    assert (october.month, october.version, len(october.event_ids)) == ("2026-10", 1, 14)
    assert "EV-016" not in october.event_ids


# latest


def test_latest_gives_the_highest_version_of_each_month():
    corrected = correct(REPORTED, [BY_ID["EV-016"]], NOW)
    assert latest(corrected)["2026-10"].version == 2


def test_latest_does_not_depend_on_the_order_of_the_reports():
    corrected = correct(REPORTED, [BY_ID["EV-016"]], NOW)
    assert latest(list(reversed(corrected)))["2026-10"].version == 2


def test_latest_lists_the_months_in_order():
    september = REPORTED[0].model_copy(update={"month": "2026-09"})
    assert list(latest([*REPORTED, september])) == ["2026-09", "2026-10"]


# correct: EV-016


def test_a_late_departure_adds_version_2_with_what_changed_and_why():
    [first, second] = correct(REPORTED, [BY_ID["EV-016"]], NOW)
    assert first == REPORTED[0]
    assert second == Report(
        month="2026-10",
        version=2,
        reported_at=NOW,
        counts={"arrived": 7, "departed": 5, "signed": 3},
        event_ids=tuple(sorted([*REPORTED[0].event_ids, "EV-016"])),
        corrects=1,
        changes=("departed: 4 to 5",),
        reason=(
            "late: EV-016 (departed, ACM-104239, happened 2026-10-29T16:10:00+00:00, "
            "received 2026-11-06T09:00:00+00:00), after 2026-10 was reported at 2026-11-04T00:00:00+00:00"
        ),
    )


def test_the_reports_given_are_not_changed():
    given = list(REPORTED)
    correct(given, [BY_ID["EV-016"]], NOW)
    assert given == REPORTED


def test_a_late_event_seen_again_changes_nothing():
    once = correct(REPORTED, [BY_ID["EV-016"]], NOW)
    assert correct(once, [BY_ID["EV-016"]], LATER) == once


def test_two_copies_of_a_late_event_count_once():
    [_, second] = correct(REPORTED, [BY_ID["EV-016"], BY_ID["EV-016"]], NOW)
    assert second.counts["departed"] == 5
    assert second.reason.count("EV-016") == 1


def test_an_event_already_in_the_report_is_not_late():
    assert correct(REPORTED, [BY_ID["EV-004"]], NOW) == REPORTED


def test_no_late_events_add_no_version():
    assert correct(REPORTED, [], NOW) == REPORTED


# correct: events written in code


def test_a_second_correction_corrects_the_latest_version():
    corrected = correct(REPORTED, [BY_ID["EV-016"]], NOW)
    signed = event("EV-901", "signed", "2026-10-29T16:20:00+00:00", "2026-11-08T10:00:00+00:00")
    third = correct(corrected, [signed], LATER)[-1]
    assert (third.version, third.corrects) == (3, 2)
    assert third.counts == {"arrived": 7, "departed": 5, "signed": 4}
    assert third.changes == ("signed: 3 to 4",)
    assert third.reason.endswith("after 2026-10 was reported at 2026-11-06T12:00:00+00:00")


def test_several_late_events_are_one_version_with_every_change():
    late = [
        event("EV-902", "signed", "2026-10-20T10:00:00+01:00", "2026-11-07T09:00:00+00:00"),
        event("EV-901", "arrived", "2026-10-20T09:00:00+01:00", "2026-11-07T09:00:00+00:00"),
        BY_ID["EV-016"],
    ]
    [_, second] = correct(REPORTED, late, LATER)
    assert second.counts == {"arrived": 8, "departed": 5, "signed": 4}
    assert second.changes == ("arrived: 7 to 8", "departed: 4 to 5", "signed: 3 to 4")
    assert second.reason.startswith("late: EV-016 (departed")
    assert second.reason.index("EV-901 (arrived") < second.reason.index("EV-902 (signed")


def test_the_ids_are_sorted_and_the_reason_lists_late_events_in_the_order_they_arrived():
    late = [
        event("EV-001A", "signed", "2026-10-20T10:00:00+01:00", "2026-11-08T09:00:00+00:00"),
        event("EV-999", "arrived", "2026-10-20T09:00:00+01:00", "2026-11-07T09:00:00+00:00"),
    ]
    [_, second] = correct(REPORTED, late, LATER)
    assert list(second.event_ids) == sorted(second.event_ids)
    assert second.reason.index("EV-999 (arrived") < second.reason.index("EV-001A (signed")


def test_a_late_event_for_a_month_never_reported_is_refused():
    november = event("EV-903", "arrived", "2026-11-02T09:00:00+00:00", "2026-11-09T09:00:00+00:00")
    with pytest.raises(ValueError, match=r"2026-11 has not been reported, so EV-903 are not late: they count when"):
        correct(REPORTED, [november], LATER)


def test_late_events_of_two_months_add_a_version_to_each_in_month_order():
    september = REPORTED[0].model_copy(update={"month": "2026-09", "event_ids": (), "reason": "closed"})
    late = [BY_ID["EV-016"], event("EV-904", "arrived", "2026-09-10T09:00:00+01:00", "2026-10-30T09:00:00+00:00")]
    added = correct([*REPORTED, september], late, NOW)[2:]
    assert [(report.month, report.version) for report in added] == [("2026-09", 2), ("2026-10", 2)]
