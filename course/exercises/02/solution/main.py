"""Step 0.2: a spreadsheet says October's invoices are fine. Check the claim against the files behind it.

acme-logistics' finance team checked Acme Haulage's October invoices in a spreadsheet: 14 lines, £5,764.23, "every
line is within the rate card". This step reads the same files and finds why that sentence is not yet evidence. Every
file is invented and recorded, so it runs offline and gives the same findings every time. Run it with `python main.py`.
"""

import csv
import json
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict

HERE = Path(__file__).parent


class Line(BaseModel):
    """One line of a carrier's invoice, as the CSV file holds it. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    # The file the line came from: a carrier sometimes sends a file again, with some of the same lines in it.
    source_file: str
    carrier: str
    invoice_no: str
    line_no: int
    # The consignment reference, the id of one shipment, as the carrier typed it.
    consignment_ref: str
    charge: str
    # The amount as written, such as "1,204.50". `pence` reads it exactly.
    amount: str
    currency: str


class Shipment(BaseModel):
    """One shipment in acme-logistics' own transport management system. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    consignment_ref: str
    customer: str
    weight_kg: int
    delivered_on: str


class Event(BaseModel):
    """One delivery event from a driver's handset. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    event_id: str
    consignment_ref: str
    kind: Literal["arrived", "departed", "signed"]
    # When it happened, at the delivery address.
    event_time: AwareDatetime
    # When it reached acme-logistics. A handset with no signal sends its events later.
    received_time: AwareDatetime


class Check(BaseModel):
    """The finance team's check, as the spreadsheet reported it. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    about: str = ""
    carrier: str
    month: str
    # When the check ran. It read every event received before this moment.
    ran_at: AwareDatetime
    lines: int
    total: str
    currency: str
    result: str


def load_lines(path: Path = HERE / "invoices.csv") -> list[Line]:
    with path.open(encoding="utf-8", newline="") as file:
        return [Line.model_validate(row) for row in csv.DictReader(file)]


def load_shipments(path: Path = HERE / "shipments.csv") -> list[Shipment]:
    with path.open(encoding="utf-8", newline="") as file:
        return [Shipment.model_validate(row) for row in csv.DictReader(file)]


def load_events(path: Path = HERE / "events.jsonl") -> list[Event]:
    text = path.read_text(encoding="utf-8")
    return [Event.model_validate_json(line) for line in text.splitlines() if line.strip()]


def load_check(path: Path = HERE / "check.json") -> Check:
    data = json.loads(path.read_text(encoding="utf-8"))
    data["about"] = data.pop("_about", "")
    return Check.model_validate(data)


def pence(amount: str) -> int:
    """An amount written as text, such as "1,204.50", in whole pence (or cents), read exactly with Decimal. Given."""
    exact = Decimal(amount.replace(",", "")) * 100
    if exact != exact.to_integral_value():
        raise ValueError(f"{amount!r} is not a whole number of pence")
    return int(exact)


def money(amount_in_pence: int, currency: str) -> str:
    """Pence as a person reads them: 129450 GBP is "£1,294.50", and a credit of -199 is "-£1.99". Given."""
    symbol = {"GBP": "£", "EUR": "€"}.get(currency, f"{currency} ")
    # The sign first, then the amount without it. Python's // and % round down, towards minus infinity, so -1 // 100
    # is -1 and -1 % 100 is 99: formatting -1 pence directly would show "£-1.99" for what is one penny.
    sign = "-" if amount_in_pence < 0 else ""
    amount = abs(amount_in_pence)
    return f"{sign}{symbol}{amount // 100:,}.{amount % 100:02d}"


def normalise_ref(ref: str) -> str:
    """One way of writing a consignment reference. Given.

    Carriers type acme-logistics' references in their own ways: "ACM-104232", "acm 104232" and "104232" are the same
    shipment. Keep only letters and digits, in capitals, and put "ACM" in front of a reference of digits only. A
    reference with a typing mistake, such as the letter O for a zero, stays different, as it should.
    """
    text = re.sub(r"[^0-9A-Za-z]", "", ref).upper()
    return "ACM" + text if text.isdigit() else text


def repeated_lines(lines: list[Line]) -> list[Line]:
    """The lines that repeat an earlier line, in the order of `lines`.

    A line repeats an earlier one when both have the same carrier, invoice number and line number: that is the key of
    an invoice line. The copy may come from the same file or another one, and may write its amount another way, and
    it is still a copy. Key values are compared exactly as written: Module 3 normalises keys. The first line with a
    key is not a repeat; every later line with the same key is.
    """
    seen: set[tuple[str, str, int]] = set()
    copies: list[Line] = []
    for line in lines:
        key = (line.carrier, line.invoice_no, line.line_no)
        if key in seen:
            copies.append(line)
        seen.add(key)
    return copies


def unmatched_lines(lines: list[Line], shipments: list[Shipment]) -> list[Line]:
    """The lines whose consignment reference matches no shipment, in the order of `lines`.

    Compare references after `normalise_ref` on both sides: the carrier's and acme-logistics' own. Every unmatched
    line is returned, even when two lines share one unmatched reference.
    """
    known = {normalise_ref(shipment.consignment_ref) for shipment in shipments}
    return [line for line in lines if normalise_ref(line.consignment_ref) not in known]


def late_events(events: list[Event], cutoff: datetime) -> list[Event]:
    """The events that happened before `cutoff` but reached us at or after it, in the order of `events`.

    A check that runs at `cutoff` reads every event received before it, and covers every event that happened before
    it. An event that happened before the cutoff and was received at the cutoff or later belongs to the period the
    check covers, and the check never saw it.
    """
    return [event for event in events if event.event_time < cutoff <= event.received_time]


def claimed_total(lines: list[Line]) -> int:
    """The spreadsheet's total: every amount added up, whatever its currency or file. Given."""
    return sum(pence(line.amount) for line in lines)


def audit(check: Check, lines: list[Line], shipments: list[Shipment], events: list[Event]) -> list[str]:
    """Each reason the check is not yet evidence, with the module that fixes it. Given: it uses your functions."""
    findings: list[str] = []
    copies = repeated_lines(lines)
    if copies:
        worth = sum(pence(line.amount) for line in copies if line.currency == check.currency)
        keys = ", ".join(f"{line.invoice_no} line {line.line_no}" for line in copies)
        findings.append(
            f"{len(copies)} lines repeat an earlier line ({keys}), {money(worth, check.currency)}:"
            " counted twice. Module 3 removes copies by their key."
        )
    kept = [line for line in lines if all(line is not copy for copy in copies)]
    unmatched = unmatched_lines(kept, shipments)
    if unmatched:
        refs = ", ".join(line.consignment_ref for line in unmatched)
        findings.append(
            f"{len(unmatched)} lines match no shipment ({refs}), so no rate was checked against them."
            " Module 3 joins on messy keys."
        )
    foreign = [line for line in kept if line.currency != check.currency]
    for currency in sorted({line.currency for line in foreign}):
        those = [line for line in foreign if line.currency == currency]
        findings.append(
            f"{len(those)} lines are in {currency}, {money(sum(pence(line.amount) for line in those), currency)},"
            f" added to the total as if they were {check.currency}. Module 2 keeps every amount with its currency."
        )
    late = late_events(events, check.ran_at)
    if late:
        ids = ", ".join(event.event_id for event in late)
        findings.append(
            f"{len(late)} events from before the check reached us after it ran ({ids}), so it never saw them."
            " Module 5 handles late events."
        )
    return findings


if __name__ == "__main__":
    check, lines = load_check(), load_lines()
    print(f"The check: {check.lines} lines, {money(claimed_total(lines), check.currency)}. {check.result}")
    for finding in audit(check, lines, load_shipments(), load_events()):
        print(f"  - {finding}")
