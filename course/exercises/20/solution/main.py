"""Step 2.1: money in whole pence, with its currency, rounded where and how the rate card says.

Acme Haulage's invoice INV-7101 has four deliveries and a fuel surcharge of 9.5% on each. A surcharge of 9.5% of
£412.50 is 3,918.75 pence: not a whole number of pence. Where that is rounded (on each line, or once on the total) and
how (half up, or half to even) changes the total by a penny, and a penny on every invoice is real money. This step
keeps every amount as whole pence with its currency, refuses to add pounds to euros, and rounds exactly where the
rate card says. Every amount is invented. Run it with `python main.py`.
"""

import json
import re
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent

Currency = Literal["GBP", "EUR"]
# half up: a half goes away from zero (2.5 to 3, -2.5 to -3), what "to the nearest penny" usually means in an
# agreement. half even, also called banker's rounding: a half goes to the even neighbour (2.5 to 2, 3.5 to 4), so a
# long column of halves is not pushed upwards. Python's decimal module calls them ROUND_HALF_UP and ROUND_HALF_EVEN.
Rule = Literal["half up", "half even"]
# per line: each line is rounded to whole pence, then the lines are added. per invoice: the exact lines are added,
# and the total is rounded once.
Rounding = Literal["per line", "per invoice"]
# An amount as a carrier writes it: an optional minus, digits with commas between thousands or none, and up to two
# decimal places. GBP and EUR both have 2 decimal places (their "minor unit" in ISO 4217, the standard for currency
# codes), so 1 pound is 100 pence and 1 euro is 100 cents. Not every currency does: JPY has 0 and KWD has 3, so the
# 100 below holds only because Currency is GBP or EUR.
AMOUNT = re.compile(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?")
SYMBOLS = {"GBP": "£", "EUR": "€"}


class Money(BaseModel):
    """An exact amount: whole pence (or cents) and the currency. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    minor: int
    currency: Currency

    def __str__(self) -> str:
        sign = "-" if self.minor < 0 else ""
        amount = abs(self.minor)
        return f"{sign}{SYMBOLS[self.currency]}{amount // 100:,}.{amount % 100:02d}"


class Delivery(BaseModel):
    """One delivery line of the invoice. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    consignment_ref: str
    amount: str


class Invoice(BaseModel):
    """The invoice, and how its rate card rounds. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    about: str = ""
    carrier: str
    invoice_no: str
    currency: Currency
    rounding: Rounding
    rule: Rule
    vat_percent: Decimal
    deliveries: list[Delivery]
    fuel_surcharge_percent: Decimal


def load_invoice(path: Path = HERE / "invoice.json") -> Invoice:
    data = json.loads(path.read_text(encoding="utf-8"))
    data["about"] = data.pop("_about", "")
    return Invoice.model_validate(data)


def to_money(amount: str, currency: Currency) -> Money:
    """An amount written as text, such as "1,204.50", as whole pence (or cents) with its currency, read exactly.

    Read it with Decimal, never float: float("4.35") * 100 is 434.99999999999994. Remove the commas between thousands.
    Text that is not an amount (AMOUNT), or has more than two decimal places, raises ValueError: it is not a whole
    number of pence, and guessing which penny is meant is rounding nobody agreed.
    """
    if not AMOUNT.fullmatch(amount):
        raise ValueError(f"{amount!r} is not an amount with at most two decimal places")
    return Money(minor=int(Decimal(amount.replace(",", "")) * 100), currency=currency)


def add(a: Money, b: Money) -> Money:
    """a + b, in their currency. Adding two currencies raises ValueError: "cannot add <a's> to <b's>"."""
    if a.currency != b.currency:
        raise ValueError(f"cannot add {a.currency} to {b.currency}")
    return Money(minor=a.minor + b.minor, currency=a.currency)


def round_minor(exact: Decimal, rule: Rule) -> int:
    """An exact number of pence, such as 3918.75, rounded to whole pence by `rule`.

    half up rounds a half away from zero (2.5 to 3, -2.5 to -3); half even rounds a half to the even neighbour (2.5 to
    2, 3.5 to 4, -2.5 to -2). Anything that is not a half goes to the nearer whole penny under both rules.
    """
    rounding = ROUND_HALF_UP if rule == "half up" else ROUND_HALF_EVEN
    return int(exact.quantize(Decimal(1), rounding=rounding))


def invoice_total(exact_lines: list[Decimal], currency: Currency, rounding: Rounding, rule: Rule) -> Money:
    """The total of lines given as exact pence, rounded where `rounding` says and how `rule` says.

    per line: round each line with `round_minor`, then add the whole pence. per invoice: add the exact lines, then
    round the total once. No lines is zero.
    """
    if rounding == "per line":
        return Money(minor=sum(round_minor(line, rule) for line in exact_lines), currency=currency)
    return Money(minor=round_minor(sum(exact_lines, Decimal(0)), rule), currency=currency)


def surcharge(delivery: Money, percent: Decimal) -> Decimal:
    """A surcharge of `percent` on a delivery, in exact pence: 9.5% of 41,250 pence is 3,918.75. Given."""
    return Decimal(delivery.minor) * percent / 100


def vat_on_line(net: Money, percent: Decimal) -> Money:
    """The VAT (value added tax, the UK's sales tax) on one line, rounded to the nearest penny, a half up. Given.

    HMRC, not the rate card, sets how VAT is rounded (VAT Notice 700, paragraph 17.5): VAT worked out line by line
    may be rounded to the nearest penny, as here, or down to a tenth of a penny; VAT on an invoice's total may be
    rounded down to a whole penny. This step uses one of those options; a real system uses the one the business chose.
    """
    return Money(minor=round_minor(Decimal(net.minor) * percent / 100, "half up"), currency=net.currency)


if __name__ == "__main__":
    invoice = load_invoice()
    deliveries = [to_money(line.amount, invoice.currency) for line in invoice.deliveries]
    surcharges = [surcharge(delivery, invoice.fuel_surcharge_percent) for delivery in deliveries]
    net = Money(minor=0, currency=invoice.currency)
    for delivery in deliveries:
        net = add(net, delivery)
    print(f"{invoice.carrier} {invoice.invoice_no}: deliveries {net}")
    print(
        f"Fuel surcharge at {invoice.fuel_surcharge_percent}%, exactly:",
        ", ".join(f"{line} pence" for line in surcharges),
    )
    for rounding in ("per line", "per invoice"):
        total = invoice_total(surcharges, invoice.currency, rounding, invoice.rule)
        agreed = "  <- the rate card's rule" if rounding == invoice.rounding else ""
        print(f"  rounded {rounding}, {invoice.rule}: {total}{agreed}")
    first_vat = vat_on_line(deliveries[0], invoice.vat_percent)
    print(f"VAT at {invoice.vat_percent}% on the first delivery: {first_vat}")
    try:
        add(deliveries[0], to_money("640.00", "EUR"))
    except ValueError as error:
        print(f"£412.50 + €640.00: {error}")
