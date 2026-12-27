"""Step 2.5: the agreed price of one invoice line, explained step by step, and what the carrier billed above it.

Steps 2.1 to 2.4 give exact money, chargeable weights and the rate card as data. This step puts them together for
Acme Haulage's invoice INV-7201: for each line, the price the rate card gives, every step that led to it in words a
finance team can check, and the difference from what the carrier billed. A fee that is not on the card was never
agreed, so its agreed price is nothing. Every line and price is invented. Run it with `python main.py`.
"""

import csv
import json
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent


class Money(BaseModel):
    """Whole pence and the currency, as in step 2.1. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    minor: int
    currency: str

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
    currency: str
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
    currency: str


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


def to_money(amount: str, currency: str) -> Money:
    """An amount written as text, in whole pence, read exactly, as step 2.1 writes it. Given."""
    exact = Decimal(amount.replace(",", "")) * 100
    if exact != exact.to_integral_value():
        raise ValueError(f"{amount!r} is not a whole number of pence")
    return Money(minor=int(exact), currency=currency)


def half_up(exact: Decimal) -> int:
    """Exact pence rounded to whole pence, half up, as Acme Haulage's card rounds each line. Given."""
    return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def bound(tier: Tier) -> str:
    """A tier's bounds as a person reads them: "over 250 kg up to 500 kg", or "over 2000 kg". Given."""
    return f"over {tier.over_kg} kg" + ("" if tier.up_to_kg is None else f" up to {tier.up_to_kg} kg")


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

    Prices print as Money does, such as "£142.50". The difference is billed minus agreed. A delivery or a fuel
    surcharge with no chargeable weight raises ValueError: "line <n>: a <charge> needs a chargeable weight".
    """
    currency = card.currency
    steps: list[str] = []
    if line.charge in ("delivery", "fuel surcharge"):
        if line.chargeable_kg is None:
            raise ValueError(f"line {line.line_no}: a {line.charge} needs a chargeable weight")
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
    billed, agreed and their difference, each the sum of the lines'."""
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
