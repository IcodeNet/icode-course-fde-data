"""Step 7.2: the reconciliation report finance acts on, with every line in one group and every group tied out.

Step 7.1 compares the totals; it does not say which lines finance should pay, dispute or wait for. This step sorts
every line of Acme Haulage's October file into exactly one group (agreed, overcharged, undercharged, unmatched, or
waiting for evidence), explains each line from its lineage, and checks that the groups add up to step 7.1's control
total, per carrier, month and currency. Every line, amount and file is invented. Run it with `python main.py`.
"""

import csv
import json
import re
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

HERE = Path(__file__).parent
SYMBOLS = {"GBP": "£", "EUR": "€"}
# As in step 2.1: an optional minus, digits with commas between thousands or none, and up to two decimal places.
AMOUNT = re.compile(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?")
GroupName = Literal["agreed", "overcharged", "undercharged", "unmatched", "waiting for evidence", "refused"]
# Every report shows these six groups, in this order, even when one is empty.
GROUPS: tuple[GroupName, ...] = (
    "agreed",
    "overcharged",
    "undercharged",
    "unmatched",
    "waiting for evidence",
    "refused",
)
# The key a report is kept under: the carrier, the month and the currency.
Key = tuple[str, str, str]


class CheckedLine(BaseModel):
    """One invoice line as Modules 2 to 6 leave it: what was found, the agreed amount if it was priced, and its
    lineage. Given."""

    carrier: str
    month: str
    invoice_no: str
    line_no: int
    charge: str
    billed_minor: int
    currency: str
    # "priced": Modules 2 to 5 found the agreed amount. "unmatched": no shipment matches it yet (Module 3).
    # "waiting for evidence": its month is still open and the events that back it may still arrive (Module 5).
    # "refused": the line breaks the carrier's contract, so no rate card can price it (as step 0.2's euro lines do).
    finding: Literal["priced", "unmatched", "waiting for evidence", "refused"]
    agreed_minor: int | None
    # Why a line that was not priced was not, in words.
    reason: str
    # Step 6.1's lineage: the file, the row in it (1 for the first row after the header), the rule's version.
    line_file: str
    line_row: int
    rule_version: str


class Control(BaseModel):
    """Step 7.1's control total for one carrier, month and currency: the sum of the lines in the file. Given."""

    carrier: str
    month: str
    currency: str
    lines_minor: int


class ReportLine(BaseModel):
    """One line as finance reads it."""

    invoice_no: str
    line_no: int
    charge: str
    billed_minor: int
    # billed - agreed for a priced line; None for a line that was not priced.
    difference_minor: int | None
    explanation: str


class Group(BaseModel):
    """The lines of one group, in the order of the file, with their totals."""

    name: GroupName
    lines: list[ReportLine]
    # The sum of what the lines billed, and of their differences (0 for a group of lines that were not priced).
    billed_minor: int
    difference_minor: int


class Report(BaseModel):
    """The reconciliation report for one carrier, month and currency."""

    carrier: str
    month: str
    currency: str
    # Step 7.1's control total; None when step 7.1 has none for this carrier, month and currency.
    control_minor: int | None
    # The six groups, in the order of GROUPS.
    groups: list[Group]
    # The sum of the groups' billed amounts.
    billed_minor: int
    # True only when there is a control total and the groups add up to it exactly.
    ties: bool


def to_minor(amount: str) -> int:
    """An amount written as text, as whole pence or cents, read exactly, as step 2.1 reads it. Given."""
    if not AMOUNT.fullmatch(amount):
        raise ValueError(f"{amount!r} is not an amount with at most two decimal places")
    return int(Decimal(amount.replace(",", "")) * 100)


def money(minor: int, currency: str) -> str:
    """Pence or cents written for a person: 100000 GBP is "£1,000.00". Given."""
    sign = "-" if minor < 0 else ""
    pounds, pence = divmod(abs(minor), 100)
    return f"{sign}{SYMBOLS.get(currency, currency + ' ')}{pounds:,}.{pence:02}"


def load_lines(path: Path = HERE / "checked_lines.csv") -> list[CheckedLine]:
    """October's lines as Modules 2 to 6 leave them, in the order of the file. Given."""
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    return [
        CheckedLine.model_validate(
            {
                **row,
                "billed_minor": to_minor(row["amount"]),
                "agreed_minor": to_minor(row["agreed"]) if row["agreed"] else None,
            }
        )
        for row in rows
    ]


def load_controls(path: Path = HERE / "controls.json") -> list[Control]:
    """Step 7.1's control totals. Given."""
    return [Control.model_validate(control) for control in json.loads(path.read_text(encoding="utf-8"))["controls"]]


def group_of(line: CheckedLine) -> GroupName:
    """The one group `line` belongs to.

    - A priced line is "agreed" when it billed exactly the agreed amount, "overcharged" when it billed more, and
      "undercharged" when it billed less. A priced line with no agreed amount raises ValueError:
      "<invoice_no> line <line_no> is priced with no agreed amount".
    - A line that was not priced is "unmatched", "waiting for evidence" or "refused", as its finding says.
    """
    if line.finding == "unmatched":
        return "unmatched"
    if line.finding == "waiting for evidence":
        return "waiting for evidence"
    if line.finding == "refused":
        return "refused"
    if line.agreed_minor is None:
        raise ValueError(f"{line.invoice_no} line {line.line_no} is priced with no agreed amount")
    if line.billed_minor > line.agreed_minor:
        return "overcharged"
    if line.billed_minor < line.agreed_minor:
        return "undercharged"
    return "agreed"


def explain(line: CheckedLine) -> str:
    """One sentence that says where the line came from and what was found, amounts written with `money`:

    - agreed: "row 1 of acme-haulage-2026-10.csv: billed £412.50, agreed by rule 2026-10"
    - overcharged or undercharged: "row 4 of acme-haulage-2026-10.csv: billed £1,204.50, agreed £1,104.50 by rule
      2026-10: £100.00 over" (or "under", with the amount without a minus sign)
    - not priced: "row 9 of acme-haulage-2026-10.csv: billed £515.00, not priced: <reason>"
    """
    where = f"row {line.line_row} of {line.line_file}: billed {money(line.billed_minor, line.currency)}"
    group = group_of(line)
    if group in ("unmatched", "waiting for evidence", "refused") or line.agreed_minor is None:
        return f"{where}, not priced: {line.reason}"
    if group == "agreed":
        return f"{where}, agreed by rule {line.rule_version}"
    gap = line.billed_minor - line.agreed_minor
    agreed = money(line.agreed_minor, line.currency)
    side = "over" if gap > 0 else "under"
    return f"{where}, agreed {agreed} by rule {line.rule_version}: {money(abs(gap), line.currency)} {side}"


def build_report(lines: list[CheckedLine], controls: list[Control]) -> list[Report]:
    """One report per carrier, month and currency found in `lines` or `controls`, sorted by carrier, month and
    currency. Every line is in exactly one group, by `group_of`, and every report shows all six groups."""
    totals = {(control.carrier, control.month, control.currency): control.lines_minor for control in controls}
    keys = sorted({(line.carrier, line.month, line.currency) for line in lines} | set(totals))
    reports = []
    for key in keys:
        groups: dict[GroupName, list[ReportLine]] = {name: [] for name in GROUPS}
        for line in lines:
            if (line.carrier, line.month, line.currency) != key:
                continue
            entry = ReportLine(
                invoice_no=line.invoice_no,
                line_no=line.line_no,
                charge=line.charge,
                billed_minor=line.billed_minor,
                difference_minor=None if line.agreed_minor is None else line.billed_minor - line.agreed_minor,
                explanation=explain(line),
            )
            groups[group_of(line)].append(entry)
        built = [
            Group(
                name=name,
                lines=members,
                billed_minor=sum(member.billed_minor for member in members),
                difference_minor=sum(member.difference_minor or 0 for member in members),
            )
            for name, members in groups.items()
        ]
        billed = sum(group.billed_minor for group in built)
        control = totals.get(key)
        carrier, month, currency = key
        reports.append(
            Report(
                carrier=carrier,
                month=month,
                currency=currency,
                control_minor=control,
                groups=built,
                billed_minor=billed,
                ties=control is not None and billed == control,
            )
        )
    return reports


if __name__ == "__main__":
    for report in build_report(load_lines(), load_controls()):
        control = "none" if report.control_minor is None else money(report.control_minor, report.currency)
        print(f"{report.carrier}, {report.month}, {report.currency}: control total {control}")
        for group in report.groups:
            total = money(group.billed_minor, report.currency)
            count = f"{len(group.lines)} line{'' if len(group.lines) == 1 else 's'}"
            print(f"  {group.name}: {count}, {total} billed")
            for member in group.lines:
                print(f"      {member.invoice_no} line {member.line_no}: {member.explanation}")
        print(f"  The groups add up to {money(report.billed_minor, report.currency)}: ties {report.ties}")
