"""Tests for step 6.4. They read the invented checks and loads beside main.py, and admissions written in code."""

import random
from datetime import datetime

import pytest

from main import Admission, admit, ai_input, load_checks, load_landed

CHECKS, LANDED = load_checks(), load_landed()


@pytest.fixture
def admissions() -> list[Admission]:
    return [admit(landed, CHECKS) for landed in LANDED]


@pytest.fixture
def by_name(admissions: list[Admission]) -> dict[str, Admission]:
    return {admission.load: admission for admission in admissions}


def admission(load: str, landed_at: str, passed: bool) -> Admission:
    outcome = "pass" if passed else "stop"
    return Admission(load=load, landed_at=datetime.fromisoformat(landed_at), outcome=outcome, passed=passed, reasons=[])


# admit


def test_each_load_passes_or_stops_by_its_checks(admissions: list[Admission]):
    assert [(a.load, a.outcome, a.passed) for a in admissions] == [
        ("acme-haulage-2026-10 v1", "pass", True),
        ("acme-haulage-2026-11 v1", "warn", True),
        ("acme-haulage-2026-12 v1", "stop", False),
        ("acme-haulage-2026-12 v2", "pass", True),
        ("acme-haulage-2027-01 v1", "stop", False),
    ]


def test_a_load_that_only_warns_passes_with_its_warning_as_a_reason(by_name: dict[str, Admission]):
    assert by_name["acme-haulage-2026-11 v1"].reasons == [
        "warn: no line is over 10,000.00 either way: 1 of 6 rows fail"
    ]


def test_a_stopped_load_says_which_checks_stopped_it(by_name: dict[str, Admission]):
    assert by_name["acme-haulage-2026-12 v1"].reasons == [
        "stop: every line has a consignment reference: 1 of 6 rows fail",
        "stop: the currency is one the contract agrees: 1 of 6 rows fail",
        "stop: one row per carrier, invoice and line: 2 of 6 rows fail",
    ]


def test_a_load_that_passes_everything_has_no_reasons_and_keeps_its_landing_time(by_name: dict[str, Admission]):
    october = by_name["acme-haulage-2026-10 v1"]
    assert october.reasons == []
    assert october.landed_at == datetime.fromisoformat("2026-11-01T09:00:00+00:00")


# ai_input


def test_the_ai_step_reads_the_newest_load_that_passed_not_the_newest_load(admissions: list[Admission]):
    # January's load is the newest, and it arrived empty, so it stopped.
    assert ai_input(admissions) == "acme-haulage-2026-12 v2"


def test_the_order_of_the_records_does_not_matter(admissions: list[Admission]):
    shuffled = admissions.copy()
    random.Random(4).shuffle(shuffled)
    assert ai_input(shuffled) == "acme-haulage-2026-12 v2"
    assert ai_input(list(reversed(admissions))) == "acme-haulage-2026-12 v2"


def test_before_the_corrected_file_the_ai_step_reads_novembers_load_which_only_warned(admissions: list[Admission]):
    before = [a for a in admissions if a.load != "acme-haulage-2026-12 v2"]
    assert ai_input(before) == "acme-haulage-2026-11 v1"


def test_no_passed_load_means_no_input_for_the_ai_step():
    stopped = [admission("a v1", "2026-11-01T00:00:00+00:00", False)]
    with pytest.raises(LookupError, match="no load has passed the gate"):
        ai_input(stopped)
    with pytest.raises(LookupError, match="no load has passed the gate"):
        ai_input([])


def test_the_newest_is_found_by_landing_time_not_by_name():
    records = [
        admission("b v1", "2026-11-01T00:00:00+00:00", True),
        admission("a v1", "2026-11-02T00:00:00+00:00", True),
    ]
    assert ai_input(records) == "a v1"
