"""Tests for step 2.1. They read the invented invoice beside main.py and amounts written in code."""

from decimal import Decimal

import pytest

from main import Money, add, invoice_total, load_invoice, round_minor, surcharge, to_money, vat_on_line

GBP = "GBP"

# to_money: text to whole pence, exactly.


@pytest.mark.parametrize(
    ("text", "minor"),
    [
        ("412.50", 41250),
        ("1,204.50", 120450),
        ("4.35", 435),
        ("0.10", 10),
        ("1.1", 110),
        ("7", 700),
        ("-3.10", -310),
        ("1,000,000.01", 100000001),
        ("0.29", 29),
        ("8.20", 820),
        # Too many digits for a float to hold exactly.
        ("123,456,789,012,345.67", 12345678901234567),
    ],
)
def test_an_amount_is_read_as_exact_pence(text: str, minor: int):
    assert to_money(text, GBP) == Money(minor=minor, currency=GBP)


def test_the_currency_is_kept():
    assert to_money("640.00", "EUR") == Money(minor=64000, currency="EUR")


@pytest.mark.parametrize("text", ["41.255", "12O.00", "1e3", "", " 4.35", "4.35 ", "1,20.00", "£4.35", "4,35"])
def test_text_that_is_not_an_amount_of_whole_pence_is_refused(text: str):
    with pytest.raises(ValueError):
        to_money(text, GBP)


def test_every_amount_from_one_penny_to_ten_pounds_is_exact():
    # A float gets some of these wrong by a penny: 4.35, 8.20 and 0.29, among others.
    for minor in range(1, 1001):
        text = f"{minor // 100}.{minor % 100:02d}"
        assert to_money(text, GBP).minor == minor, text


# add: one currency at a time.


def test_two_amounts_in_one_currency_add_up():
    assert add(Money(minor=41250, currency=GBP), Money(minor=3713, currency=GBP)) == Money(minor=44963, currency=GBP)


def test_a_credit_takes_away():
    assert add(Money(minor=500, currency="EUR"), Money(minor=-199, currency="EUR")) == Money(minor=301, currency="EUR")


@pytest.mark.parametrize(("a", "b"), [("GBP", "EUR"), ("EUR", "GBP")])
def test_two_currencies_never_add(a: str, b: str):
    with pytest.raises(ValueError, match=f"cannot add {a} to {b}"):
        add(Money(minor=41250, currency=a), Money(minor=64000, currency=b))


# round_minor: half up and half even.


@pytest.mark.parametrize(
    ("exact", "half_up", "half_even"),
    [
        ("3918.75", 3919, 3919),
        ("3918.25", 3918, 3918),
        ("2.5", 3, 2),
        ("3.5", 4, 4),
        ("0.5", 1, 0),
        ("-2.5", -3, -2),
        ("-0.5", -1, 0),
        ("2.4999", 2, 2),
        ("2.5001", 3, 3),
        ("-2.6", -3, -3),
        ("7", 7, 7),
    ],
)
def test_each_rule_rounds_a_half_its_own_way(exact: str, half_up: int, half_even: int):
    assert round_minor(Decimal(exact), "half up") == half_up
    assert round_minor(Decimal(exact), "half even") == half_even


def test_rounding_gives_a_whole_number_of_pence():
    assert type(round_minor(Decimal("3918.75"), "half up")) is int


# invoice_total: where the rounding happens.

HALVES = [Decimal("0.5"), Decimal("0.5"), Decimal("0.5")]


def test_per_line_rounds_each_line_before_adding():
    assert invoice_total(HALVES, GBP, "per line", "half up") == Money(minor=3, currency=GBP)


def test_per_invoice_adds_exactly_and_rounds_once():
    assert invoice_total(HALVES, GBP, "per invoice", "half up") == Money(minor=2, currency=GBP)


def test_the_rule_applies_to_each_line_or_to_the_total():
    assert invoice_total(HALVES, GBP, "per line", "half even") == Money(minor=0, currency=GBP)
    assert invoice_total(HALVES, GBP, "per invoice", "half even") == Money(minor=2, currency=GBP)
    assert invoice_total([Decimal("2.5")], GBP, "per invoice", "half even") == Money(minor=2, currency=GBP)


def test_the_exact_lines_are_added_exactly_not_as_floats():
    # As floats, 1.93 + 515.18 + 380.39 is 897.4999999999999, which rounds to 897. Exactly, it is 897.5, which rounds
    # to 898.
    lines = [Decimal("1.93"), Decimal("515.18"), Decimal("380.39")]
    assert invoice_total(lines, GBP, "per invoice", "half up") == Money(minor=898, currency=GBP)


def test_the_currency_is_the_one_given():
    assert invoice_total(HALVES, "EUR", "per invoice", "half up").currency == "EUR"


def test_no_lines_total_zero():
    assert invoice_total([], GBP, "per invoice", "half up") == Money(minor=0, currency=GBP)
    assert invoice_total([], GBP, "per line", "half up") == Money(minor=0, currency=GBP)


def test_credits_are_rounded_by_the_same_rule():
    lines = [Decimal("-0.5"), Decimal("-0.5")]
    assert invoice_total(lines, GBP, "per line", "half up") == Money(minor=-2, currency=GBP)
    assert invoice_total(lines, GBP, "per invoice", "half up") == Money(minor=-1, currency=GBP)


# The given invoice, end to end.


def test_the_invoices_fuel_surcharge_differs_by_a_penny_between_the_two_places_to_round():
    invoice = load_invoice()
    exact = [surcharge(to_money(line.amount, GBP), invoice.fuel_surcharge_percent) for line in invoice.deliveries]
    assert exact == [Decimal("3918.75"), Decimal("3686"), Decimal("10492.75"), Decimal("2802.5")]
    assert invoice_total(exact, GBP, "per line", "half up") == Money(minor=20901, currency=GBP)
    assert invoice_total(exact, GBP, invoice.rounding, invoice.rule) == Money(minor=20900, currency=GBP)


def test_vat_on_a_line_is_rounded_to_the_nearest_penny():
    assert vat_on_line(Money(minor=41250, currency=GBP), Decimal("20")) == Money(minor=8250, currency=GBP)
    # 20% of 17.63 is 352.6 pence and of 17.62 is 352.4 pence: the nearest penny.
    assert vat_on_line(Money(minor=1763, currency=GBP), Decimal("20")).minor == 353
    assert vat_on_line(Money(minor=1762, currency=GBP), Decimal("20")).minor == 352
    # 5% (the UK's reduced rate) of 30 pence is 1.5 pence, and a half goes up.
    assert vat_on_line(Money(minor=30, currency=GBP), Decimal("5")).minor == 2


def test_money_prints_as_a_person_reads_it():
    assert str(Money(minor=129450, currency=GBP)) == "£1,294.50"
    assert str(Money(minor=-199, currency="EUR")) == "-€1.99"
