"""Step 2.5: the agreed price of one invoice line, explained step by step, and what the carrier billed above it.

Steps 2.1 to 2.4 give exact money, chargeable weights and the rate card as data. This step puts them together for
Acme Haulage's invoice INV-7201: for each line, the price the rate card gives, every step that led to it in words a
finance team can check, and the difference from what the carrier billed. A fee that is not on the card was never
agreed, so its agreed price is nothing. Every line and price is invented. Run it with `python main.py`.
"""

import csv
import json
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent

Currency = Literal["GBP", "EUR"]
# An amount as a carrier writes it, as in step 2.1: an optional minus, digits with commas between thousands or none,
# and up to two decimal places.
AMOUNT = re.compile(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?")


class Money(BaseModel):
    """Whole pence and the currency, as in step 2.1. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    minor: int
    currency: Currency

    def __str__(self) -> str:
        sign = "-" if self.minor < 0 else ""
        amount = abs(self.minor)
        symbol = {"GBP": "£", "EUR": "€"}.get(self.currency, f"{self.currency} ")
        return f"{sign}{symbol}{amount // 100:,}.{amount % 100:02d}"


class Tier(BaseModel):
    """One weight tier: chargeable weights over `over_kg` and up to and including `up_to_kg`. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    over_kg: int
    # None: no upper bound. Only the last tier may have none.
    up_to_kg: int | None
    # The price for a delivery in this tier, as written on the card, such as "95.00".
    price: str


class Fuel(BaseModel):
    """One fuel surcharge: a percentage of the delivery price, for deliveries from `from_day`. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    from_day: date
    percent: Decimal


class RateCard(BaseModel):
    """A carrier's rate card. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    about: str = ""
    carrier: str
    version: str
    currency: Currency
    tiers: list[Tier]
    fuel: list[Fuel]
    # Each extra fee agreed, by name, and its price as written. A fee that is not here was never agreed.
    fees: dict[str, str]


def load_card(path: Path = HERE / "rate_card.json") -> RateCard:
    data = json.loads(path.read_text(encoding="utf-8"))
    data["about"] = data.pop("_about", "")
    return RateCard.model_validate(data)


class Line(BaseModel):
    """One line of a carrier's invoice. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    carrier: str
    invoice_no: str
    line_no: int
    consignment_ref: str
    # "delivery", "fuel surcharge", or the name of an extra fee, such as "tail lift".
    charge: str
    # How many of the fee: 2 hours of detention. 1 for a delivery and a fuel surcharge.
    quantity: int
    # The chargeable weight from step 2.3, for a delivery and its fuel surcharge; None for a fee.
    chargeable_kg: int | None
    delivered_on: date
    billed: str
    currency: Currency


class Priced(BaseModel):
    """One line with its agreed price, how the price was reached, and the difference. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    line: Line
    agreed: Money
    # Each step to the agreed price, in words a finance team can check.
    steps: list[str]
    # What the carrier billed minus the agreed price: above zero is an overcharge, below zero an undercharge.
    difference: Money


class Check(BaseModel):
    """An invoice checked line by line against the rate card. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    priced: list[Priced]
    # Only the lines whose difference is not zero, in the order of the invoice.
    differences: list[Priced]
    billed: Money
    agreed: Money
    # billed minus agreed, for the whole invoice.
    difference: Money


def load_lines(path: Path = HERE / "invoice.csv") -> list[Line]:
    with path.open(encoding="utf-8", newline="") as file:
        rows = [{**row, "chargeable_kg": row["chargeable_kg"] or None} for row in csv.DictReader(file)]
    return [Line.model_validate(row) for row in rows]


def to_money(amount: str, currency: Currency) -> Money:
    """An amount written as text, as whole pence (or cents) with its currency, read exactly, as step 2.1 reads it.
    Given. Text that is not an amount with at most two decimal places raises ValueError."""
    if not AMOUNT.fullmatch(amount):
        raise ValueError(f"{amount!r} is not an amount with at most two decimal places")
    # 100 minor units to the major one holds for GBP and EUR, the two currencies of this course (step 2.1).
    return Money(minor=int(Decimal(amount.replace(",", "")) * 100), currency=currency)


def half_up(exact: Decimal) -> int:
    """Exact pence rounded to whole pence, half up, as Acme Haulage's card rounds each line. Given."""
    return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def bound(tier: Tier) -> str:
    """A tier's bounds as a person reads them: "over 250 kg up to 500 kg", or "over 2000 kg". Given."""
    return f"over {tier.over_kg} kg" + ("" if tier.up_to_kg is None else f" up to {tier.up_to_kg} kg")


def tier_problems(tiers: list[Tier]) -> list[str]:
    """What stops `tiers`, in the order the card lists them, from pricing every weight exactly once, as in step
    2.4. Given.

    Tiers are numbered from 1. One line per problem, in this order:

    - No tiers: "the card has no tiers." and nothing else.
    - The first tier's lower bound is not 0: "tier 1 starts over <n> kg, so weights up to <n> kg have no price."
    - Then for each tier in order:
      - an upper bound that is not above its lower bound: "tier <i>: up to <u> kg is not above over <o> kg."
      - no upper bound on a tier that is not the last: "tier <i> has no upper bound, but tier <i+1> comes after it."
      - otherwise, against the next tier: a gap, "tiers <i> and <i+1> leave a gap: no price over <u> kg up to <o>
        kg.", or an overlap, "tiers <i> and <i+1> overlap: both price over <o> kg up to <u> kg.", where <u> is tier
        i's upper bound and <o> is tier i+1's lower bound.
    - The last tier has an upper bound: "the last tier ends at <u> kg, so heavier weights have no price."

    An empty list means every chargeable weight above 0 kg has exactly one price.
    """
    if not tiers:
        return ["the card has no tiers."]
    problems: list[str] = []
    if tiers[0].over_kg != 0:
        start = tiers[0].over_kg
        problems.append(f"tier 1 starts over {start} kg, so weights up to {start} kg have no price.")
    for number, tier in enumerate(tiers, start=1):
        if tier.up_to_kg is not None and tier.up_to_kg <= tier.over_kg:
            problems.append(f"tier {number}: up to {tier.up_to_kg} kg is not above over {tier.over_kg} kg.")
        if number == len(tiers):
            continue
        following = tiers[number]
        if tier.up_to_kg is None:
            problems.append(f"tier {number} has no upper bound, but tier {number + 1} comes after it.")
        elif following.over_kg > tier.up_to_kg:
            problems.append(
                f"tiers {number} and {number + 1} leave a gap: no price over {tier.up_to_kg} kg up to"
                f" {following.over_kg} kg."
            )
        elif following.over_kg < tier.up_to_kg:
            problems.append(
                f"tiers {number} and {number + 1} overlap: both price over {following.over_kg} kg up to"
                f" {tier.up_to_kg} kg."
            )
    if tiers[-1].up_to_kg is not None:
        problems.append(f"the last tier ends at {tiers[-1].up_to_kg} kg, so heavier weights have no price.")
    return problems


def tier_for(card: RateCard, kg: int) -> Tier:
    """The tier that prices a chargeable weight of `kg`, as in step 2.4. Given.

    Over its lower bound and up to and including its upper bound.

    500 kg is in the tier "over 250 kg up to 500 kg", and 501 kg in the next one. A weight that no tier prices raises
    ValueError: "no tier of <carrier>'s card <version> prices <kg> kg".
    """
    for tier in card.tiers:
        if tier.over_kg < kg and (tier.up_to_kg is None or kg <= tier.up_to_kg):
            return tier
    raise ValueError(f"no tier of {card.carrier}'s card {card.version} prices {kg} kg")


def fuel_percent(card: RateCard, delivered_on: date) -> Decimal:
    """The fuel surcharge for a delivery on `delivered_on`, as in step 2.4. Given.

    The surcharge with the latest from_day on or before it.

    A surcharge applies from its from_day, so a delivery on that Monday takes the new one. The list may come in any
    order. A delivery before every surcharge raises ValueError: "no fuel surcharge on <carrier>'s card <version> for
    <day>".
    """
    earlier = [fuel for fuel in card.fuel if fuel.from_day <= delivered_on]
    if not earlier:
        raise ValueError(f"no fuel surcharge on {card.carrier}'s card {card.version} for {delivered_on.isoformat()}")
    return max(earlier, key=lambda fuel: fuel.from_day).percent


def agreed_price(line: Line, card: RateCard) -> Priced:
    """The price the rate card gives for `line`, with every step, and what was billed above it.

    - delivery: the price of the tier for the line's chargeable weight. One step:
      "<kg> kg is in the tier <bound(tier)>: <price>".
    - fuel surcharge: the surcharge for the delivery date, as a percentage of the agreed delivery price for the same
      chargeable weight (never of what was billed), rounded half up to whole pence. Three steps:
      "the agreed delivery price for <kg> kg: <price>",
      "the fuel surcharge for a delivery on <YYYY-MM-DD>: <percent>%",
      "<percent>% of <price> is <exact> pence, rounded half up: <agreed>".
    - a fee on the card: its price times the quantity. One step: "<name> is agreed at <price> × <quantity>: <agreed>".
    - a fee that is not on the card: nothing, because nothing was agreed. One step:
      "<name> is not on the rate card, so nothing was agreed for it: <zero>".

    Prices print as Money does, such as "£412.50". The difference is billed minus agreed. These lines raise
    ValueError before anything is priced:

    - a line billed in another currency than the card's: "line <n> is billed in <currency>, but the card prices in
      <card's currency>: convert it first, as step 2.2 does";
    - a delivery or a fuel surcharge with no chargeable weight: "line <n>: a <charge> needs a chargeable weight";
    - a delivery or a fuel surcharge with a quantity other than 1: "line <n>: a <charge> has a quantity of 1".
    """
    currency = card.currency
    if line.currency != currency:
        raise ValueError(
            f"line {line.line_no} is billed in {line.currency}, but the card prices in {currency}:"
            " convert it first, as step 2.2 does"
        )
    steps: list[str] = []
    if line.charge in ("delivery", "fuel surcharge"):
        if line.chargeable_kg is None:
            raise ValueError(f"line {line.line_no}: a {line.charge} needs a chargeable weight")
        if line.quantity != 1:
            raise ValueError(f"line {line.line_no}: a {line.charge} has a quantity of 1")
        tier = tier_for(card, line.chargeable_kg)
        delivery = to_money(tier.price, currency)
        if line.charge == "delivery":
            agreed = delivery
            steps.append(f"{line.chargeable_kg} kg is in the tier {bound(tier)}: {delivery}")
        else:
            percent = fuel_percent(card, line.delivered_on)
            exact = Decimal(delivery.minor) * percent / 100
            agreed = Money(minor=half_up(exact), currency=currency)
            steps.append(f"the agreed delivery price for {line.chargeable_kg} kg: {delivery}")
            steps.append(f"the fuel surcharge for a delivery on {line.delivered_on.isoformat()}: {percent}%")
            steps.append(f"{percent}% of {delivery} is {exact} pence, rounded half up: {agreed}")
    elif line.charge in card.fees:
        price = to_money(card.fees[line.charge], currency)
        agreed = Money(minor=price.minor * line.quantity, currency=currency)
        steps.append(f"{line.charge} is agreed at {price} × {line.quantity}: {agreed}")
    else:
        agreed = Money(minor=0, currency=currency)
        steps.append(f"{line.charge} is not on the rate card, so nothing was agreed for it: {agreed}")
    billed = to_money(line.billed, line.currency)
    difference = Money(minor=billed.minor - agreed.minor, currency=currency)
    return Priced(line=line, agreed=agreed, steps=steps, difference=difference)


def check_invoice(lines: list[Line], card: RateCard) -> Check:
    """Every line priced with `agreed_price`, the lines whose difference is not zero, and the invoice's totals:
    billed, agreed and their difference, each the sum of the lines'.

    A card whose tiers have a problem (`tier_problems`) prices nothing: raise ValueError, "the card <version> cannot
    price anything: <its first problem>", before any line is priced.
    """
    problems = tier_problems(card.tiers)
    if problems:
        raise ValueError(f"the card {card.version} cannot price anything: {problems[0]}")
    priced = [agreed_price(line, card) for line in lines]
    currency = card.currency
    billed = sum(to_money(item.line.billed, item.line.currency).minor for item in priced)
    agreed = sum(item.agreed.minor for item in priced)
    return Check(
        priced=priced,
        differences=[item for item in priced if item.difference.minor != 0],
        billed=Money(minor=billed, currency=currency),
        agreed=Money(minor=agreed, currency=currency),
        difference=Money(minor=billed - agreed, currency=currency),
    )


if __name__ == "__main__":
    card = load_card()
    result = check_invoice(load_lines(), card)
    for item in result.priced:
        line = item.line
        billed = to_money(line.billed, line.currency)
        print(f"line {line.line_no}, {line.consignment_ref}, {line.charge}: billed {billed}, agreed {item.agreed}")
        for step in item.steps:
            print(f"    {step}")
    print(f"Billed {result.billed}, agreed {result.agreed}: {result.difference} above the rate card,")
    print(f"on {len(result.differences)} of {len(result.priced)} lines.")
