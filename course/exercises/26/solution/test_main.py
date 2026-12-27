"""Tests for step 2.4. They read the invented rate card beside main.py and tiers written in code."""

from datetime import date
from decimal import Decimal

import pytest

from main import Fuel, Tier, bound, fuel_percent, load_card, tier_for, tier_problems

CARD = load_card()


def tiers(*bounds: tuple[int, int | None]) -> list[Tier]:
    return [Tier(over_kg=over, up_to_kg=up_to, price="1.00") for over, up_to in bounds]


# tier_problems: every weight priced exactly once.


def test_the_given_card_prices_every_weight_exactly_once():
    assert tier_problems(CARD.tiers) == []


def test_no_tiers():
    assert tier_problems([]) == ["the card has no tiers."]


def test_a_gap_between_two_tiers():
    assert tier_problems(tiers((0, 250), (300, 500), (500, None))) == [
        "tiers 1 and 2 leave a gap: no price over 250 kg up to 300 kg."
    ]


def test_an_overlap_between_two_tiers():
    assert tier_problems(tiers((0, 250), (200, 500), (500, None))) == [
        "tiers 1 and 2 overlap: both price over 200 kg up to 250 kg."
    ]


def test_a_first_tier_that_does_not_start_at_zero():
    assert tier_problems(tiers((100, 250), (250, None))) == [
        "tier 1 starts over 100 kg, so weights up to 100 kg have no price."
    ]


def test_an_upper_bound_that_is_not_above_the_lower_bound():
    assert tier_problems(tiers((0, 250), (250, 250), (250, None))) == ["tier 2: up to 250 kg is not above over 250 kg."]


def test_an_open_tier_that_is_not_the_last():
    assert tier_problems(tiers((0, 250), (250, None), (500, None))) == [
        "tier 2 has no upper bound, but tier 3 comes after it."
    ]


def test_a_last_tier_with_an_upper_bound():
    assert tier_problems(tiers((0, 250), (250, 500))) == [
        "the last tier ends at 500 kg, so heavier weights have no price."
    ]


def test_one_open_tier_from_zero_is_a_whole_card():
    assert tier_problems(tiers((0, None))) == []


def test_every_problem_in_order():
    assert tier_problems(tiers((50, 40), (60, 100), (90, 200))) == [
        "tier 1 starts over 50 kg, so weights up to 50 kg have no price.",
        "tier 1: up to 40 kg is not above over 50 kg.",
        "tiers 1 and 2 leave a gap: no price over 40 kg up to 60 kg.",
        "tiers 2 and 3 overlap: both price over 90 kg up to 100 kg.",
        "the last tier ends at 200 kg, so heavier weights have no price.",
    ]


def test_tiers_are_checked_in_the_order_the_card_lists_them():
    assert tier_problems(tiers((250, None), (0, 250))) == [
        "tier 1 starts over 250 kg, so weights up to 250 kg have no price.",
        "tier 1 has no upper bound, but tier 2 comes after it.",
        "the last tier ends at 250 kg, so heavier weights have no price.",
    ]


# tier_for: over the lower bound, up to and including the upper bound.


@pytest.mark.parametrize(
    ("kg", "price"),
    [
        (1, "140.00"),
        (250, "140.00"),
        (251, "240.00"),
        (500, "240.00"),
        (501, "295.00"),
        (650, "295.00"),
        (651, "388.00"),
        (800, "388.00"),
        (801, "412.50"),
        (850, "412.50"),
        (851, "455.00"),
        (1000, "455.00"),
        (1001, "820.00"),
        (2000, "820.00"),
        (2001, "1104.50"),
        (2500, "1104.50"),
        (2501, "1450.00"),
        (40000, "1450.00"),
    ],
)
def test_a_weight_on_a_bound_is_in_the_tier_below_it(kg: int, price: str):
    assert tier_for(CARD, kg).price == price


@pytest.mark.parametrize("kg", [0, -5])
def test_a_weight_no_tier_prices_is_refused(kg: int):
    with pytest.raises(ValueError, match=f"no tier of Acme Haulage's card 2026-10 prices {kg} kg"):
        tier_for(CARD, kg)


def test_a_weight_above_a_closed_last_tier_is_refused():
    card = CARD.model_copy(update={"tiers": tiers((0, 250))})
    with pytest.raises(ValueError):
        tier_for(card, 251)


def test_the_first_tier_that_fits_is_used_in_the_cards_order():
    card = CARD.model_copy(update={"tiers": [*tiers((0, 250)), Tier(over_kg=0, up_to_kg=500, price="9.00")]})
    assert tier_for(card, 100).price == "1.00"


# fuel_percent: the latest surcharge on or before the delivery.


@pytest.mark.parametrize(
    ("day", "percent"),
    [
        (date(2026, 10, 5), "9.0"),
        (date(2026, 10, 11), "9.0"),
        (date(2026, 10, 12), "9.5"),
        (date(2026, 10, 25), "9.5"),
        (date(2026, 10, 26), "10.0"),
        (date(2026, 11, 1), "10.0"),
        (date(2026, 11, 2), "9.5"),
        (date(2027, 1, 4), "9.5"),
    ],
)
def test_a_surcharge_applies_from_its_monday_until_the_next(day: date, percent: str):
    assert fuel_percent(CARD, day) == Decimal(percent)


def test_the_surcharges_may_come_in_any_order():
    card = CARD.model_copy(update={"fuel": list(reversed(CARD.fuel))})
    assert fuel_percent(card, date(2026, 10, 27)) == Decimal("10.0")


def test_a_delivery_before_every_surcharge_is_refused():
    with pytest.raises(ValueError, match="no fuel surcharge on Acme Haulage's card 2026-10 for 2026-10-04"):
        fuel_percent(CARD, date(2026, 10, 4))


def test_one_surcharge_applies_to_every_later_day():
    card = CARD.model_copy(update={"fuel": [Fuel(from_day=date(2026, 1, 5), percent=Decimal("11"))]})
    assert fuel_percent(card, date(2026, 12, 31)) == Decimal("11")


# The given card.


def test_the_agreed_fees_are_listed_by_name():
    assert CARD.fees == {"tail lift": "45.00", "two-person delivery": "35.00", "detention per hour": "60.00"}


def test_a_bound_reads_as_a_person_says_it():
    assert bound(CARD.tiers[1]) == "over 250 kg up to 500 kg"
    assert bound(CARD.tiers[-1]) == "over 2500 kg"


def test_the_card_prices_the_october_lines_of_modules_0_and_1():
    # Step 0.2's and step 1.1's Acme Haulage deliveries, by chargeable weight.
    assert [tier_for(CARD, kg).price for kg in (820, 760, 610, 900)] == ["412.50", "388.00", "295.00", "455.00"]
    assert fuel_percent(CARD, date(2026, 10, 6)) == Decimal("9.0")
