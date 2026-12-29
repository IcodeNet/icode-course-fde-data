"""Step 7.1: control totals, compared at every stage, with each difference explained to the penny.

Module 6 says where each number came from and stops a bad load. Finance still asks one question before it pays or
reports: do the totals agree? This step adds up Acme Haulage's October invoice lines, compares them with the total on
each invoice's header and with what finance paid or deducted (the remittance), invoice by invoice and currency by
currency, and says in words where they differ. Every invoice, amount and payment is invented. Run it with
`python main.py`.
"""

import csv
import re
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

HERE = Path(__file__).parent
SYMBOLS = {"GBP": "£", "EUR": "€"}
# As in step 2.1: an optional minus, digits with commas between thousands or none, and up to two decimal places.
AMOUNT = re.compile(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?")
# The key a control total is kept under: the carrier, the invoice and the currency.
Key = tuple[str, str, str]


class Line(BaseModel):
    """One invoice line, as the carrier sent it. Given."""

    carrier: str
    invoice_no: str
    line_no: int
    amount_minor: int
    currency: str


class Header(BaseModel):
    """The total the carrier writes on an invoice, for one currency. Given."""

    carrier: str
    invoice_no: str
    currency: str
    total_minor: int


class Remittance(BaseModel):
    """One row of finance's remittance: an amount paid against an invoice, or deducted from it with a reason. Given."""

    carrier: str
    invoice_no: str
    currency: str
    kind: Literal["paid", "deducted"]
    amount_minor: int
    reason: str


class Deduction(BaseModel):
    """An amount finance did not pay, and why."""

    amount_minor: int
    reason: str


class Control(BaseModel):
    """The three totals of one invoice in one currency, and how far apart they are."""

    carrier: str
    invoice_no: str
    currency: str
    # The sum of the invoice's lines; None when the file holds no line for it.
    lines_minor: int | None
    # The header's total; None when the invoice has no header in this currency.
    header_minor: int | None
    # What finance paid, and what it deducted with a reason, in the remittance's order; 0 and [] when none.
    paid_minor: int
    deductions: list[Deduction]
    # header - lines, when both are there; otherwise None.
    header_minus_lines: int | None
    # header - paid - deducted: the part of the header nobody has paid or explained; None when there is no header.
    unexplained_minor: int | None
    # True only when both differences are there and are 0, and every deduction gives a reason.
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


def rows(path: Path) -> list[dict[str, str]]:
    """A CSV file's rows, every value as text. Given."""
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def load_lines(path: Path = HERE / "acme-haulage-2026-10.csv") -> list[Line]:
    """Acme Haulage's October invoice lines, as in step 6.1. Given."""
    return [
        Line(
            carrier=row["carrier"],
            invoice_no=row["invoice_no"],
            line_no=int(row["line_no"]),
            amount_minor=to_minor(row["amount"]),
            currency=row["currency"],
        )
        for row in rows(path)
    ]


def load_headers(path: Path = HERE / "headers.csv") -> list[Header]:
    """The total on each invoice's header, one row per invoice and currency. Given."""
    return [
        Header(
            carrier=row["carrier"],
            invoice_no=row["invoice_no"],
            currency=row["currency"],
            total_minor=to_minor(row["total"]),
        )
        for row in rows(path)
    ]


def load_remittance(path: Path = HERE / "remittance.csv") -> list[Remittance]:
    """What finance paid against each invoice, and what it deducted, with the reason. Given."""
    return [Remittance.model_validate({**row, "amount_minor": to_minor(row["amount"])}) for row in rows(path)]


def control_totals(lines: list[Line], headers: list[Header], remittance: list[Remittance]) -> list[Control]:
    """One control per carrier, invoice and currency found in any of the three sources, sorted by carrier, invoice
    and currency. Amounts in different currencies are never added together."""
    raise NotImplementedError("Not implemented: control_totals")


def explain(control: Control) -> list[str]:
    """Every sentence a person needs to see where the totals of `control` differ, to the penny, in this order:

    - "a payment or deduction for an invoice with no header and no lines", when both are missing; otherwise
      "no lines in the file for this header", or "no header for these lines", when one is missing;
    - "the header is <amount> more than its lines" (or "less than"), when header_minus_lines is not 0;
    - "<amount> deducted: <reason>", for each deduction, in order, or "<amount> deducted with no reason" when its
      reason is empty or only spaces;
    - "<amount> of the header is neither paid nor deducted", or "<amount> more is paid or deducted than the header",
      when unexplained_minor is not 0.

    Amounts are written with `money`, without a minus sign. A control that ties with no deduction gives [].
    """
    raise NotImplementedError("Not implemented: explain")


def ties_out(controls: list[Control]) -> bool:
    """True only when every control ties. Never a sum of differences: +£10.00 on one invoice and -£10.00 on another
    add up to nothing and are two mistakes. An empty list proves nothing and is False."""
    raise NotImplementedError("Not implemented: ties_out")


if __name__ == "__main__":
    controls = control_totals(load_lines(), load_headers(), load_remittance())
    for control in controls:
        print(f"{control.invoice_no} {control.currency}: {'ties' if control.ties else 'does not tie'}")
        for sentence in explain(control):
            print(f"    {sentence}")
    print(f"The month ties out: {ties_out(controls)}")
