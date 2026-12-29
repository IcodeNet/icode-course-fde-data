"""Tests for step 7.1. They read the invented lines, headers and remittance beside main.py, and rows written in code."""

import pytest

from main import (
    Control,
    Header,
    Line,
    Remittance,
    control_totals,
    explain,
    load_headers,
    load_lines,
    load_remittance,
    money,
    ties_out,
)

LINES, HEADERS, REMITTANCE = load_lines(), load_headers(), load_remittance()


def line(invoice_no: str = "INV-9001", amount_minor: int = 10000, currency: str = "GBP", carrier: str = "Acme Haulage"):
    return Line(carrier=carrier, invoice_no=invoice_no, line_no=1, amount_minor=amount_minor, currency=currency)


def header(
    invoice_no: str = "INV-9001", total_minor: int = 10000, currency: str = "GBP", carrier: str = "Acme Haulage"
):
    return Header(carrier=carrier, invoice_no=invoice_no, currency=currency, total_minor=total_minor)


def paid(invoice_no: str = "INV-9001", amount_minor: int = 10000, kind: str = "paid", reason: str = ""):
    return Remittance.model_validate(
        {
            "carrier": "Acme Haulage",
            "invoice_no": invoice_no,
            "currency": "GBP",
            "kind": kind,
            "amount_minor": amount_minor,
            "reason": reason,
        }
    )


def by_invoice(controls: list[Control]) -> dict[tuple[str, str], Control]:
    return {(control.invoice_no, control.currency): control for control in controls}


# The given files


def test_the_months_pounds_add_up_to_the_same_on_the_lines_and_the_headers():
    pounds = [line.amount_minor for line in LINES if line.currency == "GBP"]
    assert sum(pounds) == sum(header.total_minor for header in HEADERS if header.currency == "GBP") == 331713


def test_money_writes_pence_for_a_person():
    assert (money(100000, "GBP"), money(5760, "EUR"), money(-1000, "GBP")) == ("£1,000.00", "€57.60", "-£10.00")


# control_totals on October's files


def test_one_control_per_invoice_and_currency_in_order():
    controls = control_totals(LINES, HEADERS, REMITTANCE)
    assert [
        (c.invoice_no, c.currency, c.lines_minor, c.header_minor, c.header_minus_lines, c.unexplained_minor, c.ties)
        for c in controls
    ] == [
        ("INV-7001", "GBP", 83763, 83763, 0, 0, True),
        ("INV-7002", "GBP", 158950, 159950, 1000, 1000, False),
        ("INV-7003", "EUR", 69760, 69760, 0, 0, True),
        ("INV-7003", "GBP", 51500, 51500, 0, 0, True),
        ("INV-7004", "GBP", 37500, 36500, -1000, 0, False),
    ]


def test_a_deduction_with_its_reason_explains_the_part_not_paid():
    held = by_invoice(control_totals(LINES, HEADERS, REMITTANCE))[("INV-7003", "GBP")]
    assert (held.paid_minor, [d.amount_minor for d in held.deductions], held.ties) == (0, [51500], True)


# explain


def test_inv_7002_is_explained_to_the_penny():
    control = by_invoice(control_totals(LINES, HEADERS, REMITTANCE))[("INV-7002", "GBP")]
    assert explain(control) == [
        "the header is £10.00 more than its lines",
        "£100.00 deducted: disputed: line 1 billed above the rate card (step 6.1)",
        "£10.00 of the header is neither paid nor deducted",
    ]


def test_a_header_below_its_lines_says_less_without_a_minus_sign():
    control = by_invoice(control_totals(LINES, HEADERS, REMITTANCE))[("INV-7004", "GBP")]
    assert explain(control) == [
        "the header is £10.00 less than its lines",
        "£330.00 deducted: held: ACM-1O4236 is a near match of ACM-104236, waiting for a person (step 3.4)",
    ]


def test_the_euro_invoice_is_held_whole_and_ties_with_its_reason():
    control = by_invoice(control_totals(LINES, HEADERS, REMITTANCE))[("INV-7003", "EUR")]
    assert (control.paid_minor, control.ties) == (0, True)
    assert explain(control) == ["€697.60 deducted: held: billed in EUR, which the contract does not allow (step 0.2)"]


def test_a_control_that_ties_with_nothing_deducted_needs_no_explanation():
    control = by_invoice(control_totals(LINES, HEADERS, REMITTANCE))[("INV-7001", "GBP")]
    assert explain(control) == []


def test_more_paid_than_the_header_is_its_own_sentence():
    [control] = control_totals([line()], [header()], [paid(amount_minor=10500)])
    assert (control.unexplained_minor, control.ties) == (-500, False)
    assert explain(control) == ["£5.00 more is paid or deducted than the header"]


# Keys that one source has and another has not


def test_a_header_with_no_lines_is_a_control_of_its_own():
    [control] = control_totals([], [header("INV-9005", 24000)], [])
    assert (control.lines_minor, control.header_minus_lines, control.unexplained_minor) == (None, None, 24000)
    assert control.ties is False
    assert explain(control) == [
        "no lines in the file for this header",
        "£240.00 of the header is neither paid nor deducted",
    ]


def test_a_header_with_no_lines_does_not_tie_even_when_it_is_paid_in_full():
    [control] = control_totals([], [header("INV-9005", 24000)], [paid("INV-9005", 24000)])
    assert (control.unexplained_minor, control.ties) == (0, False)
    assert explain(control) == ["no lines in the file for this header"]


def test_lines_with_no_header_are_not_compared_with_zero():
    [control] = control_totals([line()], [], [paid()])
    assert (control.header_minor, control.header_minus_lines, control.unexplained_minor) == (None, None, None)
    assert (control.ties, explain(control)) == (False, ["no header for these lines"])


def test_a_payment_for_an_invoice_nobody_sent_is_found_too():
    [control] = control_totals([], [], [paid("INV-9009")])
    assert (control.invoice_no, control.paid_minor, control.ties) == ("INV-9009", 10000, False)
    assert explain(control) == ["a payment or deduction for an invoice with no header and no lines"]


@pytest.mark.parametrize("reason", ["", "   "])
def test_money_held_back_with_no_reason_does_not_tie(reason: str):
    [control] = control_totals(
        [line()], [header()], [paid(amount_minor=9000), paid("INV-9001", 1000, "deducted", reason)]
    )
    assert (control.unexplained_minor, control.ties) == (0, False)
    assert explain(control) == ["£10.00 deducted with no reason"]


def test_currencies_and_carriers_are_never_added_together():
    controls = control_totals(
        [line(currency="GBP"), line(currency="EUR"), line(carrier="Acme Northern Freight")],
        [header(currency="GBP"), header(currency="EUR"), header(carrier="Acme Northern Freight")],
        [],
    )
    assert [(c.carrier, c.currency, c.lines_minor) for c in controls] == [
        ("Acme Haulage", "EUR", 10000),
        ("Acme Haulage", "GBP", 10000),
        ("Acme Northern Freight", "GBP", 10000),
    ]


def test_lines_of_one_invoice_are_added_up():
    [control] = control_totals([line(amount_minor=100), line(amount_minor=250)], [header(total_minor=350)], [])
    assert (control.lines_minor, control.header_minus_lines) == (350, 0)


# ties_out


def test_october_does_not_tie_out_although_its_pounds_net_to_nothing():
    assert ties_out(control_totals(LINES, HEADERS, REMITTANCE)) is False


def test_an_overcharge_and_an_undercharge_do_not_cancel_out():
    controls = control_totals(
        [line("INV-9001", 10000), line("INV-9002", 10000)],
        [header("INV-9001", 11000), header("INV-9002", 9000)],
        [paid("INV-9001", 11000), paid("INV-9002", 9000)],
    )
    assert sum(control.header_minus_lines or 0 for control in controls) == 0
    assert ties_out(controls) is False


def test_the_month_ties_out_when_every_control_ties():
    assert ties_out(control_totals([line()], [header()], [paid()])) is True


def test_no_controls_prove_nothing():
    assert ties_out([]) is False
