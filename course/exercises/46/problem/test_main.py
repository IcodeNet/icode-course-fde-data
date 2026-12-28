"""Tests for step 4.4. dbt builds and tests the project from the invented files beside main.py, or from files written
in a test, in a folder of its own, and the tests read what dbt reported."""

import re
import shutil
from pathlib import Path

import duckdb
import pytest

from main import (
    HERE,
    SHIPMENTS,
    STG_LINES,
    Build,
    Outcome,
    build,
    failing_rows,
    model_status,
    models,
    outcomes,
    warned_lines,
)

LINE_HEADER = "carrier,invoice_no,line_no,consignment_ref,ref_key,charge,amount,currency\n"
UPDATE_HEADER = "consignment_ref,update_no,updated_at,status,customer,weight_kg,delivered_on\n"
OCTOBER_LINES = (HERE / "lines.csv").read_text(encoding="utf-8").splitlines()[1:]


@pytest.fixture(scope="module")
def october(tmp_path_factory: pytest.TempPathFactory) -> Build:
    return build(tmp_path_factory.mktemp("october"))


def statuses(folder: Path) -> dict[tuple[str, str, str], tuple[str, int | None]]:
    return {(o.model, o.column, o.test): (o.status, o.failures) for o in outcomes(folder)}


def with_lines(tmp_path: Path, lines: list[str], updates: list[str] | None = None) -> Path:
    """A folder of source files: these lines, October's rate tiers, and these shipment updates or October's. Its
    name has an apostrophe, which the SQL of the sources must double."""
    data = tmp_path / "O'Brien's data"
    data.mkdir()
    (data / "lines.csv").write_text(LINE_HEADER + "".join(row + "\n" for row in lines), encoding="utf-8")
    shutil.copyfile(HERE / "rate_tiers.csv", data / "rate_tiers.csv")
    if updates is None:
        shutil.copyfile(HERE / "shipment_updates.csv", data / "shipment_updates.csv")
    else:
        text = UPDATE_HEADER + "".join(row + "\n" for row in updates)
        (data / "shipment_updates.csv").write_text(text, encoding="utf-8")
    return data


def the(folder: Path, model: str, column: str, test: str) -> Outcome:
    [outcome] = [o for o in outcomes(folder) if (o.model, o.column, o.test) == (model, column, test)]
    return outcome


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
    relationship = the(october.folder, "stg_lines", "ref_key", "relationships")
    assert failing_rows(october.folder, relationship) == [("ACM-104299",)]
    # The warning names the line itself, so a person knows which line of which carrier's invoice to settle.
    assert warned_lines(october.folder, relationship) == [("Acme Haulage", "INV-7003", 3, "ACM-104299")]


def test_the_line_with_no_key_is_found_by_not_null_not_by_the_relationship(october: Build):
    # The relationship test skips a NULL key, as SQL's comparisons do (step 4.1). not_null finds ACM-1O4236's line.
    missing = the(october.folder, "stg_lines", "ref_key", "not_null")
    [row] = failing_rows(october.folder, missing)
    assert row[0] == '"Acme Haulage"/"INV-7004"/1' and row[4] == "ACM-1O4236" and row[5] is None
    assert warned_lines(october.folder, missing) == [("Acme Haulage", "INV-7004", 1, "ACM-1O4236")]


def test_each_lines_key_is_its_carrier_invoice_and_line(october: Build):
    [row] = failing_rows(october.folder, the(october.folder, "stg_lines", "ref_key", "not_null"))
    assert row[0] == '"Acme Haulage"/"INV-7004"/1'


# Each build below runs dbt, which takes seconds, so one build holds several mistakes that dbt reports separately.


@pytest.fixture(scope="module")
def bad_load(tmp_path_factory: pytest.TempPathFactory) -> Build:
    """A month's lines with mistakes that stop the build, two new unmatched lines that share one reference, and
    shipments with two rows for each consignment and one with no reference."""
    tmp_path = tmp_path_factory.mktemp("bad_load")
    lines = [
        *OCTOBER_LINES,
        OCTOBER_LINES[0],  # INV-7001 line 1, sent twice
        OCTOBER_LINES[1].replace(",INV-7001,2,", ",INV-7001, 2,"),  # line 2 again, written " 2" (step 0.1)
        OCTOBER_LINES[2].replace(",INV-7001,3,", ",,3,"),  # no invoice number, so no line_key
        OCTOBER_LINES[3].replace(",INV-7002,1,", ",   ,1,"),  # an invoice number of spaces only: no line_key either
        "Acme Haulage,INV-7006,1,ACM-104237,ACM-104237,delivery,455.00,gbp",  # a currency no contract names
        "Acme Haulage,INV-7007,1,ACM-104300,ACM-104300,delivery,455.00,GBP",  # two lines of two invoices that
        "Acme Haulage,INV-7008,2,acm 104300,ACM-104300,delivery,455.00,GBP",  # share one unknown reference
    ]
    updates = (HERE / "shipment_updates.csv").read_text(encoding="utf-8").splitlines()[1:]
    nameless = "," + updates[0].split(",", 1)[1]
    every_update = "select consignment_ref, customer, weight_kg, delivered_on from {{ ref('stg_shipment_updates') }}"
    data = with_lines(tmp_path, lines, [*updates, nameless])
    return build(tmp_path / "build", project={**models(), "shipments": every_update}, data=data)


def test_a_line_sent_twice_even_with_its_line_number_written_with_a_space_stops_the_build(bad_load: Build):
    # Two keys are shared: INV-7001 line 1 sent twice, and line 2 sent again as " 2", which is the same line.
    assert not bad_load.ok
    assert statuses(bad_load.folder)[("stg_lines", "line_key", "unique")] == ("fail", 2)
    assert model_status(bad_load.folder)["priced_lines"] == "skipped"


def test_a_line_with_no_key_of_its_own_stops_the_build(bad_load: Build):
    # An empty invoice number, and one of spaces only, leave each line with no line_key: not_null on line_key is an
    # error. A key built from the spaces would pass not_null and unique, and the line would reach the mart.
    assert statuses(bad_load.folder)[("stg_lines", "line_key", "not_null")] == ("fail", 2)


def test_a_line_in_a_currency_no_contract_names_stops_the_build(bad_load: Build):
    assert statuses(bad_load.folder)[("stg_lines", "currency", "accepted_values")] == ("fail", 1)


def test_a_shipment_with_two_rows_stops_the_build_before_a_join_counts_it_twice(bad_load: Build):
    assert statuses(bad_load.folder)[("shipments", "consignment_ref", "unique")][0] == "fail"


def test_a_shipment_with_no_reference_stops_the_build(bad_load: Build):
    assert statuses(bad_load.folder)[("shipments", "consignment_ref", "not_null")] == ("fail", 1)


def test_new_unmatched_lines_are_reported_each_by_its_line(bad_load: Build):
    # Two lines share one unknown reference: the warning names each line, not only the reference.
    relationship = the(bad_load.folder, "stg_lines", "ref_key", "relationships")
    assert (relationship.status, relationship.failures) == ("warn", 3)
    assert warned_lines(bad_load.folder, relationship) == [
        ("Acme Haulage", "INV-7003", 3, "ACM-104299"),
        ("Acme Haulage", "INV-7007", 1, "ACM-104300"),
        ("Acme Haulage", "INV-7008", 2, "acm 104300"),
    ]


@pytest.fixture(scope="module")
def matched(tmp_path_factory: pytest.TempPathFactory) -> Build:
    """Lines that all match a shipment, with Acme Northern Freight's INV-7001 line 1 beside Acme Haulage's, and two
    invented lines whose parts hold a "/": carrier "Acme/North" with invoice "INV-1", and carrier "Acme" with invoice
    "North/INV-1". Written with "/" between the parts and nothing more, both would be Acme/North/INV-1/1."""
    tmp_path = tmp_path_factory.mktemp("matched")
    lines = [line for line in OCTOBER_LINES if "ACM-104299" not in line and "ACM-1O4236" not in line]
    northern = OCTOBER_LINES[0].replace("Acme Haulage,", "Acme Northern Freight,")
    slashes = [OCTOBER_LINES[0].replace("Acme Haulage,INV-7001,", parts) for parts in SLASHES]
    return build(tmp_path / "build", data=with_lines(tmp_path, [*lines, northern, *slashes]))


SLASHES = ("Acme/North,INV-1,", "Acme,North/INV-1,")


def test_lines_that_all_match_pass_every_test_and_the_mart_is_built(matched: Build):
    assert matched.ok, matched.output[-3000:]
    assert {status for status, _ in statuses(matched.folder).values()} == {"pass"}
    assert model_status(matched.folder)["priced_lines"] == "success"


def test_two_carriers_may_both_send_an_invoice_with_the_same_number(matched: Build):
    # Step 0.2: the carrier is part of the key. Acme Northern Freight's INV-7001 line 1 is not Acme Haulage's.
    assert statuses(matched.folder)[("stg_lines", "line_key", "unique")] == ("pass", 0)
    with duckdb.connect(str(matched.folder / "acme.duckdb"), read_only=True) as con:
        keys = con.execute("select line_key from stg_lines where invoice_no = 'INV-7001' and line_no = 1").fetchall()
    assert sorted(keys) == [('"Acme Haulage"/"INV-7001"/1',), ('"Acme Northern Freight"/"INV-7001"/1',)]


def test_a_slash_inside_a_carrier_or_an_invoice_number_does_not_make_two_lines_share_a_key(matched: Build):
    with duckdb.connect(str(matched.folder / "acme.duckdb"), read_only=True) as con:
        keys = con.execute("select line_key from stg_lines where carrier in ('Acme/North', 'Acme')").fetchall()
    assert sorted(keys) == [('"Acme"/"North/INV-1"/1',), ('"Acme/North"/"INV-1"/1',)]


# Models that dbt refuses to build


@pytest.fixture(scope="module")
def refused(tmp_path_factory: pytest.TempPathFactory) -> Build:
    """Shipments whose query breaks its contract three ways, and a line whose amount has a third decimal place."""
    tmp_path = tmp_path_factory.mktemp("refused")
    changed = SHIPMENTS.replace(
        "select consignment_ref, customer, weight_kg, delivered_on\n",
        "select consignment_ref, customer, cast(weight_kg as varchar) as weight_kg, status\n",
    )
    assert changed != SHIPMENTS
    lines = [*OCTOBER_LINES[1:], OCTOBER_LINES[0].replace(",412.50,", ",41.255,")]
    return build(tmp_path / "build", project={**models(), "shipments": changed}, data=with_lines(tmp_path, lines))


def test_the_contract_refuses_a_wrong_type_a_missing_column_and_a_column_it_does_not_name(refused: Build):
    assert not refused.ok
    assert model_status(refused.folder)["shipments"] == "error"
    assert model_status(refused.folder)["priced_lines"] == "skipped"
    assert "enforced contract" in refused.output
    # dbt prints a table of the columns that do not fit: name, type in the query, type in the contract, reason.
    assert re.search(r"\|\s*weight_kg\s*\|\s*VARCHAR\s*\|\s*INTEGER\s*\|\s*data type mismatch", refused.output)
    assert re.search(r"\|\s*status\s*\|\s*VARCHAR\s*\|\s*\|\s*missing in contract", refused.output)
    assert re.search(r"\|\s*delivered_on\s*\|\s*\|\s*DATE\s*\|\s*missing in definition", refused.output)


def sql_path(path: Path) -> str:
    """A path as SQL text in single quotes, each apostrophe doubled."""
    return "'" + path.as_posix().replace("'", "''") + "'"


@pytest.mark.parametrize(("amount", "pence"), [("4,35", None), ("1,04.50", None), ("1,204.50", 120450)])
def test_an_amount_is_read_only_when_its_commas_are_between_groups_of_three_digits(
    tmp_path: Path, amount: str, pence: int | None
):
    # The given stg_lines run straight on DuckDB, faster than a build. 4,35 is a decimal comma (four euros
    # thirty-five): with the commas removed before the check, it would be 43500 pence. Step 2.1 refuses it.
    lines = tmp_path / "lines.csv"
    lines.write_text(
        LINE_HEADER + f'Acme Euro Transport,INV-1,1,ACM-1,ACM-1,delivery,"{amount}",EUR\n', encoding="utf-8"
    )
    sql = STG_LINES.replace("{{ source('acme', 'lines') }}", f"read_csv({sql_path(lines)}, all_varchar = true)")
    if pence is None:
        with pytest.raises(duckdb.Error, match=re.escape(amount)):
            duckdb.sql(sql).fetchall()
    else:
        assert duckdb.sql(f"select billed_minor from ({sql})").fetchall() == [(pence,)]


def test_an_amount_with_a_third_decimal_place_stops_the_build_instead_of_being_rounded(refused: Build):
    assert "41.255" in refused.output
    assert model_status(refused.folder)["stg_lines"] == "error"
