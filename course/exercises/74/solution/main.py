"""Step 7.3: personal data kept out of the AI step, with keyed pseudonyms and redaction.

The delivery notes that back a detention claim name drivers and recipients and give their mobile numbers. The AI
step needs to know what happened at a delivery, and whether two claims involve the same driver; it does not need to
know who anyone is. This step replaces each person with a pseudonym made with a keyed hash (HMAC), removes names and
phone numbers from the free text, and gives the AI step only the fields it needs. Every person, phone number and
note is invented; the numbers are in the range Ofcom keeps for drama, so none of them can be a real phone. Run it
with `python main.py`.
"""

import csv
import hashlib
import hmac
import os
import re
import secrets
from pathlib import Path

from pydantic import BaseModel

HERE = Path(__file__).parent
# A UK mobile number: 07 or +44 7, then nine digits, with or without the usual spaces (07700 900123).
PHONE = re.compile(r"(?:\+44\s?7|07)[0-9]{3}\s?[0-9]{3}\s?[0-9]{3}")
PHONE_PLACEHOLDER = "[phone]"


class Note(BaseModel):
    """One delivery note from the transport system, as the driver's handset sent it. Given."""

    note_id: str
    consignment_ref: str
    driver: str
    driver_phone: str
    # Empty when nobody signed for the delivery.
    recipient: str
    note: str
    written_on: str


class ModelNote(BaseModel):
    """What the AI step may see of one note: no name, no phone number, and no field it does not need."""

    note_id: str
    consignment_ref: str
    # The driver's pseudonym, so that the AI step can tell two notes by the same driver apart from two drivers.
    driver: str
    # The note with every known name and every phone number replaced.
    note: str
    written_on: str


def load_notes(path: Path = HERE / "delivery_notes.csv") -> list[Note]:
    """October's delivery notes. Given."""
    with path.open(encoding="utf-8", newline="") as file:
        return [Note.model_validate(row) for row in csv.DictReader(file)]


def pseudonym(name: str, key: bytes) -> str:
    """The pseudonym of the person called `name`: "person-" and the first 12 hexadecimal characters of the
    HMAC-SHA256 of the name under `key`. The name is compared without its case and with its spaces normalised, so
    "Aisha  Patel" and "AISHA PATEL" are one person. A name of only spaces raises ValueError: "no name to make a
    pseudonym of"."""
    normalised = " ".join(name.split()).casefold()
    if not normalised:
        raise ValueError("no name to make a pseudonym of")
    return "person-" + hmac.new(key, normalised.encode("utf-8"), hashlib.sha256).hexdigest()[:12]


def redact(text: str, people: list[str], key: bytes) -> str:
    """`text` with every phone number replaced by "[phone]", and every mention of each of `people` (their full name,
    or any one word of it, as a whole word, in any case and with any spaces between the words) replaced by
    "[<their pseudonym>]". Empty names in `people` are skipped."""
    redacted = PHONE.sub(PHONE_PLACEHOLDER, text)
    for person in people:
        words = person.split()
        if not words:
            continue
        placeholder = f"[{pseudonym(person, key)}]"
        full = r"\s+".join(re.escape(word) for word in words)
        redacted = re.sub(rf"\b{full}\b", placeholder, redacted, flags=re.IGNORECASE)
        for word in words:
            redacted = re.sub(rf"\b{re.escape(word)}\b", placeholder, redacted, flags=re.IGNORECASE)
    return redacted


def for_model(notes: list[Note], key: bytes) -> list[ModelNote]:
    """What the AI step may see of each note, in order: the driver as a pseudonym, the note redacted of the driver
    and the recipient, and no phone or recipient field at all."""
    return [
        ModelNote(
            note_id=note.note_id,
            consignment_ref=note.consignment_ref,
            driver=pseudonym(note.driver, key),
            note=redact(note.note, [note.driver, note.recipient], key),
            written_on=note.written_on,
        )
        for note in notes
    ]


if __name__ == "__main__":
    # The key is a secret kept apart from the data, never in the repository. Without one in the environment, a
    # random key is made for this run only, so the pseudonyms change from run to run.
    secret = os.environ.get("ACME_PSEUDONYM_KEY")
    key = secret.encode("utf-8") if secret else secrets.token_bytes(32)
    if not secret:
        print("No ACME_PSEUDONYM_KEY is set: using a random key for this run.")
    for model_note in for_model(load_notes(), key):
        print(f"{model_note.note_id} {model_note.consignment_ref} {model_note.driver}: {model_note.note}")
