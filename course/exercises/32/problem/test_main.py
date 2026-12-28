"""Tests for step 3.2. Every variant seen in October's files has its expected key here, so a new variant needs a
test before it can pass."""

import pytest

from main import Line, add_keys, load_lines, load_variants, normalise_carrier, normalise_postcode, normalise_ref

REFS = {
    "ACM-104231": "ACM-104231",
    "acm 104232": "ACM-104232",
    "ACM 104233": "ACM-104233",
    "104234": "ACM-104234",
    "acm-104235": "ACM-104235",
    " ACM-104237 ": "ACM-104237",
    "ACM/104236": "ACM-104236",
    "ACM.104233": "ACM-104233",
    "ACM104231": "ACM-104231",
    # Shaped like a reference: whether it is a shipment is for the join, in step 3.3.
    "ACM-104299": "ACM-104299",
    # A letter O where a zero belongs: not a reference. Step 3.4 sends it to a person.
    "ACM-1O4236": None,
    "ACM-10423": None,
    "ACM-1042311": None,
    "ACX-104231": None,
    "": None,
}
POSTCODES = {
    "LE11 9ZY": "LE11 9ZY",
    "le11 9zy": "LE11 9ZY",
    "LE119ZY": "LE11 9ZY",
    " LE11  9ZY ": "LE11 9ZY",
    "NG7 9ZX": "NG7 9ZX",
    "ng79zx": "NG7 9ZX",
    "DE21 9ZQ": "DE21 9ZQ",
    "B98 9ZW": "B98 9ZW",
    "LE11 9Z": None,
    "LE11 ZZY": None,
    "9LE1 1ZY": None,
    "": None,
}
CARRIERS = {
    "Acme Haulage": "Acme Haulage",
    "ACME HAULAGE": "Acme Haulage",
    "Acme Haulage Ltd": "Acme Haulage",
    "Acme Haulage Ltd.": "Acme Haulage",
    "acme  haulage limited": "Acme Haulage",
    "Acme Northern Freight": "Acme Northern Freight",
    "ACME NORTHERN FREIGHT LTD": "Acme Northern Freight",
    "Acme Euro Transport": "Acme Euro Transport",
    "Acme Euro Transport Limited": "Acme Euro Transport",
    "Acme Freight": None,
    "Acme Haulage (North)": None,
    # "Ltd" counts only at the end of a name.
    "Acme Ltd Haulage": None,
    "": None,
}


def test_every_variant_seen_has_an_expected_key():
    variants = load_variants()
    assert variants["consignment_ref"] == list(REFS)
    assert variants["postcode"] == list(POSTCODES)
    assert variants["carrier"] == list(CARRIERS)


@pytest.mark.parametrize(("written", "key"), REFS.items())
def test_a_reference_is_written_one_way(written, key):
    assert normalise_ref(written) == key


@pytest.mark.parametrize(("written", "key"), POSTCODES.items())
def test_a_postcode_is_written_one_way(written, key):
    assert normalise_postcode(written) == key


@pytest.mark.parametrize(("written", "key"), CARRIERS.items())
def test_a_carrier_is_written_one_way(written, key):
    assert normalise_carrier(written) == key


def test_a_typing_mistake_never_becomes_a_real_reference():
    # ACM-104236 is a real shipment. ACM-1O4236 must not quietly become it, and nor must a lower-case o.
    assert normalise_ref("ACM-1O4236") is None
    assert normalise_ref("acm-1o4236") is None
    assert normalise_ref("ACM-1O4236") != normalise_ref("ACM-104236")


def test_digits_from_another_script_are_not_digits_of_a_reference():
    # Arabic-Indic digits are digits to Python's \d, but no carrier's system means them as a reference.
    assert normalise_ref("ACM-١٠٤٢٣١") is None


def test_only_separators_are_removed():
    assert normalise_ref("ACM_104231") is None
    assert normalise_ref("ACM-104231X") is None


def test_a_postcode_keeps_its_space_before_the_inward_code():
    assert normalise_postcode("b989zw") == "B98 9ZW"
    assert normalise_postcode("DE219ZQ") == "DE21 9ZQ"


def test_a_name_that_only_starts_like_a_carrier_is_not_that_carrier():
    assert normalise_carrier("Acme Haulage Logistics") is None
    assert normalise_carrier("Ltd") is None


def test_keys_sit_beside_the_values_as_written():
    keyed = add_keys(load_lines())
    by_line = {(k.line.invoice_no, k.line.line_no): k for k in keyed}
    assert by_line["INV-7001", 3].line.consignment_ref == "acm 104232"
    assert by_line["INV-7001", 3].ref_key == "ACM-104232"
    assert by_line["INV-7002", 3].line.consignment_ref == "104234"
    assert by_line["INV-7002", 3].ref_key == "ACM-104234"
    assert by_line["INV-7004", 1].line.consignment_ref == "ACM-1O4236"
    assert by_line["INV-7004", 1].ref_key is None


def test_every_line_keeps_its_place_and_its_values():
    lines = load_lines()
    keyed = add_keys(lines)
    assert [k.line for k in keyed] == lines
    assert all(k.carrier_key == "Acme Haulage" for k in keyed)


def test_a_carrier_name_as_written_is_kept_beside_its_key():
    line = Line(
        carrier="ACME HAULAGE LTD",
        invoice_no="INV-1",
        line_no=1,
        consignment_ref="ACM 104231",
        charge="delivery",
        amount="1.00",
        currency="GBP",
    )
    [keyed] = add_keys([line])
    assert (keyed.line.carrier, keyed.carrier_key) == ("ACME HAULAGE LTD", "Acme Haulage")
    assert (keyed.line.consignment_ref, keyed.ref_key) == ("ACM 104231", "ACM-104231")
