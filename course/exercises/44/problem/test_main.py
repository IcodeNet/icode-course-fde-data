"""Tests for step 4.3. dbt builds the project from the invented files beside main.py, or from files written in a test,
in a folder of its own, and the tests read the tables it built."""

import csv
import re
import shutil
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import duckdb
import pytest

from main import HERE, Build, build, depends_on, models, query, run_order, stg_lines_sql

LINE_HEADER = "carrier,invoice_no,line_no,consignment_ref,ref_key,charge,amount,currency\n"
UPDATE_HEADER = "consignment_ref,update_no,updated_at,status,customer,weight_kg,delivered_on\n"


@pytest.fixture(scope="module")
def october(tmp_path_factory: pytest.TempPathFactory) -> Build:
    done = build(tmp_path_factory.mktemp("october"))
    assert done.ok, done.output[-3000:]
    return done


def priced(folder: Path) -> dict[tuple[str, int], tuple[object, ...]]:
    rows = query(
        folder,
        "select invoice_no, line_no, matched, weight_kg, agreed_minor, difference_minor from priced_lines",
    )
    keys = [(invoice_no, line_no) for invoice_no, line_no, *_ in rows]
    # A line in the mart twice would count its money twice: check it before the rows become a dict by their key.
    assert len(keys) == len(set(keys)), f"a line is in the mart more than once: {sorted(keys)}"
    return {(invoice_no, line_no): tuple(rest) for invoice_no, line_no, *rest in rows}


def data_folder(tmp_path: Path, lines: list[str], updates: list[str]) -> Path:
    """A folder of source files: these lines and shipment updates, and the October rate card's tiers."""
    data = tmp_path / "data"
    data.mkdir()
    (data / "lines.csv").write_text(LINE_HEADER + "".join(row + "\n" for row in lines), encoding="utf-8")
    (data / "shipment_updates.csv").write_text(UPDATE_HEADER + "".join(r + "\n" for r in updates), encoding="utf-8")
    shutil.copyfile(HERE / "rate_tiers.csv", data / "rate_tiers.csv")
    return data


# The build, and the order ref gives


def test_dbt_builds_every_model(october: Build):
    assert sorted(run_order(october.folder)) == sorted(models())


def test_each_model_is_built_after_the_models_it_refs(october: Build):
    order = run_order(october.folder)
    assert order.index("stg_shipment_updates") < order.index("shipments")
    for model in ("stg_lines", "shipments", "stg_rate_tiers"):
        assert order.index(model) < order.index("priced_lines")


def test_staging_reads_its_source_and_the_mart_reads_only_models(october: Build):
    assert depends_on(october.folder, "stg_lines") == ["source.acme_freight.acme.lines"]
    assert depends_on(october.folder, "shipments") == ["model.acme_freight.stg_shipment_updates"]
    assert depends_on(october.folder, "priced_lines") == [
        "model.acme_freight.shipments",
        "model.acme_freight.stg_lines",
        "model.acme_freight.stg_rate_tiers",
    ]


# stg_lines


def test_staging_casts_each_column_that_is_not_text(october: Build):
    kinds = dict(query(october.folder, "select column_name, column_type from (describe stg_lines)"))
    assert kinds == {
        "carrier": "VARCHAR",
        "invoice_no": "VARCHAR",
        "line_no": "INTEGER",
        "consignment_ref": "VARCHAR",
        "ref_key": "VARCHAR",
        "charge": "VARCHAR",
        "currency": "VARCHAR",
        "billed_minor": "BIGINT",
    }


def test_staging_reads_each_amount_as_exact_pence(october: Build):
    rows = dict(
        ((invoice_no, line_no), minor)
        for invoice_no, line_no, minor in query(
            october.folder, "select invoice_no, line_no, billed_minor from stg_lines"
        )
    )
    assert len(rows) == 13
    assert rows[("INV-7002", 1)] == 110450  # written "1,104.50"
    assert rows[("INV-7001", 2)] == 3713
    assert rows[("CN-7101", 1)] == -4500


# shipments


def test_shipments_are_the_latest_update_of_each_consignment(october: Build):
    with (HERE / "shipments.csv").open(encoding="utf-8", newline="") as file:
        expected = [
            (row["consignment_ref"], row["customer"], int(row["weight_kg"]), date.fromisoformat(row["delivered_on"]))
            for row in csv.DictReader(file)
        ]
    assert query(october.folder, "select * from shipments order by consignment_ref") == expected


@pytest.fixture(scope="module")
def corrections(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Build]:
    """One build of made-up files, because each build takes seconds: updates that correct each other (ACM-1 to 4) and
    weights on and past the tiers' bounds (ACM-11 to 14, invoice INV-2), from a folder with an apostrophe in its name,
    on a computer whose time zone is Tokyo's (UTC+09:00), as a learner's might be."""
    tmp_path = tmp_path_factory.mktemp("corrections") / "O'Brien"
    tmp_path.mkdir()
    updates = [
        # A depot's re-weighing brings the weight down and corrects the date: the latest update is kept whole.
        "ACM-1,1,2026-10-01T09:00:00Z,delivered,acme-a,820,2026-10-02",
        "ACM-1,2,2026-10-01T10:00:00Z,re-weighed,acme-a,800,2026-10-01",
        # The latest update has no delivery date yet.
        "ACM-2,3,2026-10-01T09:00:00Z,delivered,acme-a,820,2026-10-02",
        "ACM-2,4,2026-10-01T10:00:00Z,booked,acme-a,760,",
        # An update with no time is never the latest.
        "ACM-3,5,2026-10-01T09:00:00Z,delivered,acme-a,820,2026-10-01",
        "ACM-3,6,,re-weighed,acme-a,760,2026-10-01",
        # 10:00 with no offset is 10:00 UTC, later than 09:30 UTC; read in Tokyo's time it would be 01:00 UTC.
        "ACM-4,7,2026-10-01T10:00:00,delivered,acme-a,820,2026-10-01",
        "ACM-4,8,2026-10-01T10:30:00+01:00,booked,acme-a,760,",
        # Weights on a tier's bound, past the last bound, and inside a tier.
        "ACM-11,11,2026-10-01T09:00:00Z,delivered,acme-a,800,2026-10-01",
        "ACM-12,12,2026-10-01T09:00:00Z,delivered,acme-a,2500,2026-10-01",
        "ACM-13,13,2026-10-01T09:00:00Z,delivered,acme-a,3000,2026-10-01",
        "ACM-14,14,2026-10-01T09:00:00Z,delivered,acme-a,820,2026-10-01",
    ]
    lines = [
        *(f"Acme Haulage,INV-1,{n},ACM-{n},ACM-{n},delivery,412.50,GBP" for n in range(1, 5)),
        "Acme Haulage,INV-2,1,ACM-11,ACM-11,delivery,388.00,GBP",
        "Acme Haulage,INV-2,2,ACM-12,ACM-12,delivery,1104.50,GBP",
        "Acme Haulage,INV-2,3,ACM-13,ACM-13,delivery,1450.00,GBP",
        "Acme Haulage,INV-2,4,ACM-14,ACM-14,delivery,420.00,GBP",
    ]
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("TZ", "Asia/Tokyo")
        done = build(tmp_path / "build", data=data_folder(tmp_path, lines, updates))
    yield done


def corrected(done: Build) -> dict[str, tuple[object, ...]]:
    assert done.ok, done.output[-3000:]
    rows = query(done.folder, "select consignment_ref, weight_kg, delivered_on from shipments")
    return {ref: (weight, delivered) for ref, weight, delivered in rows}


def test_the_latest_update_is_kept_whole_even_when_its_weight_and_date_are_lower(corrections: Build):
    # Not the largest of each column, which a GROUP BY with max() would give.
    assert corrected(corrections)["ACM-1"] == (800, date(2026, 10, 1))
    assert corrected(corrections)["ACM-2"] == (760, None)


def test_an_update_with_no_time_is_never_the_latest(corrections: Build):
    assert corrected(corrections)["ACM-3"] == (820, date(2026, 10, 1))


def test_a_time_with_no_offset_is_read_as_utc_whatever_the_computers_time_zone(corrections: Build):
    assert corrected(corrections)["ACM-4"] == (820, date(2026, 10, 1))


def test_a_project_whose_files_are_in_a_folder_with_an_apostrophe_builds(corrections: Build):
    assert corrections.ok, corrections.output[-3000:]
    assert "O'Brien" in str(corrections.folder)
    assert len(priced(corrections.folder)) == 8


def sql_path(path: Path) -> str:
    """A path as SQL text in single quotes, each apostrophe doubled."""
    return "'" + path.as_posix().replace("'", "''") + "'"


def staged_amounts(tmp_path: Path, amount: str) -> list[tuple[object, ...]]:
    """`stg_lines_sql()` run straight on DuckDB, with its `source('acme', 'lines')` replaced by a file of one line with
    this amount. Seconds faster than a dbt build, and the same DuckDB."""
    lines = tmp_path / "lines.csv"
    lines.write_text(
        LINE_HEADER + f'Acme Euro Transport,INV-1,1,ACM-1,ACM-1,delivery,"{amount}",EUR\n', encoding="utf-8"
    )
    source = re.compile(r"\{\{\s*source\s*\(\s*['\"]acme['\"]\s*,\s*['\"]lines['\"]\s*\)\s*\}\}")
    sql, found = source.subn(f"read_csv({sql_path(lines)}, all_varchar = true)", stg_lines_sql())
    assert found == 1, "stg_lines reads the source with {{ source('acme', 'lines') }}"
    return duckdb.sql(f"select billed_minor from ({sql})").fetchall()


@pytest.mark.parametrize("amount", ["4,35", "1,04.50"])
def test_an_amount_whose_commas_are_not_between_groups_of_three_digits_is_refused(tmp_path: Path, amount: str):
    # Step 2.1 refuses both. 4,35 is a decimal comma (four euros thirty-five): with the commas removed before the
    # check, it would become 43500 pence, a hundred times too much, and 1,04.50 would become 10450.
    with pytest.raises(duckdb.Error, match=re.escape(amount)):
        staged_amounts(tmp_path, amount)


@pytest.mark.parametrize(("amount", "pence"), [("1,204.50", 120450), ("1204.50", 120450), ("-45.00", -4500)])
def test_an_amount_step_2_1_reads_is_read_as_exact_pence(tmp_path: Path, amount: str, pence: int):
    assert staged_amounts(tmp_path, amount) == [(pence,)]


def test_an_amount_with_a_third_decimal_place_stops_the_build_instead_of_being_rounded(tmp_path: Path):
    # Acme Northern Freight's file holds 41.255. decimal(12, 2) alone would make it 4126 pence without a word.
    lines = ["Acme Haulage,INV-1,1,ACM-1,ACM-1,delivery,41.255,GBP"]
    updates = ["ACM-1,1,2026-10-01T09:00:00Z,delivered,acme-a,800,2026-10-01"]
    done = build(tmp_path / "build", data=data_folder(tmp_path, lines, updates))
    assert not done.ok
    assert "41.255" in done.output
    built = {name for (name,) in query(done.folder, "select table_name from information_schema.tables")}
    assert "stg_lines" not in built and "priced_lines" not in built


# priced_lines


def test_every_line_reaches_the_mart_matched_or_not(october: Build):
    rows = priced(october.folder)
    assert len(rows) == 13
    unmatched = sorted(key for key, (matched, *_) in rows.items() if not matched)
    assert unmatched == [("INV-7003", 3), ("INV-7004", 1)]
    for key in unmatched:
        assert rows[key] == (False, None, None, None)


def test_each_delivery_line_in_pounds_is_priced_by_its_weight_tier(october: Build):
    rows = priced(october.folder)
    assert {key: (weight, agreed) for key, (_, weight, agreed, _) in rows.items() if agreed is not None} == {
        ("INV-7001", 1): (820, 41250),
        ("INV-7001", 3): (760, 38800),
        ("INV-7002", 1): (2400, 110450),
        ("INV-7002", 3): (610, 29500),
        ("INV-7005", 1): (900, 45500),
    }
    # October's lines are billed at the card's prices (step 2.5 finds the one difference in the file it corrects).
    assert {difference for _, _, agreed, difference in rows.values() if agreed is not None} == {0}


def test_a_line_in_another_currency_or_for_another_charge_is_not_priced_here(october: Build):
    rows = priced(october.folder)
    assert rows[("INV-7003", 1)] == (True, 640, None, None)  # a delivery in euros: the card is in pounds
    assert rows[("INV-7001", 2)] == (True, 820, None, None)  # the fuel surcharge: step 2.5 prices it
    assert rows[("CN-7101", 1)] == (True, 530, None, None)  # a credit note for a tail lift


def test_the_matched_lines_add_up_to_step_4_1s_totals(october: Build):
    totals = query(
        october.folder,
        "select currency, sum(billed_minor) from priced_lines where matched group by currency order by currency",
    )
    assert totals == [("EUR", 69760), ("GBP", 278213)]


def test_bounds_the_last_tier_and_the_difference(corrections: Build):
    # A weight exactly on a bound is in the tier below it; the last tier has no upper bound; billed minus agreed.
    assert corrections.ok, corrections.output[-3000:]
    rows = priced(corrections.folder)
    assert rows[("INV-2", 1)] == (True, 800, 38800, 0)
    assert rows[("INV-2", 2)] == (True, 2500, 110450, 0)
    assert rows[("INV-2", 3)] == (True, 3000, 145000, 0)
    assert rows[("INV-2", 4)] == (True, 820, 41250, 750)  # billed £7.50 over the card


def test_a_fix_made_in_staging_reaches_the_mart(tmp_path: Path):
    # Acme Haulage confirms that ACM-1O4236, typed with a letter O, is ACM-104236. The fix goes in staging, once.
    fixed = (
        "select * replace (case when consignment_ref = 'ACM-1O4236' then 'ACM-104236' else ref_key end as ref_key)"
        f" from ({stg_lines_sql()})"
    )
    done = build(tmp_path / "build", project={**models(), "stg_lines": fixed})
    assert done.ok, done.output[-3000:]
    # ACM-104236 weighs 530 kg: the 500 to 650 kg tier, £295.00, billed £330.00.
    assert priced(done.folder)[("INV-7004", 1)] == (True, 530, 29500, 3500)
