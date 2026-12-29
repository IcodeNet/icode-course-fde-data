"""Tests for step 8.7. The findings are step 8.5's on 24 November; the model is played by dispute_replies.json, so no
call leaves this computer."""

import json
from datetime import datetime
from functools import cache

import pytest
from pricing import november

from main import (
    EXAMPLE_KEY,
    NO_PHONE,
    Approval,
    Person,
    draft_dispute,
    draft_problems,
    load_people,
    model_input,
    pseudonym,
    recorded_client,
    redact,
    send,
)

PEOPLE = load_people()
FINDINGS = november(datetime.fromisoformat("2026-11-24T09:00:00+00:00"))


@cache
def haulage():
    """What the model is sent for Acme Haulage's dispute: built once, when a test first needs it."""
    return model_input(FINDINGS, "Acme Haulage", PEOPLE, EXAMPLE_KEY)


def drafted(name):
    client, requests = recorded_client(name)
    return draft_dispute(client, haulage(), PEOPLE), requests


def test_a_name_becomes_a_keyed_pseudonym_and_a_phone_number_is_removed():
    note = "Driver Priya Lakhani waited at the gate; call her on 07700 900218"
    assert redact(note, PEOPLE, EXAMPLE_KEY) == (
        f"Driver {pseudonym('Priya Lakhani', EXAMPLE_KEY)} waited at the gate; call her on {NO_PHONE}"
    )


@pytest.mark.parametrize(
    "note",
    ["sam okafor kept waiting", "SAM OKAFOR kept waiting", "Sam Okafor (driver) kept waiting"],
)
def test_a_name_is_found_whatever_its_case(note):
    assert "okafor" not in redact(note, PEOPLE, EXAMPLE_KEY).lower()


def test_a_name_inside_another_word_is_left_alone():
    assert redact("Dee Marshall signed", PEOPLE, EXAMPLE_KEY) == "Dee Marshall signed"


def test_a_longer_name_is_replaced_before_a_shorter_one_inside_it():
    people = [Person(name="Sam", role="driver"), Person(name="Sam Okafor", role="driver")]
    redacted = redact("Sam Okafor waited", people, EXAMPLE_KEY)
    assert redacted == f"{pseudonym('Sam Okafor', EXAMPLE_KEY)} waited"


@pytest.mark.parametrize("number", ["07700 900456", "07700900456", "+44 7700 900456", "+447700900456"])
def test_every_way_of_writing_a_mobile_number_is_removed(number):
    assert redact(f"mobile {number}", PEOPLE, EXAMPLE_KEY) == f"mobile {NO_PHONE}"


def test_the_pseudonym_is_keyed_so_it_cannot_be_rebuilt_without_the_key():
    assert pseudonym("Priya Lakhani", EXAMPLE_KEY) == pseudonym("priya lakhani", EXAMPLE_KEY)
    assert pseudonym("Priya Lakhani", EXAMPLE_KEY) != pseudonym("Priya Lakhani", b"another key")
    assert pseudonym("Priya Lakhani", EXAMPLE_KEY).startswith("person-")


def test_the_model_is_sent_only_the_overcharged_lines_and_no_person():
    sent = haulage()
    assert [(x["invoice_no"], x["line_no"], x["difference"]) for x in sent["lines"]] == [
        ("INV-8102", 1, "£345.50"),
        ("INV-8102", 2, "£32.82"),
        ("INV-8102", 5, "£30.00"),
        ("INV-8103", 2, "£1.94"),
    ]
    assert sent["carrier"] == "Acme Haulage" and sent["total"] == "£410.26"
    assert set(sent["lines"][0]) == {
        "invoice_no",
        "line_no",
        "consignment_ref",
        "charge",
        "billed",
        "agreed",
        "difference",
        "evidence",
        "note",
    }
    text = json.dumps(sent)
    assert "Lakhani" not in text and "900218" not in text and "acme-haulage-2026-11.csv" not in text


def test_what_leaves_for_the_model_holds_no_person():
    _, requests = drafted("dispute")
    [request] = requests
    body = request.content.decode("utf-8")
    assert "Lakhani" not in body and "07700" not in body
    assert json.loads(json.loads(body)["messages"][0]["content"]) == haulage()


def test_a_carrier_with_nothing_to_dispute_is_refused():
    with pytest.raises(ValueError) as refused:
        model_input([f for f in FINDINGS if f.status == "agreed"], "Acme Haulage", PEOPLE, EXAMPLE_KEY)
    assert str(refused.value) == "Acme Haulage has nothing to dispute"


def test_a_good_draft_has_no_problems():
    draft, _ = drafted("dispute")
    assert draft.problems == [] and draft.carrier == "Acme Haulage"


def test_a_draft_that_names_a_driver_is_stopped_without_repeating_the_name():
    draft, _ = drafted("names_driver")
    assert draft.problems == ["the draft names a person in the register"]


def test_a_draft_that_leaves_out_a_line_is_stopped():
    draft, _ = drafted("misses_a_line")
    assert draft.problems == [
        "the draft does not give INV-8103 line 2 with its difference, £1.94",
        "the draft does not ask for the total, £410.26",
    ]


def test_a_phone_number_and_a_name_in_any_case_are_problems():
    text = "INV-8102 line 1 £345.50\nCall priya lakhani on 07700 900218. Total £410.26"
    problems = draft_problems(text, {"lines": [haulage()["lines"][0]], "total": "£410.26"}, PEOPLE)
    assert problems == ["the draft names a person in the register", "the draft holds a phone number"]


def test_a_line_and_its_difference_on_different_rows_are_not_a_dispute_of_it():
    text = "INV-8102 line 1 is wrong.\nWe dispute £345.50 in total, £410.26."
    problems = draft_problems(text, {"lines": [haulage()["lines"][0]], "total": "£410.26"}, PEOPLE)
    assert problems == ["the draft does not give INV-8102 line 1 with its difference, £345.50"]


def test_nothing_is_sent_without_a_named_approval():
    draft, _ = drafted("dispute")
    outbox = []
    for approval in (None, Approval(by="  ", sha256=draft.sha256)):
        with pytest.raises(ValueError) as refused:
            send(draft, approval, outbox)
        assert str(refused.value) == "not sent: nobody has approved it"
    assert outbox == []


def test_an_approval_of_another_text_does_not_send_this_one():
    draft, _ = drafted("dispute")
    other, _ = drafted("misses_a_line")
    with pytest.raises(ValueError) as refused:
        send(draft, Approval(by="Accounts payable lead", sha256=other.sha256), [])
    assert str(refused.value) == "not sent: the approval is for another text"


def test_a_draft_with_problems_is_never_sent_even_when_approved():
    draft, _ = drafted("names_driver")
    outbox = []
    with pytest.raises(ValueError) as refused:
        send(draft, Approval(by="Accounts payable lead", sha256=draft.sha256), outbox)
    assert str(refused.value) == "not sent: the draft names a person in the register" and outbox == []


def test_an_approved_draft_is_sent_once_with_who_approved_it():
    draft, _ = drafted("dispute")
    outbox = []
    sent = send(draft, Approval(by="Accounts payable lead", sha256=draft.sha256), outbox)
    assert outbox == [sent] and sent.approved_by == "Accounts payable lead" and sent.text == draft.text
