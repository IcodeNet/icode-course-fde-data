"""Step 2.2: convert each euro amount at the exchange rate of its own date, and keep that date beside the result.

Acme Euro Transport invoices in euros. acme-logistics reports in pounds, so every euro line is converted, and the
question is: at which rate? Today's rate makes October's invoice change every time the report runs. The rate of the
invoice date is the rule the finance team agreed, and an invoice dated on a Saturday takes the last rate before it,
never Monday's. Every rate is invented, not a real market rate. Run it with `python main.py`.
"""

import csv
import json
import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent

Currency = Literal["GBP", "EUR"]
# The oldest a rate may be, in days, when a date has none of its own. A weekend is 2 days and a bank holiday weekend 4;
# a gap longer than that means the rates are missing, and a person should look.
MAX_AGE_DAYS = 4
SYMBOLS = {"GBP": "£", "EUR": "€"}
# An amount as a carrier writes it, as in step 2.1: an optional minus, digits with commas between thousands or none,
# and up to two decimal places.
AMOUNT = re.compile(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?")


class Money(BaseModel):
    """Whole pence (or cents) and the currency, as in step 2.1. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    minor: int
    currency: Currency

    def __str__(self) -> str:
        sign = "-" if self.minor < 0 else ""
        amount = abs(self.minor)
        return f"{sign}{SYMBOLS[self.currency]}{amount // 100:,}.{amount % 100:02d}"


class Rate(BaseModel):
    """One published rate: how many pounds one euro bought at the end of `day`. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    day: date
    gbp_per_eur: Decimal


class Converted(BaseModel):
    """An amount converted to pounds, with the rate used and the day it was published. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    original: Money
    gbp: Money
    rate: Decimal
    # The day of the rate used, which may be earlier than the invoice date: kept so that anyone can check it.
    rate_day: date


class Line(BaseModel):
    """One invoice line. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    carrier: str
    invoice_no: str
    line_no: int
    invoice_date: date
    charge: str
    amount: str
    currency: Currency


def load_rates(path: Path = HERE / "rates.json") -> list[Rate]:
    return [Rate.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))["rates"]]


def load_lines(path: Path = HERE / "lines.csv") -> list[Line]:
    with path.open(encoding="utf-8", newline="") as file:
        return [Line.model_validate(row) for row in csv.DictReader(file)]


def to_money(amount: str, currency: Currency) -> Money:
    """An amount written as text, as whole pence (or cents) with its currency, read exactly, as step 2.1 reads it.
    Given. Text that is not an amount with at most two decimal places raises ValueError."""
    if not AMOUNT.fullmatch(amount):
        raise ValueError(f"{amount!r} is not an amount with at most two decimal places")
    # 100 minor units to the major one holds for GBP and EUR, the two currencies of this course (step 2.1).
    return Money(minor=int(Decimal(amount.replace(",", "")) * 100), currency=currency)


def rate_on(rates: list[Rate], day: date) -> Rate:
    """The rate for `day`: the one published on `day`, or else the latest one before it, never one after it.

    `rates` may come in any order. The rate may be at most MAX_AGE_DAYS older than `day`; when there is none that
    recent, raise ValueError: "no EUR to GBP rate on <day> or in the 4 days before it".
    """
    earlier = [rate for rate in rates if day - timedelta(days=MAX_AGE_DAYS) <= rate.day <= day]
    if not earlier:
        raise ValueError(f"no EUR to GBP rate on {day.isoformat()} or in the {MAX_AGE_DAYS} days before it")
    return max(earlier, key=lambda rate: rate.day)


def convert(amount: Money, day: date, rates: list[Rate]) -> Converted:
    """A euro amount in pounds, at the rate for `day` (`rate_on`), rounded to whole pence half up.

    Keep the original amount, the rate and the day the rate was published. An amount that is not in euros raises
    ValueError: "only EUR is converted, not <currency>".
    """
    if amount.currency != "EUR":
        raise ValueError(f"only EUR is converted, not {amount.currency}")
    rate = rate_on(rates, day)
    pence = int((Decimal(amount.minor) * rate.gbp_per_eur).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    return Converted(original=amount, gbp=Money(minor=pence, currency="GBP"), rate=rate.gbp_per_eur, rate_day=rate.day)


if __name__ == "__main__":
    rates = load_rates()
    for line in load_lines():
        label = f"{line.invoice_no} line {line.line_no}, dated {line.invoice_date:%a %d %b %Y}"
        try:
            result = convert(to_money(line.amount, line.currency), line.invoice_date, rates)
        except ValueError as error:
            print(f"{label}: {error}")
            continue
        print(f"{label}: {result.original} at {result.rate} (rate of {result.rate_day:%a %d %b}) = {result.gbp}")
