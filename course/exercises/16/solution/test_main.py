"""Tests for step 1.4. They read the invented files beside main.py and small versions written in code."""

from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import polars as pl
import pytest

from main import HERE, Drift, Refused, Version, apply_version, drift, load_contract, prepare, read_text, version_for

CONTRACT = load_contract()
V1, V2 = CONTRACT.versions
V1_HEADER = ["invoice_no", "line_no", "consignment_ref", "weight_kg", "amount"]
V2_HEADER = ["invoice_no", "line_no", "shipment_ref", "weight_kg", "amount", "co2_kg"]
NOVEMBER = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
OVERLAP = datetime(2026, 12, 5, 7, 30, tzinfo=UTC)
JANUARY = datetime(2027, 1, 4, 7, 30, tzinfo=UTC)


def at(year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, second, tzinfo=UTC)


# drift: what the header adds, and what it is missing.


def test_a_header_with_the_versions_columns_has_no_drift():
    assert drift(V1_HEADER, V1) == Drift(added=[], missing=[])


def test_a_new_column_is_added_in_the_order_of_the_header():
    header = ["invoice_no", "co2_kg", "line_no", "consignment_ref", "weight_kg", "amount", "fuel_pct"]
    assert drift(header, V1) == Drift(added=["co2_kg", "fuel_pct"], missing=[])


def test_a_missing_column_is_missing_in_the_order_of_the_version():
    assert drift(["line_no", "weight_kg"], V1) == Drift(added=[], missing=["invoice_no", "consignment_ref", "amount"])


def test_a_renamed_column_is_one_missing_and_one_added():
    assert drift(V2_HEADER, V1) == Drift(added=["shipment_ref", "co2_kg"], missing=["consignment_ref"])


def test_names_are_compared_exactly_as_written():
    header = ["invoice_no", "line_no", "consignment_ref", "weight_kg", "Amount"]
    assert drift(header, V1) == Drift(added=["Amount"], missing=["amount"])


def test_the_order_of_the_columns_is_not_drift():
    assert drift(list(reversed(V1_HEADER)), V1) == Drift(added=[], missing=[])


# version_for: in force when the file landed, and no drift.


def test_a_v1_file_in_november_is_read_with_v1():
    assert version_for(V1_HEADER, NOVEMBER, CONTRACT.versions) == V1


def test_a_v2_file_that_landed_before_v2_is_refused():
    assert version_for(V2_HEADER, NOVEMBER, CONTRACT.versions) is None


def test_while_both_versions_are_in_force_each_layout_is_read_with_its_own():
    assert version_for(V1_HEADER, OVERLAP, CONTRACT.versions) == V1
    assert version_for(V2_HEADER, OVERLAP, CONTRACT.versions) == V2


def test_a_v1_file_after_v1_ends_is_refused():
    assert version_for(V1_HEADER, JANUARY, CONTRACT.versions) is None
    assert version_for(V2_HEADER, JANUARY, CONTRACT.versions) == V2


def test_a_version_applies_from_the_first_moment_of_valid_from():
    assert version_for(V2_HEADER, at(2026, 12, 1), CONTRACT.versions) == V2
    assert version_for(V2_HEADER, at(2026, 11, 30, 23, 59, 59), CONTRACT.versions) is None


def test_a_version_no_longer_applies_at_valid_to():
    assert version_for(V1_HEADER, at(2026, 12, 14, 23, 59, 59), CONTRACT.versions) == V1
    assert version_for(V1_HEADER, at(2026, 12, 15), CONTRACT.versions) is None


def test_a_file_before_any_version_is_refused():
    assert version_for(V1_HEADER, at(2025, 12, 31), CONTRACT.versions) is None


def test_columns_in_another_order_are_read_with_the_version():
    assert version_for(list(reversed(V2_HEADER)), JANUARY, CONTRACT.versions) == V2


def test_a_header_with_one_column_more_or_less_is_refused():
    assert version_for([*V2_HEADER, "fuel_pct"], JANUARY, CONTRACT.versions) is None
    assert version_for(V2_HEADER[:-1], JANUARY, CONTRACT.versions) is None


def test_when_two_versions_fit_the_later_one_wins():
    v3 = V2.model_copy(update={"version": "v3", "valid_from": at(2027, 1, 1)})
    assert version_for(V2_HEADER, JANUARY, [V1, v3, V2]) == v3
    assert version_for(V2_HEADER, JANUARY, [V1, V2, v3]) == v3


def test_when_two_versions_fit_the_one_that_started_later_wins_even_if_the_other_ends():
    later = V1.model_copy(update={"version": "v1b", "valid_from": at(2026, 12, 2), "valid_to": None})
    assert version_for(V1_HEADER, OVERLAP, [V1, later]) == later
    assert version_for(V1_HEADER, OVERLAP, [later, V1]) == later


def test_no_versions_means_no_version():
    assert version_for(V1_HEADER, NOVEMBER, []) is None


# apply_version: each column renamed to its field, with the version on every row.


def test_a_v2_file_is_renamed_to_the_contracts_fields():
    frame = apply_version(read_text(HERE / "northern-2026-12.csv"), V2)
    assert frame.columns == [
        "invoice_no",
        "line_no",
        "consignment_ref",
        "weight_kg",
        "amount",
        "co2_kg",
        "contract_version",
    ]
    assert frame["consignment_ref"].to_list() == ["104260", "104260", "104261"]
    assert frame["contract_version"].to_list() == ["v2", "v2", "v2"]


def test_a_v1_file_keeps_its_values_and_says_v1():
    frame = apply_version(read_text(HERE / "northern-2026-11.csv"), V1)
    assert frame.columns == [*V1_HEADER, "contract_version"]
    assert frame.row(0) == ("0007101", "1", "104250", "820", "412.50", "v1")


def test_columns_are_put_in_the_order_of_the_version():
    frame = pl.DataFrame({"b": ["2"], "a": ["1"]})
    version = V1.model_copy(update={"columns": {"a": "first", "b": "second"}})
    assert apply_version(frame, version).rows() == [("1", "2", "v1")]


def test_an_empty_value_stays_empty():
    frame = apply_version(read_text(HERE / "northern-2026-12.csv"), V2)
    assert frame["co2_kg"].to_list() == ["38.4", None, "90.0"]


def test_a_column_the_file_does_not_have_is_an_error_and_never_an_empty_column():
    with pytest.raises(pl.exceptions.ColumnNotFoundError):
        apply_version(read_text(HERE / "northern-2026-12.csv"), V1)


def test_every_row_is_kept():
    assert apply_version(read_text(HERE / "northern-2026-12.csv"), V2).height == 3


# prepare, end to end: given, and built on your functions.


def test_a_v2_file_that_landed_in_november_is_refused_with_what_changed():
    result = prepare("northern-2026-12.csv", read_text(HERE / "northern-2026-12.csv"), NOVEMBER, CONTRACT)
    assert isinstance(result, Refused)
    assert "against v1: missing consignment_ref; new shipment_ref, co2_kg" in result.reason


def test_a_layout_nobody_agreed_is_refused_against_the_version_in_force():
    result = prepare("draft.csv", read_text(HERE / "northern-2026-12-draft.csv"), JANUARY, CONTRACT)
    assert isinstance(result, Refused)
    assert "against v2: missing amount; new net_amount" in result.reason


def test_a_file_that_fits_is_ready_to_check():
    result = prepare("northern-2026-12.csv", read_text(HERE / "northern-2026-12.csv"), JANUARY, CONTRACT)
    assert isinstance(result, pl.DataFrame)
    assert result["consignment_ref"].to_list() == ["104260", "104260", "104261"]


def test_the_versions_are_the_ones_agreed():
    assert [version.version for version in CONTRACT.versions] == ["v1", "v2"]
    assert isinstance(V1, Version)


def test_the_refusal_gives_the_landing_time_in_utc():
    # 09:00 in British Summer Time (UTC+01:00) is 08:00 UTC.
    summer = datetime(2026, 11, 20, 9, 0, tzinfo=timezone(timedelta(hours=1)))
    result = prepare("northern-2026-12.csv", read_text(HERE / "northern-2026-12.csv"), summer, CONTRACT)
    assert isinstance(result, Refused)
    assert "landed 20 November 2026 08:00 UTC" in result.reason


def test_a_quoted_empty_field_is_read_as_missing(tmp_path: Path):
    path = tmp_path / "f.csv"
    path.write_text('invoice_no,line_no,consignment_ref,weight_kg,amount\n0007101,1,"",820,412.50\n', encoding="utf-8")
    assert apply_version(read_text(path), V1)["consignment_ref"].to_list() == [None]


def test_a_header_that_names_a_column_twice_is_refused(tmp_path: Path):
    path = tmp_path / "f.csv"
    path.write_text("invoice_no,line_no,consignment_ref,weight_kg,amount,amount\n0007101,1,104250,820,412.50,412.50\n")
    header = read_text(path).columns
    assert drift(header, V1) == Drift(added=["amount_duplicated_0"], missing=[])
    assert version_for(header, NOVEMBER, CONTRACT.versions) is None
