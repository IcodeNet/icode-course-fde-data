"""Tests for step 2.2. They read the invented rates and lines beside main.py: no network, no real rate."""

from datetime import date
from decimal import Decimal

import pytest

from main import MAX_AGE_DAYS, Money, Rate, convert, load_lines, load_rates, rate_on, to_money

RATES = load_rates()


def eur(minor: int) -> Money:
    return Money(minor=minor, currency="EUR")


# rate_on: the day's own rate, or the last one before it.


def test_a_working_day_takes_its_own_rate():
    assert rate_on(RATES, date(2026, 10, 29)) == Rate(day=date(2026, 10, 29), gbp_per_eur=Decimal("0.8728"))


@pytest.mark.parametrize("day", [date(2026, 10, 31), date(2026, 11, 1)])
def test_a_weekend_takes_fridays_rate_never_mondays(day: date):
    assert rate_on(RATES, day).day == date(2026, 10, 30)


def test_a_bank_holiday_weekend_takes_the_last_rate_before_it():
    assert rate_on(RATES, date(2026, 12, 28)).day == date(2026, 12, 24)


def test_the_rates_may_come_in_any_order():
    assert rate_on(list(reversed(RATES)), date(2026, 11, 1)).day == date(2026, 10, 30)
    assert rate_on(sorted(RATES, key=lambda rate: rate.gbp_per_eur), date(2026, 11, 4)).day == date(2026, 11, 4)


def test_a_later_rate_is_never_used_even_when_it_is_closer():
    rates = [
        Rate(day=date(2026, 10, 26), gbp_per_eur=Decimal("0.8700")),
        Rate(day=date(2026, 10, 30), gbp_per_eur=Decimal("0.9")),
    ]
    assert rate_on(rates, date(2026, 10, 29)).day == date(2026, 10, 26)


def test_a_rate_exactly_four_days_old_is_used():
    rates = [Rate(day=date(2026, 12, 24), gbp_per_eur=Decimal("0.8651"))]
    assert MAX_AGE_DAYS == 4
    assert rate_on(rates, date(2026, 12, 28)).day == date(2026, 12, 24)


def test_a_rate_more_than_four_days_old_is_refused():
    rates = [Rate(day=date(2026, 12, 24), gbp_per_eur=Decimal("0.8651"))]
    with pytest.raises(ValueError, match="no EUR to GBP rate on 2026-12-29 or in the 4 days before it"):
        rate_on(rates, date(2026, 12, 29))


def test_a_date_after_the_last_rate_by_weeks_is_refused():
    with pytest.raises(ValueError, match="2026-11-20"):
        rate_on(RATES, date(2026, 11, 20))


def test_a_date_before_every_rate_is_refused():
    with pytest.raises(ValueError):
        rate_on(RATES, date(2026, 10, 25))


def test_no_rates_at_all_is_refused():
    with pytest.raises(ValueError):
        rate_on([], date(2026, 10, 29))


# convert: at the rate for the day, half up, with the rate's day kept.


def test_a_euro_amount_is_converted_at_its_dates_rate():
    result = convert(eur(64000), date(2026, 10, 29), RATES)
    assert result.gbp == Money(minor=55859, currency="GBP")
    assert (result.rate, result.rate_day, result.original) == (Decimal("0.8728"), date(2026, 10, 29), eur(64000))


def test_a_saturday_invoice_keeps_the_day_of_the_rate_it_used():
    result = convert(eur(81500), date(2026, 10, 31), RATES)
    assert (result.rate, result.rate_day, result.gbp.minor) == (Decimal("0.8694"), date(2026, 10, 30), 70856)


def test_the_result_is_rounded_half_up_to_whole_pence():
    # 1,000 cents at 0.8705 is 870.5 pence.
    assert convert(eur(1000), date(2026, 10, 27), RATES).gbp.minor == 871
    # 3 cents at 0.8705 is 2.6115 pence.
    assert convert(eur(3), date(2026, 10, 27), RATES).gbp.minor == 3
    # A credit of 1,000 cents is -870.5 pence: half up goes away from zero.
    assert convert(eur(-1000), date(2026, 10, 27), RATES).gbp.minor == -871


def test_the_rate_is_the_invoice_dates_not_the_latest_one():
    october = convert(eur(100000), date(2026, 10, 26), RATES)
    assert october.rate == Decimal("0.8712")
    assert october.gbp.minor == 87120


def test_pounds_are_not_converted():
    with pytest.raises(ValueError, match="only EUR is converted, not GBP"):
        convert(Money(minor=100, currency="GBP"), date(2026, 10, 29), RATES)


def test_a_date_with_no_recent_rate_is_refused():
    with pytest.raises(ValueError):
        convert(eur(27500), date(2026, 11, 20), RATES)


# The given lines, end to end.


def test_every_given_line_but_one_converts():
    converted, refused = [], []
    for line in load_lines():
        try:
            converted.append(convert(to_money(line.amount, line.currency), line.invoice_date, RATES).gbp.minor)
        except ValueError:
            refused.append(line.invoice_no)
    assert converted == [62842, 6284, 70856, 36558, 106191, 28548]
    assert refused == ["AET-3306"]


def test_the_given_rates_are_invented_and_dated():
    assert all(rate.day.weekday() < 5 for rate in RATES)
    assert date(2026, 12, 25) not in {rate.day for rate in RATES}


@pytest.mark.parametrize("text", ["1.230", "1e2", " 12.00", "abc"])
def test_the_given_to_money_is_as_strict_as_step_2_1s(text: str):
    with pytest.raises(ValueError):
        to_money(text, "EUR")
