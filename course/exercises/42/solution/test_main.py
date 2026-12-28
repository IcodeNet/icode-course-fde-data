"""Tests for step 4.2. They read the invented updates and shipments beside main.py, and updates written in code."""

import csv
from datetime import date
from pathlib import Path

import pytest

from main import HERE, connect, latest, ties

HEADER = "consignment_ref,update_no,updated_at,status,customer,weight_kg,delivered_on\n"


def updates(tmp_path: Path, *rows: str) -> Path:
    path = tmp_path / "updates.csv"
    path.write_text(HEADER + "".join(row + "\n" for row in rows), encoding="utf-8")
    return path


def test_the_latest_updates_are_step_0_2s_shipments():
    with (HERE / "shipments.csv").open(encoding="utf-8", newline="") as file:
        expected = [
            (row["consignment_ref"], row["customer"], int(row["weight_kg"]), date.fromisoformat(row["delivered_on"]))
            for row in csv.DictReader(file)
        ]
    assert latest(connect()) == expected


@pytest.mark.parametrize("reverse", [False, True])
def test_a_tie_on_time_is_settled_by_the_update_number_in_either_order(reverse):
    kept = {ref: weight for ref, _, weight, _ in latest(connect(reverse=reverse))}
    # Updates 6 and 7 of ACM-104233 share 15:10 on 14 October; update 7, the re-weighing, is the later one.
    assert kept["ACM-104233"] == 2400


def test_the_answer_does_not_depend_on_the_order_of_the_rows():
    assert latest(connect()) == latest(connect(reverse=True))


def test_the_latest_time_wins_over_a_higher_update_number(tmp_path: Path):
    path = updates(
        tmp_path,
        "ACM-1,2,2026-10-01T09:00:00Z,booked,acme-a,100,",
        "ACM-1,1,2026-10-02T09:00:00Z,delivered,acme-a,120,2026-10-02",
    )
    assert latest(connect(path)) == [("ACM-1", "acme-a", 120, date(2026, 10, 2))]


def test_times_are_compared_as_moments_with_their_offset(tmp_path: Path):
    # 10:30 at +01:00 is 09:30 UTC: earlier than 10:00 UTC.
    path = updates(
        tmp_path,
        "ACM-1,1,2026-10-01T10:00:00Z,delivered,acme-a,120,2026-10-01",
        "ACM-1,2,2026-10-01T10:30:00+01:00,booked,acme-a,100,",
    )
    assert latest(connect(path))[0][2] == 120


def test_each_consignment_keeps_one_row_in_reference_order(tmp_path: Path):
    path = updates(
        tmp_path,
        "ACM-2,1,2026-10-01T09:00:00Z,booked,acme-b,50,",
        "ACM-1,2,2026-10-01T09:00:00Z,booked,acme-a,60,",
        "ACM-2,3,2026-10-01T10:00:00Z,delivered,acme-b,55,2026-10-01",
    )
    assert latest(connect(path)) == [("ACM-1", "acme-a", 60, None), ("ACM-2", "acme-b", 55, date(2026, 10, 1))]


def test_ties_names_the_consignment_that_time_alone_cannot_settle():
    assert ties(connect()) == ["ACM-104233"]


def test_a_tie_before_the_latest_time_is_not_a_tie(tmp_path: Path):
    path = updates(
        tmp_path,
        "ACM-1,1,2026-10-01T09:00:00Z,booked,acme-a,100,",
        "ACM-1,2,2026-10-01T09:00:00Z,booked,acme-a,101,",
        "ACM-1,3,2026-10-02T09:00:00Z,delivered,acme-a,120,2026-10-02",
    )
    assert ties(connect(path)) == []
