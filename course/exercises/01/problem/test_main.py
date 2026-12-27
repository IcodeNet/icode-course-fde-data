"""Tests for step 0.1. They read contracts and rows written in code only: no network, no files, no model."""

import pytest

from main import CONTRACTS, SAMPLE, Contract, Field, contract_problems, key_problems

READY = Contract(
    id="R1",
    source="Acme Haulage, a carrier: one invoice file a month, as CSV",
    owner="Accounts lead, Acme Haulage",
    version="v1",
    key=["invoice_no", "line_no"],
    fields=[
        Field(name="invoice_no", kind="text"),
        Field(name="line_no", kind="count"),
        Field(name="amount", kind="money", unit="GBP"),
        Field(name="weight", kind="weight", unit="kg"),
    ],
    max_delay_hours=72,
)

# contract_problems: what is missing, in a fixed order.


def test_a_complete_contract_is_ready():
    assert contract_problems(READY) == []


def test_a_contract_with_only_its_source_lists_everything_missing():
    assert contract_problems(Contract(id="C9", source="A new carrier's invoices")) == [
        "C9: no owner. Name who at the source answers for the data.",
        "C9: no version. Give the contract a version, such as v1, so that a change shows.",
        "C9: no key. Name the fields that identify one row.",
        "C9: no lateness limit. Say how many hours after the event a row may arrive.",
    ]


@pytest.mark.parametrize("owner", [None, "", "   "])
def test_an_owner_of_only_spaces_is_missing(owner):
    assert contract_problems(READY.model_copy(update={"owner": owner})) == [
        "R1: no owner. Name who at the source answers for the data."
    ]


@pytest.mark.parametrize("version", [None, " "])
def test_a_version_of_only_spaces_is_missing(version):
    assert contract_problems(READY.model_copy(update={"version": version})) == [
        "R1: no version. Give the contract a version, such as v1, so that a change shows."
    ]


def test_every_key_field_must_be_a_field_in_the_keys_order():
    contract = READY.model_copy(update={"key": ["line", "invoice_no", "carrier"]})
    assert contract_problems(contract) == [
        "R1: the key field line is not a field.",
        "R1: the key field carrier is not a field.",
    ]


@pytest.mark.parametrize("unit", [None, "", "gbp", "£", "USD"])
def test_money_needs_a_known_currency(unit):
    fields = [*READY.fields[:2], Field(name="amount", kind="money", unit=unit), READY.fields[3]]
    assert contract_problems(READY.model_copy(update={"fields": fields})) == [
        "R1: the money field amount has no known currency. Give GBP or EUR."
    ]


def test_eur_is_a_known_currency():
    fields = [*READY.fields[:2], Field(name="amount", kind="money", unit="EUR"), READY.fields[3]]
    assert contract_problems(READY.model_copy(update={"fields": fields})) == []


@pytest.mark.parametrize("unit", [None, "KG", "tonnes", "lb"])
def test_a_weight_needs_a_known_unit(unit):
    fields = [*READY.fields[:3], Field(name="weight", kind="weight", unit=unit)]
    assert contract_problems(READY.model_copy(update={"fields": fields})) == [
        "R1: the weight field weight has no known unit. Give kg or t."
    ]


def test_tonnes_are_written_t():
    fields = [*READY.fields[:3], Field(name="weight", kind="weight", unit="t")]
    assert contract_problems(READY.model_copy(update={"fields": fields})) == []


def test_units_are_reported_in_the_order_of_the_fields():
    fields = [
        Field(name="invoice_no", kind="text"),
        Field(name="line_no", kind="count"),
        Field(name="gross_weight", kind="weight"),
        Field(name="amount", kind="money"),
        Field(name="net_weight", kind="weight", unit="lbs"),
    ]
    assert contract_problems(READY.model_copy(update={"fields": fields})) == [
        "R1: the weight field gross_weight has no known unit. Give kg or t.",
        "R1: the money field amount has no known currency. Give GBP or EUR.",
        "R1: the weight field net_weight has no known unit. Give kg or t.",
    ]


def test_other_kinds_need_no_unit():
    fields = [*READY.fields, Field(name="delivered_on", kind="date"), Field(name="ref", kind="ref")]
    assert contract_problems(READY.model_copy(update={"fields": fields})) == []


@pytest.mark.parametrize("hours", [None, 0, -4])
def test_a_lateness_limit_must_be_at_least_one_hour(hours):
    assert contract_problems(READY.model_copy(update={"max_delay_hours": hours})) == [
        "R1: no lateness limit. Say how many hours after the event a row may arrive."
    ]


def test_one_hour_is_a_lateness_limit():
    assert contract_problems(READY.model_copy(update={"max_delay_hours": 1})) == []


# The contracts written so far.


def test_only_the_haulage_invoices_and_the_shipments_are_ready():
    ready = [contract.id for contract in CONTRACTS if not contract_problems(contract)]
    assert ready == ["haulage-invoices", "shipments"]


def test_the_shipments_contract_names_the_columns_of_the_shipments_file():
    shipments = next(contract for contract in CONTRACTS if contract.id == "shipments")
    assert [field.name for field in shipments.fields] == ["consignment_ref", "customer", "weight_kg", "delivered_on"]


def test_northern_freight_lacks_an_owner_a_currency_and_a_weight_unit():
    northern = next(contract for contract in CONTRACTS if contract.id == "northern-invoices")
    assert contract_problems(northern) == [
        "northern-invoices: no owner. Name who at the source answers for the data.",
        "northern-invoices: the money field amount has no known currency. Give GBP or EUR.",
        "northern-invoices: the weight field weight has no known unit. Give kg or t.",
    ]


def test_the_delivery_events_lack_a_version_their_key_field_and_a_lateness_limit():
    events = next(contract for contract in CONTRACTS if contract.id == "delivery-events")
    assert contract_problems(events) == [
        "delivery-events: no version. Give the contract a version, such as v1, so that a change shows.",
        "delivery-events: the key field event_id is not a field.",
        "delivery-events: no lateness limit. Say how many hours after the event a row may arrive.",
    ]


# key_problems: the promise checked on rows.

KEY = ["invoice_no", "line_no"]


def test_rows_with_unique_complete_keys_have_no_problems():
    rows = [{"invoice_no": "INV-1", "line_no": "1"}, {"invoice_no": "INV-1", "line_no": "2"}]
    assert key_problems(rows, KEY) == []


def test_no_rows_have_no_problems():
    assert key_problems([], KEY) == []


def test_a_shared_key_lists_every_row_that_shares_it():
    rows = [
        {"invoice_no": "INV-1", "line_no": "1"},
        {"invoice_no": "INV-2", "line_no": "1"},
        {"invoice_no": "INV-1", "line_no": "1"},
        {"invoice_no": "INV-1", "line_no": "1"},
    ]
    assert key_problems(rows, KEY) == ["rows 1, 3, 4: the key (INV-1, 1) is not unique."]


def test_values_are_compared_without_spaces_at_each_end():
    # The spaced row comes first, so the key printed is the stripped one, not the first row's text.
    rows = [{"invoice_no": " INV-1", "line_no": "1 "}, {"invoice_no": "INV-1", "line_no": "1"}]
    assert key_problems(rows, KEY) == ["rows 1, 2: the key (INV-1, 1) is not unique."]


def test_values_keep_their_case():
    rows = [{"invoice_no": "INV-1", "line_no": "1"}, {"invoice_no": "inv-1", "line_no": "1"}]
    assert key_problems(rows, KEY) == []


def test_a_missing_or_blank_key_field_is_reported_per_field_and_left_out_of_the_shared_check():
    rows = [
        {"invoice_no": "INV-1", "line_no": ""},
        {"line_no": "  "},
        {"invoice_no": "INV-1"},
    ]
    assert key_problems(rows, KEY) == [
        "row 1: no line_no.",
        "row 2: no invoice_no.",
        "row 2: no line_no.",
        "row 3: no line_no.",
    ]


def test_missing_fields_come_first_then_shared_keys_in_the_order_of_their_first_row():
    rows = [
        {"invoice_no": "INV-2", "line_no": "1"},
        {"invoice_no": "INV-1", "line_no": "1"},
        {"invoice_no": "INV-1", "line_no": "1"},
        {"invoice_no": "INV-2", "line_no": "1"},
        {"invoice_no": "", "line_no": "3"},
    ]
    assert key_problems(rows, KEY) == [
        "row 5: no invoice_no.",
        "rows 1, 4: the key (INV-2, 1) is not unique.",
        "rows 2, 3: the key (INV-1, 1) is not unique.",
    ]


def test_a_one_field_key_works_the_same_way():
    rows = [{"event_id": "EV-1"}, {"event_id": "EV-1"}]
    assert key_problems(rows, ["event_id"]) == ["rows 1, 2: the key (EV-1) is not unique."]


def test_the_draft_rows_break_the_promised_key():
    assert key_problems(SAMPLE, KEY) == [
        "row 6: no line_no.",
        "rows 3, 5: the key (INV-7002, 1) is not unique.",
    ]
