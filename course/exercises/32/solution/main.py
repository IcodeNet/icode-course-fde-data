"""Step 3.2: write each consignment reference, postcode and carrier name one way, beside the way it was written.

Acme Haulage writes shipment ACM-104232 as ACM-104232, acm 104232 and 104232; postcodes arrive as LE11 9ZY, le119zy
and " LE11  9ZY "; and one carrier is "Acme Haulage", "ACME HAULAGE" and "Acme Haulage Ltd.". A join on the text as
written matches only the first spelling of each and misses the others. This step writes each one way with rules
tested on every variant seen, keeps the original beside the normalised key, and gives no key at all to a value that
only looks close, such as ACM-1O4236 with a letter O. Every value is invented. Run it with `python main.py`.
"""

import csv
import json
import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent

# The characters a person types between the parts of a reference. Only these are removed; anything else stays, so
# that a reference with another character in it is refused rather than rewritten.
SEPARATORS = re.compile(r"[\s\-/.]")
# acme-logistics' references: ACM and six digits. A carrier may leave out the ACM.
REFERENCE = re.compile(r"(?:ACM)?([0-9]{6})")
# A UK postcode's shape, once spaces are removed: the outward code (an area of one or two letters, a district digit,
# and an optional letter or digit) and the inward code (a digit and two letters, always 3 characters). It checks the
# shape only, not that the postcode exists.
POSTCODE = re.compile(r"([A-Z]{1,2}[0-9][A-Z0-9]?)([0-9][A-Z]{2})")
# The legal-form words a carrier may add after its name: "Ltd", "Ltd." and "Limited" all mean a private limited
# company, so they do not change which carrier it is.
LEGAL_FORM = re.compile(r"\s+(?:ltd\.?|limited)$")
# acme-logistics' carriers, by the name in lower case with single spaces, and the name the course writes.
CARRIERS = {
    "acme haulage": "Acme Haulage",
    "acme northern freight": "Acme Northern Freight",
    "acme euro transport": "Acme Euro Transport",
}


class Line(BaseModel):
    """One invoice line, as step 3.1 keeps it. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    carrier: str
    invoice_no: str
    line_no: int
    consignment_ref: str
    charge: str
    amount: str
    currency: str


class KeyedLine(BaseModel):
    """A line with its normalised keys beside the values as written. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    line: Line
    # ACM-104231, or None when the reference as written is not one of acme-logistics' references.
    ref_key: str | None
    # The carrier's name as the course writes it, or None when it is not one of acme-logistics' carriers.
    carrier_key: str | None


def load_lines(path: Path = HERE / "lines.csv") -> list[Line]:
    with path.open(encoding="utf-8", newline="") as file:
        return [Line.model_validate(row) for row in csv.DictReader(file)]


def load_variants(path: Path = HERE / "variants.json") -> dict[str, list[str]]:
    """Every way each field was written in October's files. Given."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {field: values for field, values in data.items() if field != "_about"}


def normalise_ref(written: str) -> str | None:
    """A consignment reference as acme-logistics writes it, `ACM-` and six digits, or None.

    In capitals, with spaces, hyphens, slashes and full stops removed, it must be ACM and six digits, or six digits
    alone. Nothing else is changed: a letter O where a zero belongs, a missing or extra digit, or another prefix gives
    None, because guessing would turn a mistake into a real reference.
    """
    match = REFERENCE.fullmatch(SEPARATORS.sub("", written.upper()))
    return f"ACM-{match.group(1)}" if match else None


def normalise_postcode(written: str) -> str | None:
    """A postcode in capitals, with one space before its 3-character inward code, or None if it is not shaped like a
    UK postcode once its spaces are removed."""
    match = POSTCODE.fullmatch(re.sub(r"\s", "", written.upper()))
    return f"{match.group(1)} {match.group(2)}" if match else None


def normalise_carrier(written: str) -> str | None:
    """The carrier's name as the course writes it, or None if it is not one of `CARRIERS`.

    In lower case, with runs of spaces made one and the ends trimmed, and a final "Ltd", "Ltd." or "Limited" removed,
    the name must be one of `CARRIERS` exactly. A name that only starts like one, such as "Acme Freight" or "Acme
    Haulage (North)", gives None.
    """
    name = LEGAL_FORM.sub("", " ".join(written.lower().split()))
    return CARRIERS.get(name)


def add_keys(lines: list[Line]) -> list[KeyedLine]:
    """Each line with its `ref_key` and `carrier_key` beside it, in the same order. The line itself is unchanged."""
    return [
        KeyedLine(line=line, ref_key=normalise_ref(line.consignment_ref), carrier_key=normalise_carrier(line.carrier))
        for line in lines
    ]


if __name__ == "__main__":
    variants = load_variants()
    rules = {"consignment_ref": normalise_ref, "postcode": normalise_postcode, "carrier": normalise_carrier}
    for field, values in variants.items():
        print(f"{field}:")
        for written in values:
            print(f"    {written!r:32} -> {rules[field](written)}")
    print("October's lines:")
    for keyed in add_keys(load_lines()):
        line = keyed.line
        print(f"    {line.invoice_no} line {line.line_no}: {line.consignment_ref!r} -> {keyed.ref_key}")
