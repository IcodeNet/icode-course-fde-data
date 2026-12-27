"""Tests for step 2.5. They read the invented invoice and rate card beside main.py, and lines written in code."""

from datetime import date

import pytest

from main import Line, Money, agreed_price, check_invoice, load_card, load_lines

CARD = load_card()
LINES = load_lines()


def gbp(minor: int) -> Money:
    return Money(minor=minor, currency="GBP")


def line(charge: str, billed: str, kg: int | None = None, quantity: int = 1, day: date = date(2026, 10, 27)) -> Line:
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
        currency="GBP",
    )


# agreed_price: a delivery.


def test_a_delivery_is_priced_by_its_tier():
    priced = agreed_price(line("delivery", "142.50", kg=820), CARD)
    assert priced.agreed == gbp(14250)
    assert priced.steps == ["820 kg is in the tier over 500 kg up to 1000 kg: £142.50"]
    assert priced.difference == gbp(0)


def test_a_delivery_on_a_tiers_bound_is_priced_in_the_tier_below():
    priced = agreed_price(line("delivery", "142.50", kg=500), CARD)
    assert priced.agreed == gbp(9500)
    assert priced.difference == gbp(4750)


def test_a_delivery_without_a_weight_is_refused():
    with pytest.raises(ValueError, match="line 1: a delivery needs a chargeable weight"):
        agreed_price(line("delivery", "68.00"), CARD)


# agreed_price: a fuel surcharge.


def test_a_fuel_surcharge_is_a_share_of_the_agreed_delivery_price():
    priced = agreed_price(line("fuel surcharge", "18.53", kg=820), CARD)
    assert priced.agreed == gbp(1853)
    assert priced.steps == [
        "the agreed delivery price for 820 kg: £142.50",
        "the fuel surcharge for a delivery on 2026-10-27: 13.0%",
        "13.0% of £142.50 is 1852.5 pence, rounded half up: £18.53",
    ]


def test_a_fuel_surcharge_is_never_a_share_of_what_was_billed():
    # The carrier billed the delivery at £142.50; the agreed delivery price for 500 kg is £95.00.
    priced = agreed_price(line("fuel surcharge", "18.53", kg=500, day=date(2026, 10, 23)), CARD)
    assert priced.agreed == gbp(1188)
    assert priced.difference == gbp(665)


def test_a_fuel_surcharge_takes_the_week_of_its_delivery():
    friday = agreed_price(line("fuel surcharge", "0.00", kg=820, day=date(2026, 10, 23)), CARD)
    monday = agreed_price(line("fuel surcharge", "0.00", kg=820, day=date(2026, 10, 26)), CARD)
    assert (friday.agreed, monday.agreed) == (gbp(1781), gbp(1853))


def test_a_fuel_surcharge_without_a_weight_is_refused():
    with pytest.raises(ValueError, match="a fuel surcharge needs a chargeable weight"):
        agreed_price(line("fuel surcharge", "18.53"), CARD)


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
    assert agreed_price(line("delivery", "60.00", kg=240), CARD).difference == gbp(-800)


# check_invoice: every line, the differences and the totals.


def test_the_invoice_is_checked_line_by_line():
    result = check_invoice(LINES, CARD)
    assert [item.agreed.minor for item in result.priced] == [14250, 1853, 9500, 1188, 23800, 4500, 0, 12000, 6800]
    assert [item.line.line_no for item in result.differences] == [3, 4, 7, 8]
    assert [item.difference.minor for item in result.differences] == [4750, 665, 1200, 3000]


def test_the_invoices_totals():
    result = check_invoice(LINES, CARD)
    assert (result.billed, result.agreed, result.difference) == (gbp(83506), gbp(73891), gbp(9615))


def test_an_invoice_that_keeps_the_card_has_no_differences():
    result = check_invoice([line("delivery", "68.00", kg=240), line("tail lift", "45.00")], CARD)
    assert result.differences == []
    assert result.difference == gbp(0)


def test_an_undercharged_line_is_a_difference_too():
    result = check_invoice([line("delivery", "60.00", kg=240), line("tail lift", "45.00")], CARD)
    assert [item.difference.minor for item in result.differences] == [-800]
    assert result.difference == gbp(-800)


def test_an_empty_invoice():
    result = check_invoice([], CARD)
    assert (result.priced, result.differences, result.billed, result.difference) == ([], [], gbp(0), gbp(0))
