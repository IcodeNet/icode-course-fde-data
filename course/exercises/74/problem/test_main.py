"""Tests for step 7.3. They read the invented delivery notes beside main.py, with a test key that is not a secret."""

import hashlib
import re

import pytest

from main import ModelNote, Note, for_model, load_notes, pseudonym, redact

KEY = b"course-test-key-not-a-secret"
OTHER_KEY = b"another-test-key"
NOTES = load_notes()
TOM, PRIYA, AISHA, GARETH = (
    "[person-633bafd6a7ec]",
    "[person-8645082fa92d]",
    "[person-e856a048945f]",
    "[person-2d2ea3de070d]",
)
NAMES = ["Tom Reed", "Priya Shah", "Aisha Patel", "Gareth Lloyd"]


def note(text: str, driver: str = "Tom Reed", recipient: str = "Priya Shah") -> Note:
    return Note(
        note_id="N-900",
        consignment_ref="ACM-104231",
        driver=driver,
        driver_phone="07700 900123",
        recipient=recipient,
        note=text,
        written_on="2026-10-06",
    )


# pseudonym


def test_a_pseudonym_is_the_keyed_hash_of_the_name():
    assert pseudonym("Tom Reed", KEY) == "person-633bafd6a7ec"


def test_the_same_person_written_another_way_has_the_same_pseudonym():
    assert pseudonym("Aisha  Patel", KEY) == pseudonym("AISHA PATEL", KEY) == pseudonym(" aisha patel ", KEY)


def test_another_key_gives_another_pseudonym():
    assert pseudonym("Tom Reed", KEY) != pseudonym("Tom Reed", OTHER_KEY)


def test_without_the_key_nobody_can_find_the_name_by_hashing_a_list_of_names():
    # An unkeyed hash is the same for everyone: hashing a list of likely names finds the person behind it.
    found = {pseudonym(name, KEY) for name in NAMES}
    for name in NAMES:
        for written in (name, name.casefold()):
            unkeyed = "person-" + hashlib.sha256(written.encode("utf-8")).hexdigest()[:12]
            assert unkeyed not in found


def test_an_empty_name_has_no_pseudonym():
    with pytest.raises(ValueError, match="no name to make a pseudonym of"):
        pseudonym("   ", KEY)


# redact


def test_full_names_and_phone_numbers_are_replaced():
    assert redact(NOTES[0].note, ["Tom Reed", "Priya Shah"], KEY) == (
        f"Delivered to {PRIYA} at goods-in. {TOM} waited 25 minutes for the forklift."
    )


def test_one_word_of_a_name_in_any_case_and_a_phone_with_no_spaces():
    assert redact(NOTES[1].note, ["Aisha Patel", "Gareth Lloyd"], KEY) == (
        f"{GARETH} said the bay was full, so driver {AISHA} waited two hours. Call [phone] with questions."
    )
    assert redact(NOTES[2].note, ["Aisha Patel", "Gareth Lloyd"], KEY) == (
        f"Second drop on the same visit. {GARETH} signed for both pallets."
    )


def test_a_phone_number_nobody_listed_is_still_removed():
    assert redact(NOTES[3].note, ["Tom Reed", "Priya Shah"], KEY) == (
        f"Tail lift needed. Ring {PRIYA} on [phone] before arriving."
    )


@pytest.mark.parametrize(
    "phone",
    [
        "07700 900123",
        "07700900123",
        "+44 7700 900123",
        "+447700900123",
        "07700-900123",
        "07700 900 123",
        "(07700) 900123",
        "07700  900123",
        "+44 (0)7700 900123",
        "+44-7700-900-123",
        "07700\n900123",
        "07700\r\n900123",
    ],
)
def test_every_way_a_mobile_number_is_written(phone: str):
    assert redact(f"call {phone} now", [], KEY) == "call [phone] now"


def test_a_name_is_replaced_as_a_whole_word_only():
    assert redact("Reed beds by Reedham depot; Mr Reed waited", ["Tom Reed"], KEY) == (
        f"{TOM} beds by Reedham depot; Mr {TOM} waited"
    )


def test_a_full_name_wins_over_a_first_name_another_person_shares():
    tom_smith = f"[{pseudonym('Tom Smith', KEY)}]"
    text = redact("Tom Smith signed; Tom Reed waited; Smith left; Tom rang", ["Tom Reed", "Tom Smith"], KEY)
    assert text == f"{tom_smith} signed; {TOM} waited; {tom_smith} left; {TOM} rang"


def test_a_placeholder_already_written_is_never_changed():
    assert redact("call 07700 900123, Phone Lee", ["Phone Lee"], KEY) == (
        f"call [phone], [{pseudonym('Phone Lee', KEY)}]"
    )


@pytest.mark.parametrize("text", ["Ref 077009001234567", "Order 1207700900123", "Account 07700900123999"])
def test_a_longer_run_of_digits_is_not_a_phone_number(text: str):
    assert redact(text, [], KEY) == text


def test_a_landline_and_part_of_a_hyphenated_name_stay():
    # Limits the lesson names: PHONE matches UK mobile numbers only, and names are split on spaces only.
    assert (
        redact("Ann rang the depot on 0161 496 0000", ["Ann-Marie Cole"], KEY) == "Ann rang the depot on 0161 496 0000"
    )


def test_two_phone_numbers_on_two_lines_stay_two():
    assert redact("07700 900123\n07700 900456", [], KEY) == "[phone]\n[phone]"


def test_an_empty_name_is_skipped():
    assert redact("left at the gate", ["", "  "], KEY) == "left at the gate"


def test_redaction_removes_only_what_it_knows():
    # A nickname nobody listed stays, which is why the AI step's output is checked too.
    assert redact("Tommy waited", ["Tom Reed"], KEY) == "Tommy waited"


# for_model


def test_the_model_sees_no_name_and_no_phone_number_in_any_note():
    for model_note in for_model(NOTES, KEY):
        text = model_note.model_dump_json()
        for name in NAMES:
            for word in name.split():
                assert not re.search(rf"\b{word}\b", text, re.IGNORECASE), (model_note.note_id, word)
        assert not re.search(r"7700\s?900", text), model_note.note_id


def test_the_model_gets_only_the_fields_it_needs():
    assert list(ModelNote.model_fields) == ["note_id", "consignment_ref", "driver", "note", "written_on"]
    [first, *_] = for_model(NOTES, KEY)
    assert first.model_dump() == {
        "note_id": "N-001",
        "consignment_ref": "ACM-104231",
        "driver": "person-633bafd6a7ec",
        "note": f"Delivered to {PRIYA} at goods-in. {TOM} waited 25 minutes for the forklift.",
        "written_on": "2026-10-06",
    }


def test_the_same_driver_has_the_same_pseudonym_on_every_note():
    drivers = [model_note.driver for model_note in for_model(NOTES, KEY)]
    assert drivers == [TOM[1:-1], AISHA[1:-1], AISHA[1:-1], TOM[1:-1], TOM[1:-1]]


def test_a_recipient_who_shares_the_drivers_first_name_keeps_their_own_pseudonym():
    [model_note] = for_model([note("Tom Smith signed for Tom", driver="Tom Reed", recipient="Tom Smith")], KEY)
    assert model_note.note == f"[{pseudonym('Tom Smith', KEY)}] signed for {TOM}"


def test_a_note_with_no_recipient_is_still_given():
    [model_note] = for_model([note("left at the gate", recipient="")], KEY)
    assert model_note.note == "left at the gate"
