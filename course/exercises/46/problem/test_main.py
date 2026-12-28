"""Tests for step 4.4. dbt builds and tests the project from the invented files beside main.py, or from files written
in a test, in a folder of its own, and the tests read what dbt reported."""

import re
import shutil
from pathlib import Path

import pytest

from main import HERE, SHIPMENTS, Build, build, failing_rows, model_status, models, outcomes

LINE_HEADER = "carrier,invoice_no,line_no,consignment_ref,ref_key,charge,amount,currency\n"
OCTOBER_LINES = (HERE / "lines.csv").read_text(encoding="utf-8").splitlines()[1:]


@pytest.fixture(scope="module")
def october(tmp_path_factory: pytest.TempPathFactory) -> Build:
    return build(tmp_path_factory.mktemp("october"))


def statuses(folder: Path) -> dict[tuple[str, str, str], tuple[str, int | None]]:
    return {(o.model, o.column, o.test): (o.status, o.failures) for o in outcomes(folder)}


def with_lines(tmp_path: Path, lines: list[str]) -> Path:
    """A folder of source files: these lines, and October's shipment updates and rate tiers."""
    data = tmp_path / "data"
    data.mkdir()
    (data / "lines.csv").write_text(LINE_HEADER + "".join(row + "\n" for row in lines), encoding="utf-8")
    for name in ("shipment_updates.csv", "rate_tiers.csv"):
        shutil.copyfile(HERE / name, data / name)
    return data


# October


def test_october_builds_every_model_with_two_warnings(october: Build):
    assert october.ok, october.output[-3000:]
    assert set(model_status(october.folder).values()) == {"success"}
    assert statuses(october.folder) == {
        ("shipments", "consignment_ref", "not_null"): ("pass", 0),
        ("shipments", "consignment_ref", "unique"): ("pass", 0),
        ("stg_lines", "currency", "accepted_values"): ("pass", 0),
        ("stg_lines", "line_key", "not_null"): ("pass", 0),
        ("stg_lines", "line_key", "unique"): ("pass", 0),
        ("stg_lines", "ref_key", "not_null"): ("warn", 1),
        ("stg_lines", "ref_key", "relationships"): ("warn", 1),
    }


def test_the_relationship_test_names_the_reference_that_matches_no_shipment(october: Build):
    [relationship] = [o for o in outcomes(october.folder) if o.test == "relationships"]
    assert failing_rows(october.folder, relationship) == [("ACM-104299",)]


def test_the_line_with_no_key_is_found_by_not_null_not_by_the_relationship(october: Build):
    # The relationship test skips a NULL key, as SQL's comparisons do (step 4.1). not_null finds ACM-1O4236's line.
    [missing] = [o for o in outcomes(october.folder) if (o.column, o.test) == ("ref_key", "not_null")]
    [row] = failing_rows(october.folder, missing)
    assert row[0] == "INV-7004/1" and row[4] == "ACM-1O4236" and row[5] is None


# Tests that stop the build


def test_a_line_sent_twice_or_in_a_currency_no_contract_names_stops_the_build_before_the_mart(tmp_path: Path):
    unknown = "Acme Haulage,INV-7006,1,ACM-104237,ACM-104237,delivery,455.00,gbp"
    done = build(tmp_path / "build", data=with_lines(tmp_path, [*OCTOBER_LINES, OCTOBER_LINES[0], unknown]))
    assert not done.ok
    assert statuses(done.folder)[("stg_lines", "line_key", "unique")] == ("fail", 1)
    assert statuses(done.folder)[("stg_lines", "currency", "accepted_values")] == ("fail", 1)
    assert model_status(done.folder)["priced_lines"] == "skipped"


def test_a_shipment_with_two_rows_stops_the_build_before_a_join_counts_it_twice(tmp_path: Path):
    every_update = "select consignment_ref, customer, weight_kg, delivered_on from {{ ref('stg_shipment_updates') }}"
    done = build(tmp_path / "build", project={**models(), "shipments": every_update})
    assert not done.ok
    assert statuses(done.folder)[("shipments", "consignment_ref", "unique")][0] == "fail"
    assert model_status(done.folder)["priced_lines"] == "skipped"


# The contract


def test_the_contract_refuses_a_column_of_the_wrong_type_and_a_column_it_does_not_name(tmp_path: Path):
    changed = SHIPMENTS.replace(
        "select consignment_ref, customer, weight_kg, delivered_on\n",
        "select consignment_ref, customer, cast(weight_kg as varchar) as weight_kg, delivered_on, status\n",
    )
    done = build(tmp_path / "build", project={**models(), "shipments": changed})
    assert not done.ok
    assert model_status(done.folder)["shipments"] == "error"
    assert model_status(done.folder)["priced_lines"] == "skipped"
    assert "enforced contract" in done.output
    # dbt prints a table of the columns that do not fit: name, type in the query, type in the contract, reason.
    assert re.search(r"\|\s*weight_kg\s*\|\s*VARCHAR\s*\|\s*INTEGER\s*\|\s*data type mismatch", done.output)
    assert re.search(r"\|\s*status\s*\|\s*VARCHAR\s*\|\s*\|\s*missing in contract", done.output)


# Unmatched lines do not stop the build


def test_a_new_unmatched_line_is_reported_and_the_mart_is_still_built(tmp_path: Path):
    lines = [*OCTOBER_LINES, "Acme Haulage,INV-7006,1,ACM-104300,ACM-104300,delivery,455.00,GBP"]
    done = build(tmp_path / "build", data=with_lines(tmp_path, lines))
    assert done.ok, done.output[-3000:]
    [relationship] = [o for o in outcomes(done.folder) if o.test == "relationships"]
    assert (relationship.status, failing_rows(done.folder, relationship)) == (
        "warn",
        [("ACM-104299",), ("ACM-104300",)],
    )
    assert model_status(done.folder)["priced_lines"] == "success"


def test_lines_that_all_match_pass_every_test(tmp_path: Path):
    matched = [line for line in OCTOBER_LINES if "ACM-104299" not in line and "ACM-1O4236" not in line]
    done = build(tmp_path / "build", data=with_lines(tmp_path, matched))
    assert done.ok, done.output[-3000:]
    assert {status for status, _ in statuses(done.folder).values()} == {"pass"}
