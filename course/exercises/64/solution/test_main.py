"""Tests for step 6.3. They read the invented sources and landing log beside main.py, and arrivals written in code."""

from datetime import datetime, timedelta

import pytest

from main import Alert, Arrival, alerts, load_arrivals, load_sources, newest

SOURCES, ARRIVALS = load_sources(), load_arrivals()
NOW = datetime.fromisoformat("2026-11-03T09:00:00+00:00")
SHIPMENTS = SOURCES[0]


def arrival(landed_at: datetime, rows: int = 7, source: str = "shipments", load: str = "l") -> Arrival:
    return Arrival(source=source, load=load, landed_at=landed_at, rows=rows)


# newest


def test_the_newest_load_is_the_one_that_landed_last_not_the_last_one_logged():
    latest = newest("shipments", ARRIVALS)
    assert latest is not None and latest.load == "shipments-2026-11-03"


def test_a_source_that_sent_nothing_has_no_newest_load():
    assert newest("northern-invoices", ARRIVALS) is None


def test_another_sources_loads_do_not_count():
    assert newest("shipments", [arrival(NOW, source="delivery-events")]) is None


# alerts on the landing log


def test_three_alerts_on_3_november():
    assert alerts(SOURCES, ARRIVALS, NOW) == [
        Alert(
            source="shipments",
            owner="Head of Operations, acme-logistics",
            kind="thin",
            message="the newest load of shipments, shipments-2026-11-03, holds 2 rows; the contract says at least 5",
        ),
        Alert(
            source="delivery-events",
            owner="Fleet systems lead, acme-logistics",
            kind="late",
            message=(
                "the newest load of delivery-events, events-2026-11-02T22, landed 10.3 hours ago; "
                "the contract says within 6"
            ),
        ),
        Alert(
            source="northern-invoices",
            owner="Accounts lead, Acme Northern Freight",
            kind="missing",
            message="northern-invoices has sent no load",
        ),
    ]


def test_a_source_that_has_sent_nothing_is_an_alert_even_with_no_loads_at_all():
    assert [alert.kind for alert in alerts(SOURCES, [], NOW)] == ["missing"] * 4


# alerts on arrivals written in code


@pytest.mark.parametrize(("hours", "late"), [(26, False), (26.01, True)])
def test_a_load_exactly_at_the_limit_is_on_time(hours: float, late: bool):
    found = alerts([SHIPMENTS], [arrival(NOW - timedelta(hours=hours))], NOW)
    assert [alert.kind for alert in found] == (["late"] if late else [])


@pytest.mark.parametrize(("rows", "thin"), [(5, False), (4, True)])
def test_a_load_with_the_minimum_rows_is_not_thin(rows: int, thin: bool):
    found = alerts([SHIPMENTS], [arrival(NOW, rows=rows)], NOW)
    assert [alert.kind for alert in found] == (["thin"] if thin else [])


def test_only_the_newest_load_is_judged_not_the_rows_of_every_load_together():
    found = alerts([SHIPMENTS], [arrival(NOW - timedelta(hours=30), rows=7), arrival(NOW, rows=2)], NOW)
    assert [alert.kind for alert in found] == ["thin"]


def test_a_load_both_late_and_thin_gives_two_alerts():
    found = alerts([SHIPMENTS], [arrival(NOW - timedelta(hours=40), rows=1)], NOW)
    assert [alert.kind for alert in found] == ["late", "thin"]


def test_a_fresh_full_load_gives_no_alert():
    assert alerts([SHIPMENTS], [arrival(NOW - timedelta(hours=1))], NOW) == []
