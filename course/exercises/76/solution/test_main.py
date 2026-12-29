"""Tests for step 7.4. They read the invented schedule and tables beside main.py, with the course's test key."""

import copy
from datetime import date

import pytest

from main import TEST_KEY, Rule, Tables, erase, expired, keep_until, load_schedule, load_tables, pseudonym, totals

SCHEDULE, TABLES = load_schedule(), load_tables()


def changes(found: list) -> list[tuple[str, str, str]]:
    return [(change.action, change.table, change.id) for change in found]


# The given schedule and tables


def test_every_table_has_a_written_rule_and_invoice_lines_are_kept_six_years():
    assert [rule.table for rule in SCHEDULE] == list(TABLES)
    [lines] = [rule for rule in SCHEDULE if rule.table == "invoice_lines"]
    assert (lines.keep_months, lines.personal_fields) == (72, [])


def test_the_totals_finance_has_seen():
    assert totals(TABLES).model_dump() == {
        "billed_minor": {"GBP": 331713, "EUR": 69760},
        "events": {"arrived": 2, "signed": 2, "departed": 1},
    }


# keep_until


@pytest.mark.parametrize(
    ("start", "months", "until"),
    [
        (date(2026, 10, 6), 3, date(2027, 1, 6)),
        (date(2026, 10, 6), 72, date(2032, 10, 6)),
        (date(2026, 10, 31), 4, date(2027, 2, 28)),
        (date(2027, 11, 30), 3, date(2028, 2, 29)),
        (date(2026, 1, 31), 1, date(2026, 2, 28)),
        (date(2026, 12, 15), 13, date(2028, 1, 15)),
    ],
)
def test_keeping_ends_on_the_same_day_of_a_later_month_or_its_last_day(start: date, months: int, until: date):
    assert keep_until(start, months) == until


# expired


def test_on_20_january_the_model_inputs_sent_by_20_october_are_due():
    assert changes(expired(SCHEDULE, TABLES, date(2027, 1, 20))) == [
        ("delete", "model_inputs", "M-001"),
        ("delete", "model_inputs", "M-002"),
    ]


def test_a_row_is_due_on_the_day_its_keeping_ends_and_not_the_day_before():
    # N-005 was written on 20 October 2026, and delivery notes are kept for 13 months.
    due = [change.id for change in expired(SCHEDULE, TABLES, date(2027, 11, 20)) if change.table == "delivery_notes"]
    assert due == ["N-001", "N-002", "N-003", "N-005"]
    before = [change.id for change in expired(SCHEDULE, TABLES, date(2027, 11, 19)) if change.table == "delivery_notes"]
    assert "N-005" not in before


def test_events_are_anonymised_and_invoice_lines_deleted_when_their_time_comes():
    found = changes(expired(SCHEDULE, TABLES, date(2032, 10, 31)))
    assert ("anonymise", "events", "EV-001") in found
    assert [c for c in found if c[1] == "invoice_lines"] == [
        ("delete", "invoice_lines", line["id"]) for line in TABLES["invoice_lines"]
    ]
    assert ("delete", "invoice_lines", "INV-7001/1") not in changes(expired(SCHEDULE, TABLES, date(2032, 10, 9)))


def test_rows_due_come_in_the_order_of_the_schedule_then_of_each_table():
    found = expired(SCHEDULE, TABLES, date(2032, 10, 31))
    tables = [change.table for change in found]
    assert list(dict.fromkeys(tables)) == ["invoice_lines", "events", "delivery_notes", "model_inputs"]
    assert [change.id for change in found if change.table == "events"] == [event["id"] for event in TABLES["events"]]


def test_nothing_is_due_before_any_keeping_ends():
    assert expired(SCHEDULE, TABLES, date(2026, 11, 1)) == []


def test_a_table_with_no_rule_is_refused():
    with pytest.raises(ValueError, match="no retention rule for parcels"):
        expired(SCHEDULE, {**TABLES, "parcels": []}, date(2027, 1, 1))


# erase


def test_erasing_a_driver_deletes_and_anonymises_as_the_schedule_says():
    after, found = erase(SCHEDULE, TABLES, "Tom Reed", TEST_KEY)
    assert changes(found) == [
        ("anonymise", "events", "EV-001"),
        ("anonymise", "events", "EV-002"),
        ("anonymise", "events", "EV-008"),
        ("delete", "delivery_notes", "N-001"),
        ("delete", "delivery_notes", "N-004"),
        ("delete", "delivery_notes", "N-005"),
        ("delete", "model_inputs", "M-001"),
        ("delete", "model_inputs", "M-004"),
    ]
    assert [note["id"] for note in after["delivery_notes"]] == ["N-002", "N-003"]
    assert [model_input["id"] for model_input in after["model_inputs"]] == ["M-002"]
    assert [event["driver"] for event in after["events"]] == [
        None,
        None,
        TABLES["events"][2]["driver"],
        TABLES["events"][3]["driver"],
        None,
    ]


def test_erasing_a_person_keeps_every_total_finance_has_seen():
    for person in ("Tom Reed", "Aisha Patel", "Priya Shah"):
        after, _ = erase(SCHEDULE, TABLES, person, TEST_KEY)
        assert totals(after) == totals(TABLES), person
        assert after["invoice_lines"] == TABLES["invoice_lines"]


def test_an_anonymised_event_keeps_everything_but_its_personal_fields():
    after, _ = erase(SCHEDULE, TABLES, "Tom Reed", TEST_KEY)
    assert after["events"][0] == {**TABLES["events"][0], "driver": None}


def test_a_recipient_is_found_by_name_and_by_the_pseudonym_in_a_redacted_note():
    _, found = erase(SCHEDULE, TABLES, "Priya Shah", TEST_KEY)
    assert changes(found) == [
        ("delete", "delivery_notes", "N-001"),
        ("delete", "delivery_notes", "N-004"),
        ("delete", "model_inputs", "M-001"),
        ("delete", "model_inputs", "M-004"),
    ]


def test_a_name_is_found_however_it_is_written():
    _, found = erase(SCHEDULE, TABLES, "  AISHA   patel ", TEST_KEY)
    assert ("delete", "delivery_notes", "N-002") in changes(found)
    assert ("anonymise", "events", "EV-003") in changes(found)


@pytest.mark.parametrize("person", ["Reed", "Tom", "Priya", "Shah"])
def test_part_of_someone_elses_name_is_not_their_name(person: str):
    after, found = erase(SCHEDULE, TABLES, person, TEST_KEY)
    assert (after, found) == (TABLES, [])


def test_erasing_from_a_table_with_no_rule_is_refused():
    with pytest.raises(ValueError, match="no retention rule for parcels"):
        erase(SCHEDULE, {**TABLES, "parcels": [{"id": "P-1", "driver": "Tom Reed"}]}, "Tom Reed", TEST_KEY)


def test_erasing_changes_nothing_in_the_tables_it_was_given():
    before = copy.deepcopy(TABLES)
    erase(SCHEDULE, TABLES, "Tom Reed", TEST_KEY)
    assert TABLES == before


def test_a_person_with_no_data_changes_nothing():
    after, found = erase(SCHEDULE, TABLES, "Sam Nobody", TEST_KEY)
    assert (after, found) == (TABLES, [])


def test_only_the_personal_fields_are_searched():
    rule = Rule(
        table="shipments",
        holds="h",
        date_field="d",
        keep_months=1,
        then="delete",
        personal_fields=["contact"],
        why="w",
    )
    tables: Tables = {"shipments": [{"id": "S-1", "contact": "", "customer": "Tom Reed"}]}
    assert erase([rule], tables, "Tom Reed", TEST_KEY)[1] == []
    assert pseudonym("Tom Reed", TEST_KEY) == "person-633bafd6a7ec"
