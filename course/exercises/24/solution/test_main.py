"""Tests for step 2.3. They read the invented consignments beside main.py and sizes written in code."""

from decimal import Decimal

import pytest

from main import DIVISOR_CM3_PER_KG, Consignment, chargeable_kg, load_consignments, to_kg, volumetric_kg


def pallet(length: int, width: int, height: int, pallets: int = 1) -> Consignment:
    return Consignment(
        consignment_ref="ACM-1",
        weight="1",
        weight_unit="kg",
        pallets=pallets,
        length_cm=length,
        width_cm=width,
        height_cm=height,
    )


# to_kg: one unit.


@pytest.mark.parametrize(
    ("weight", "unit", "kg"),
    [
        ("820", "kg", Decimal("820")),
        ("0.42", "t", Decimal("420")),
        ("1.5355", "t", Decimal("1535.5")),
        ("2", "t", Decimal("2000")),
        ("0.5", "kg", Decimal("0.5")),
    ],
)
def test_a_weight_is_exact_kilograms(weight: str, unit: str, kg: Decimal):
    assert to_kg(weight, unit) == kg


def test_tonnes_are_never_read_as_kilograms():
    assert to_kg("1", "t") == 1000


@pytest.mark.parametrize("unit", ["KG", "tonnes", "T", "lb", ""])
def test_an_unknown_unit_is_refused(unit: str):
    with pytest.raises(ValueError, match="is not a known weight unit. Give kg or t."):
        to_kg("1", unit)


@pytest.mark.parametrize("weight", ["0", "0.000", "-820", "heavy", "NaN", "1e3", ""])
def test_a_weight_that_is_not_above_zero_is_refused(weight: str):
    with pytest.raises(ValueError, match="is not a weight above zero"):
        to_kg(weight, "kg")


def test_the_result_is_a_decimal():
    assert isinstance(to_kg("0.1", "t"), Decimal)


# volumetric_kg: centimetres, pallets and the divisor.


def test_one_pallet_of_a_cubic_metre_and_a_half():
    # 120 × 100 × 150 cm is 1,800,000 cm³, and 1,800,000 / 3,000 is 600 kg.
    assert volumetric_kg(pallet(120, 100, 150)) == Decimal("600")


def test_every_pallet_counts():
    assert volumetric_kg(pallet(120, 100, 110, pallets=2)) == Decimal("880")


def test_the_volumetric_weight_is_not_rounded():
    assert volumetric_kg(pallet(100, 80, 95)) == Decimal(760000) / Decimal(3000)


def test_the_divisor_is_the_one_given():
    assert DIVISOR_CM3_PER_KG == 3000
    assert volumetric_kg(pallet(100, 100, 100), divisor=5000) == Decimal("200")
    assert volumetric_kg(pallet(100, 100, 100)) == Decimal(1000000) / Decimal(3000)


def test_each_dimension_counts():
    assert volumetric_kg(pallet(60, 100, 150)) == Decimal("300")
    assert volumetric_kg(pallet(120, 50, 150)) == Decimal("300")
    assert volumetric_kg(pallet(120, 100, 75)) == Decimal("300")


# chargeable_kg: the larger, rounded up.


def test_a_heavy_pallet_is_priced_by_its_weight():
    assert chargeable_kg(Decimal("820"), Decimal("320")) == 820


def test_a_bulky_pallet_is_priced_by_its_space():
    assert chargeable_kg(Decimal("420"), Decimal("600")) == 600


@pytest.mark.parametrize(
    ("actual", "volume", "kg"),
    [("1535.5", "480", 1536), ("240", "253.3333", 254), ("100.01", "0", 101), ("99.99", "100", 100), ("7", "7", 7)],
)
def test_the_chargeable_weight_is_rounded_up_to_a_whole_kilogram(actual: str, volume: str, kg: int):
    assert chargeable_kg(Decimal(actual), Decimal(volume)) == kg


def test_the_chargeable_weight_is_a_whole_number():
    assert type(chargeable_kg(Decimal("1.2"), Decimal("1"))) is int


# The given consignments, end to end.


def test_the_given_consignments():
    results = [chargeable_kg(to_kg(item.weight, item.weight_unit), volumetric_kg(item)) for item in load_consignments()]
    assert results == [820, 600, 1536, 880, 254]
