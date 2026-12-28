"""Step 3.4: score references that nearly match, and send every match that money or a tie makes unsafe to a person.

Step 3.3 leaves two of October's lines unmatched: ACM-104299, which no shipment has, and ACM-1O4236, with a letter O
where a zero belongs. A similarity score says how close each is to every real reference. A threshold says which
scores count as candidates, a money limit says which lines a person must always see, and a tie is never settled by
the order of a list. The result is a review queue as a table. Every line and reference is invented. Run it with
`python main.py`.
"""

import csv
import re
from decimal import Decimal
from pathlib import Path
from typing import Literal

import polars as pl
from pydantic import BaseModel, ConfigDict
from rapidfuzz import fuzz, process

HERE = Path(__file__).parent

# As in step 3.2: the separators a person types between the parts of a reference.
SEPARATORS = re.compile(r"[\s\-/.]")
# As in step 2.1: an optional minus, digits with commas between thousands or none, and up to two decimal places.
AMOUNT = re.compile(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?")
SYMBOLS = {"GBP": "£", "EUR": "€"}
# acme-logistics' rules for near matches, agreed with finance:
# a score is out of 100 (rapidfuzz's fuzz.ratio); a reference scoring at least this is a candidate.
THRESHOLD = 85.0
# A line at or above its currency's limit, billed or credited, always goes to a person, however close the match.
# Finance agreed one limit per currency: £100.00 (10,000 pence) for a line in pounds and €100.00 (10,000 cents) for a
# line in euros. An amount is compared in its own currency and never converted, so the limit does not move with the
# exchange rate, and pence are never compared with cents.
LIMITS = {"GBP": 10_000, "EUR": 10_000}
# Scores are rounded to this many decimal places before they are compared, so two equally close references tie.
PLACES = 1

Decision = Literal["matched automatically", "for a person"]


class Line(BaseModel):
    """An invoice line that matched no shipment in step 3.3. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    carrier: str
    invoice_no: str
    line_no: int
    consignment_ref: str
    charge: str
    amount: str
    currency: Literal["GBP", "EUR"]


class Candidate(BaseModel):
    """A real reference and how close the line's reference is to it, out of 100. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    ref: str
    score: float


class Review(BaseModel):
    """What happens to one unmatched line, and why. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    line: Line
    # Every candidate, best first.
    candidates: list[Candidate]
    decision: Decision
    # The shipment the line is matched to, only when it is matched automatically.
    matched_to: str | None
    reason: str


def load_lines(path: Path = HERE / "unmatched.csv") -> list[Line]:
    with path.open(encoding="utf-8", newline="") as file:
        return [Line.model_validate(row) for row in csv.DictReader(file)]


def load_refs(path: Path = HERE / "shipments.csv") -> list[str]:
    """acme-logistics' real references, from its shipments. Given."""
    with path.open(encoding="utf-8", newline="") as file:
        return [row["consignment_ref"] for row in csv.DictReader(file)]


def to_minor(amount: str) -> int:
    """An amount written as text, as whole pence (or cents), read exactly, as step 2.1 reads it. Given."""
    if not AMOUNT.fullmatch(amount):
        raise ValueError(f"{amount!r} is not an amount with at most two decimal places")
    # 100 minor units to the major one holds for GBP and EUR, the two currencies of this course (step 2.1).
    return int(Decimal(amount.replace(",", "")) * 100)


def money(minor: int, currency: str) -> str:
    """Pence as a person reads them, such as "£330.00". Given."""
    sign = "-" if minor < 0 else ""
    return f"{sign}{SYMBOLS[currency]}{abs(minor) // 100:,}.{abs(minor) % 100:02d}"


def clean(written: str) -> str:
    """A reference in capitals with its separators removed, and ACM in front of digits alone, ready to be scored.

    Nothing else is changed: the letter O stays a letter, so the score measures how far it is from a zero. Given."""
    text = SEPARATORS.sub("", written.upper())
    return f"ACM{text}" if text.isascii() and text.isdigit() else text


def candidates(written: str, refs: list[str]) -> list[Candidate]:
    """Every reference in `refs` whose score against `written` is at least THRESHOLD, best first.

    The score is rapidfuzz's `fuzz.ratio` of the two references after `clean`. It is compared with THRESHOLD as it
    is, then rounded to PLACES decimal places.
    Each reference in `refs` is scored on its own, even when two clean to the same text. Candidates with the same
    score come in alphabetical order of the reference, never in the order of `refs`. A reference that is empty once
    cleaned is never a candidate, because two empty strings score 100, so an empty `written` has none either.
    """
    query, cleaned = clean(written), [clean(ref) for ref in refs]
    scored = process.extract(query, cleaned, scorer=fuzz.ratio, limit=None, score_cutoff=THRESHOLD)
    found = [Candidate(ref=refs[index], score=round(score, PLACES)) for _, score, index in scored if cleaned[index]]
    return sorted(found, key=lambda candidate: (-candidate.score, candidate.ref))


def decide(line: Line, refs: list[str]) -> Review:
    """What happens to `line`: matched automatically only when nothing makes it unsafe.

    In this order, the first that applies gives the reason, and the line goes to a person:

    - no candidate: "no reference scores <THRESHOLD> or more";
    - two or more candidates share the best score: "<refs> share the best score, <score>", the refs comma-separated
      in the candidates' order;
    - the amount, billed or credited, is at least its currency's limit in LIMITS: "<amount> is at or above the
      <limit> limit for an automatic match", both written by `money` in the line's currency.

    Otherwise it is matched automatically to the best candidate: "<ref> scores <score>, the only best match". Scores
    are written with PLACES decimal places, such as 88.9; the threshold as 85.0.
    """
    found = candidates(line.consignment_ref, refs)
    minor = to_minor(line.amount)

    def review(decision: Decision, reason: str, matched_to: str | None = None) -> Review:
        return Review(line=line, candidates=found, decision=decision, matched_to=matched_to, reason=reason)

    if not found:
        return review("for a person", f"no reference scores {THRESHOLD:.{PLACES}f} or more")
    best = [candidate for candidate in found if candidate.score == found[0].score]
    if len(best) > 1:
        tied = ", ".join(candidate.ref for candidate in best)
        return review("for a person", f"{tied} share the best score, {found[0].score:.{PLACES}f}")
    if abs(minor) >= LIMITS[line.currency]:
        amount, limit = money(minor, line.currency), money(LIMITS[line.currency], line.currency)
        return review("for a person", f"{amount} is at or above the {limit} limit for an automatic match")
    reason = f"{found[0].ref} scores {found[0].score:.{PLACES}f}, the only best match"
    return review("matched automatically", reason, matched_to=found[0].ref)


def queue(reviews: list[Review]) -> pl.DataFrame:
    """The reviews for a person, as a table, one row per line, in the order given. The carrier, invoice number and
    line number together identify the line, because two carriers may use the same invoice number. Given."""
    rows = [
        {
            "carrier": item.line.carrier,
            "invoice_no": item.line.invoice_no,
            "line_no": item.line.line_no,
            "written": item.line.consignment_ref,
            "amount": money(to_minor(item.line.amount), item.line.currency),
            "best": ", ".join(f"{c.ref} ({c.score:.{PLACES}f})" for c in item.candidates[:3]) or "none",
            "reason": item.reason,
        }
        for item in reviews
        if item.decision == "for a person"
    ]
    schema = {
        "carrier": pl.String,
        "invoice_no": pl.String,
        "line_no": pl.Int64,
        **dict.fromkeys(["written", "amount", "best", "reason"], pl.String),
    }
    return pl.DataFrame(rows, schema=schema)


if __name__ == "__main__":
    refs = load_refs()
    reviews = [decide(line, refs) for line in load_lines()]
    for item in reviews:
        print(f"{item.line.invoice_no} line {item.line.line_no}, {item.line.consignment_ref!r}: {item.decision}.")
        print(f"    {item.reason}")
    with pl.Config(tbl_rows=-1, fmt_str_lengths=80, tbl_width_chars=200):
        print(queue(reviews))
