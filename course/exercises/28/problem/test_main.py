"""Tests for step 2.5. They read the invented invoice and rate card beside main.py, and lines written in code."""

from datetime import date

import pytest

from main import Line, Money, Tier, agreed_price, check_invoice, load_card, load_lines, to_money

CARD = load_card()
LINES = load_lines()


def gbp(minor: int) -> Money:
    return Money(minor=minor, currency="GBP")


def line(
    charge: str,
    billed: str,
    kg: int | None = None,
    quantity: int = 1,
    day: date = date(2026, 10, 23),
    currency: str = "GBP",
) -> Line:
    return Line(
        carrier="Acme Haulage",
        invoice_no="INV-1",
        line_no=1,
        consignment_ref="ACM-1",
        charge=charge,
        quantity=quantity,
        chargeable_kg=kg,
        delivered_on=day,
        billed=billed,
        currency=currency,
    )


# agreed_price: a delivery.


def test_a_delivery_is_priced_by_its_tier():
    priced = agreed_price(line("delivery", "412.50", kg=820), CARD)
    assert priced.agreed == gbp(41250)
    assert priced.steps == ["820 kg is in the tier over 800 kg up to 850 kg: £412.50"]
    assert priced.difference == gbp(0)


def test_a_delivery_on_a_tiers_bound_is_priced_in_the_tier_below():
    priced = agreed_price(line("delivery", "295.00", kg=500), CARD)
    assert priced.agreed == gbp(24000)
    assert priced.difference == gbp(5500)


def test_a_delivery_without_a_weight_is_refused():
    with pytest.raises(ValueError, match="line 1: a delivery needs a chargeable weight"):
        agreed_price(line("delivery", "140.00"), CARD)


# agreed_price: a fuel surcharge.


def test_a_fuel_surcharge_is_a_share_of_the_agreed_delivery_price():
    priced = agreed_price(line("fuel surcharge", "39.19", kg=820), CARD)
    assert priced.agreed == gbp(3919)
    assert priced.steps == [
        "the agreed delivery price for 820 kg: £412.50",
        "the fuel surcharge for a delivery on 2026-10-23: 9.5%",
        "9.5% of £412.50 is 3918.75 pence, rounded half up: £39.19",
    ]


def test_a_fuel_surcharge_is_never_a_share_of_what_was_billed():
    # The carrier billed the delivery at £295.00; the agreed delivery price for 500 kg is £240.00.
    priced = agreed_price(line("fuel surcharge", "29.50", kg=500), CARD)
    assert priced.agreed == gbp(2280)
    assert priced.difference == gbp(670)


def test_a_fuel_surcharge_takes_the_week_of_its_delivery():
    friday = agreed_price(line("fuel surcharge", "0.00", kg=820, day=date(2026, 10, 23)), CARD)
    monday = agreed_price(line("fuel surcharge", "0.00", kg=820, day=date(2026, 10, 26)), CARD)
    assert (friday.agreed, monday.agreed) == (gbp(3919), gbp(4125))


def test_a_fuel_surcharge_without_a_weight_is_refused():
    with pytest.raises(ValueError, match="a fuel surcharge needs a chargeable weight"):
        agreed_price(line("fuel surcharge", "39.19"), CARD)


# agreed_price: fees.


def test_a_fee_on_the_card_is_its_price_times_the_quantity():
    priced = agreed_price(line("detention per hour", "150.00", quantity=2), CARD)
    assert priced.agreed == gbp(12000)
    assert priced.steps == ["detention per hour is agreed at £60.00 × 2: £120.00"]
    assert priced.difference == gbp(3000)


def test_a_fee_that_is_not_on_the_card_is_agreed_at_nothing():
    priced = agreed_price(line("pallet wrap", "12.00"), CARD)
    assert priced.agreed == gbp(0)
    assert priced.steps == ["pallet wrap is not on the rate card, so nothing was agreed for it: £0.00"]
    assert priced.difference == gbp(1200)


def test_fee_names_are_compared_exactly():
    assert agreed_price(line("Tail lift", "45.00"), CARD).agreed == gbp(0)


def test_a_line_billed_below_the_card_has_a_negative_difference():
    assert agreed_price(line("delivery", "130.00", kg=240), CARD).difference == gbp(-1000)


# check_invoice: every line, the differences and the totals.


def test_the_invoice_is_checked_line_by_line():
    result = check_invoice(LINES, CARD)
    assert [item.agreed.minor for item in result.priced] == [41250, 3919, 24000, 2280, 82000, 4500, 0, 12000, 14000]
    assert [item.line.line_no for item in result.differences] == [3, 4, 7, 8]
    assert [item.difference.minor for item in result.differences] == [5500, 670, 1200, 3000]


def test_the_invoices_totals():
    result = check_invoice(LINES, CARD)
    assert (result.billed, result.agreed, result.difference) == (gbp(194319), gbp(183949), gbp(10370))


def test_an_invoice_that_keeps_the_card_has_no_differences():
    result = check_invoice([line("delivery", "140.00", kg=240), line("tail lift", "45.00")], CARD)
    assert result.differences == []
    assert result.difference == gbp(0)


def test_an_undercharged_line_is_a_difference_too():
    result = check_invoice([line("delivery", "130.00", kg=240), line("tail lift", "45.00")], CARD)
    assert [item.difference.minor for item in result.differences] == [-1000]
    assert result.difference == gbp(-1000)


def test_an_empty_invoice():
    result = check_invoice([], CARD)
    assert (result.priced, result.differences, result.billed, result.difference) == ([], [], gbp(0), gbp(0))


# Currencies, quantities and the card itself are checked before anything is priced.


def test_a_line_in_another_currency_is_refused():
    with pytest.raises(ValueError, match="line 1 is billed in EUR, but the card prices in GBP: convert it first"):
        agreed_price(line("delivery", "412.50", kg=820, currency="EUR"), CARD)


def test_an_invoice_with_a_line_in_another_currency_is_refused():
    with pytest.raises(ValueError, match="billed in EUR"):
        check_invoice([line("delivery", "412.50", kg=820), line("tail lift", "45.00", currency="EUR")], CARD)


@pytest.mark.parametrize("charge", ["delivery", "fuel surcharge"])
def test_a_delivery_or_surcharge_has_a_quantity_of_one(charge: str):
    with pytest.raises(ValueError, match=f"line 1: a {charge} has a quantity of 1"):
        agreed_price(line(charge, "825.00", kg=820, quantity=2), CARD)


def test_a_card_whose_tiers_overlap_prices_nothing():
    overlapping = [Tier(over_kg=0, up_to_kg=500, price="240.00"), Tier(over_kg=250, up_to_kg=None, price="1.00")]
    card = CARD.model_copy(update={"tiers": overlapping})
    with pytest.raises(ValueError, match="the card 2026-10 cannot price anything: tiers 1 and 2 overlap"):
        check_invoice([line("delivery", "240.00", kg=300)], card)


@pytest.mark.parametrize("text", ["1.230", "1e2", " 12.00", "abc"])
def test_the_given_to_money_is_as_strict_as_step_2_1s(text: str):
    with pytest.raises(ValueError):
        to_money(text, "GBP")
