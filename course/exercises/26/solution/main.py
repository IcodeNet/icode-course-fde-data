"""Step 2.4: the rate card as data, checked before anything is priced with it.

Acme Haulage's rate card lives in a PDF that finance reads by eye. Here it is a file both sides agree: weight tiers
with exact bounds, a fuel surcharge that changes each Monday, and the list of extra fees agreed. Before the card
prices a line, a check makes sure its tiers leave no weight unpriced and price none twice. Every price is invented.
Run it with `python main.py`.
"""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent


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


def bound(tier: Tier) -> str:
    """A tier's bounds as a person reads them: "over 250 kg up to 500 kg", or "over 2000 kg". Given."""
    return f"over {tier.over_kg} kg" + ("" if tier.up_to_kg is None else f" up to {tier.up_to_kg} kg")


def tier_problems(tiers: list[Tier]) -> list[str]:
    """What stops `tiers`, in the order the card lists them, from pricing every weight exactly once.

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
    """The tier that prices a chargeable weight of `kg`: over its lower bound and up to and including its upper bound.

    500 kg is in the tier "over 250 kg up to 500 kg", and 501 kg in the next one. A weight that no tier prices raises
    ValueError: "no tier of <carrier>'s card <version> prices <kg> kg".
    """
    for tier in card.tiers:
        if tier.over_kg < kg and (tier.up_to_kg is None or kg <= tier.up_to_kg):
            return tier
    raise ValueError(f"no tier of {card.carrier}'s card {card.version} prices {kg} kg")


def fuel_percent(card: RateCard, delivered_on: date) -> Decimal:
    """The fuel surcharge for a delivery on `delivered_on`: the surcharge with the latest from_day on or before it.

    A surcharge applies from its from_day, so a delivery on that Monday takes the new one. The list may come in any
    order. A delivery before every surcharge raises ValueError: "no fuel surcharge on <carrier>'s card <version> for
    <day>".
    """
    earlier = [fuel for fuel in card.fuel if fuel.from_day <= delivered_on]
    if not earlier:
        raise ValueError(f"no fuel surcharge on {card.carrier}'s card {card.version} for {delivered_on.isoformat()}")
    return max(earlier, key=lambda fuel: fuel.from_day).percent


if __name__ == "__main__":
    card = load_card()
    print(f"{card.carrier}, rate card {card.version}:")
    problems = tier_problems(card.tiers)
    for line in problems or ["the tiers price every weight exactly once."]:
        print(f"  {line}")
    if problems:
        # A card with a problem prices nothing: it goes back to the people who agreed it.
        raise SystemExit(1)
    for kg in (250, 251, 500, 1000, 2400):
        tier = tier_for(card, kg)
        print(f"  {kg} kg: {bound(tier)}, £{tier.price}")
    for day in (date(2026, 10, 23), date(2026, 10, 26), date(2026, 11, 1)):
        print(f"  fuel surcharge for a delivery on {day:%a %d %b}: {fuel_percent(card, day)}%")
    print("  agreed fees:", ", ".join(f"{name} £{price}" for name, price in card.fees.items()))
