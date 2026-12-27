"""Step 2.3: weights in one unit, and the chargeable weight a carrier prices by.

Acme Haulage prices a consignment by its chargeable weight: the larger of what it weighs and what it would weigh if
its space were filled at the carrier's agreed density, its volumetric weight. A light, bulky pallet takes the space of
a heavy one, so it is priced like one. The consignment file gives some weights in kilograms and some in tonnes, and
every pallet's size in centimetres. Every consignment is invented. Run it with `python main.py`.
"""

import csv
import math
import re
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent

WeightUnit = Literal["kg", "t"]
# Kilograms in one unit: kg is a kilogram, t a tonne of 1,000 kg (step 0.1 names the units).
KG_IN = {"kg": Decimal(1), "t": Decimal(1000)}
# Acme Haulage's volumetric divisor, from its rate card: cubic centimetres per kilogram. A space of 3,000 cm³ counts as
# 1 kg, so a full cubic metre (1,000,000 cm³) counts as 333.33 kg. Invented, and of the size road carriers use.
DIVISOR_CM3_PER_KG = 3000
# A weight as written: digits, and decimal places after a point if any. No sign and no exponent.
WEIGHT = re.compile(r"[0-9]+(?:\.[0-9]+)?")


class Consignment(BaseModel):
    """One consignment: its weight as written, and the size of each of its pallets. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    consignment_ref: str
    weight: str
    weight_unit: str
    pallets: int
    length_cm: int
    width_cm: int
    height_cm: int


def load_consignments(path: Path = HERE / "consignments.csv") -> list[Consignment]:
    with path.open(encoding="utf-8", newline="") as file:
        return [Consignment.model_validate(row) for row in csv.DictReader(file)]


def to_kg(weight: str, unit: str) -> Decimal:
    """A weight written as text, such as "0.42", in its unit, as exact kilograms: "0.42" "t" is 420 kg.

    Read it with Decimal. A unit that is not in KG_IN raises ValueError: "<unit> is not a known weight unit. Give kg or
    t."; units are exact, as in step 0.1, so "KG" and "tonnes" are refused. A weight that is not a number above zero,
    such as "0", "-820" or "heavy", raises ValueError: "<weight> is not a weight above zero".
    """
    if unit not in KG_IN:
        raise ValueError(f"{unit} is not a known weight unit. Give kg or t.")
    if not WEIGHT.fullmatch(weight) or Decimal(weight) <= 0:
        raise ValueError(f"{weight} is not a weight above zero")
    return Decimal(weight) * KG_IN[unit]


def volumetric_kg(consignment: Consignment, divisor: int = DIVISOR_CM3_PER_KG) -> Decimal:
    """The consignment's volumetric weight in exact kilograms: each pallet's length × width × height in centimetres,
    times the number of pallets, divided by `divisor`, the cubic centimetres that count as 1 kg. Not rounded."""
    space_cm3 = consignment.length_cm * consignment.width_cm * consignment.height_cm * consignment.pallets
    return Decimal(space_cm3) / Decimal(divisor)


def chargeable_kg(actual_kg: Decimal, volumetric: Decimal) -> int:
    """The weight the carrier prices by: the larger of the actual and the volumetric weight, rounded up to the next
    whole kilogram, as Acme Haulage's rate card says. A weight that is already whole stays as it is."""
    return math.ceil(max(actual_kg, volumetric))


if __name__ == "__main__":
    for consignment in load_consignments():
        actual = to_kg(consignment.weight, consignment.weight_unit)
        volume = volumetric_kg(consignment)
        print(
            f"{consignment.consignment_ref}: weighs {actual.normalize():f} kg, volumetric {volume:.2f} kg,"
            f" chargeable {chargeable_kg(actual, volume)} kg"
        )
