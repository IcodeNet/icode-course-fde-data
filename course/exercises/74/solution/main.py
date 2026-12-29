"""Step 7.3: personal data kept out of the AI step, with keyed pseudonyms and redaction.

The delivery notes that back a detention claim name drivers and recipients and give their mobile numbers. The AI
step needs to know what happened at a delivery, and whether two claims involve the same driver; it does not need to
know who anyone is. This step replaces each person with a pseudonym made with a keyed hash (HMAC), removes known
names and UK mobile numbers from the free text, and gives the AI step only the fields it needs. Every person, phone
number and note is invented; the numbers are in the range Ofcom keeps for drama, so none of them can be a real
phone. Run it with `python main.py`.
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
# A UK mobile number: 07, (07, +44 7 or +44 (0)7, then nine digits, with spaces or hyphens between the groups, as in
# 07700 900123, 07700-900123, (07700) 900123 and +44 (0)7700 900123. Spaces, tabs, hyphens and line breaks, since a
# quoted note in a CSV file can break a number over two lines, and never part of a longer run of digits, such as a
# reference number.
PHONE = re.compile(
    r"(?<![0-9+])(?:\+44[ \t\r\n-]*(?:\(0\)[ \t\r\n-]*)?7|\(07|07)"
    r"[0-9]{3}\)?[ \t\r\n-]*[0-9]{3}[ \t\r\n-]*[0-9]{3}(?![0-9])"
)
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
    """What the AI step may see of one note: no known name, no phone field, no UK mobile number in the note, and no
    field it does not need."""

    note_id: str
    consignment_ref: str
    # The driver's pseudonym, so that the AI step can tell two notes by the same driver apart from two drivers.
    driver: str
    # The note with every known name and every UK mobile number replaced.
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
    """`text` with every UK mobile number (as `PHONE` matches it) replaced by "[phone]", and every mention of each
    of `people` (their full name, or any one word of it, as a whole word, in any case and with any spaces between
    the words) replaced by "[<their pseudonym>]". Empty names in `people` are skipped.

    Every full name is matched before any single word, so "Tom Smith signed" is Tom Smith even when Tom Reed comes
    first in `people`; a word on its own that two people share ("Tom") goes to the first of them. The text is read
    once, from left to right, phone numbers and names together, so a placeholder already written is never changed
    again.
    """
    named = [(person.split(), f"[{pseudonym(person, key)}]") for person in people if person.split()]
    patterns = [(PHONE.pattern, PHONE_PLACEHOLDER)]
    for words, placeholder in named:
        full = r"\s+".join(re.escape(word) for word in words)
        patterns.append((rf"\b{full}\b", placeholder))
    patterns += [(rf"\b{re.escape(word)}\b", placeholder) for words, placeholder in named for word in words]
    either = re.compile("|".join(f"({pattern})" for pattern, _ in patterns), re.IGNORECASE)
    return either.sub(lambda match: patterns[(match.lastindex or 1) - 1][1], text)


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
