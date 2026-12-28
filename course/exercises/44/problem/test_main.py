"""Tests for step 4.3. dbt builds the project from the invented files beside main.py, or from files written in a test,
in a folder of its own, and the tests read the tables it built."""

import csv
import shutil
from datetime import date
from pathlib import Path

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


def test_bounds_the_last_tier_and_the_difference(tmp_path: Path):
    # A weight exactly on a bound is in the tier below it; the last tier has no upper bound; billed minus agreed.
    lines = [
        "Acme Haulage,INV-1,1,ACM-1,ACM-1,delivery,388.00,GBP",
        "Acme Haulage,INV-1,2,ACM-2,ACM-2,delivery,1104.50,GBP",
        "Acme Haulage,INV-1,3,ACM-3,ACM-3,delivery,1450.00,GBP",
        "Acme Haulage,INV-1,4,ACM-4,ACM-4,delivery,420.00,GBP",
    ]
    updates = [
        "ACM-1,1,2026-10-01T09:00:00Z,delivered,acme-a,800,2026-10-01",
        "ACM-2,2,2026-10-01T09:00:00Z,delivered,acme-a,2500,2026-10-01",
        "ACM-3,3,2026-10-01T09:00:00Z,delivered,acme-a,3000,2026-10-01",
        "ACM-4,4,2026-10-01T09:00:00Z,delivered,acme-a,820,2026-10-01",
    ]
    done = build(tmp_path / "build", data=data_folder(tmp_path, lines, updates))
    assert done.ok, done.output[-3000:]
    rows = priced(done.folder)
    assert rows[("INV-1", 1)] == (True, 800, 38800, 0)
    assert rows[("INV-1", 2)] == (True, 2500, 110450, 0)
    assert rows[("INV-1", 3)] == (True, 3000, 145000, 0)
    assert rows[("INV-1", 4)] == (True, 820, 41250, 750)  # billed £7.50 over the card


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
