"""Tests for step 4.5. PySpark runs in local mode on the invented files beside main.py, or on rows written in a test,
and DuckDB answers the same questions to compare. PySpark needs a Java runtime: without one, every test is skipped."""

import csv
import os
import shutil
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import duckdb
import pytest
from pyspark.sql import DataFrame, SparkSession

from main import HERE, in_order, latest, priced, session, staged_lines, staged_tiers, staged_updates

# PySpark runs on Java. Without a Java runtime every test here is skipped, with this reason, instead of failing.
pytestmark = pytest.mark.skipif(
    shutil.which("java") is None and not os.environ.get("JAVA_HOME"),
    reason="PySpark needs a Java runtime: install one from https://adoptium.net/, then `java -version` checks it",
)

UPDATE_HEADER = "consignment_ref,update_no,updated_at,status,customer,weight_kg,delivered_on\n"
LINE_HEADER = "carrier,invoice_no,line_no,consignment_ref,ref_key,charge,amount,currency\n"

# Step 4.3's mart in DuckDB, over the same files: the answers PySpark must give.
DUCKDB_PRICED = """
with
l as (
    select carrier, invoice_no, cast(line_no as integer) as line_no, consignment_ref, ref_key, charge, currency,
           cast(cast(replace(amount, ',', '') as decimal(12, 2)) * 100 as bigint) as billed_minor
    from read_csv('{lines}', all_varchar = true)
),
u as (
    select consignment_ref, cast(update_no as integer) as update_no, cast(updated_at as timestamptz) as updated_at,
           customer, cast(weight_kg as integer) as weight_kg
    from read_csv('{updates}', all_varchar = true)
),
s as (
    select * from (
        select *, row_number() over (partition by consignment_ref order by updated_at desc, update_no desc) as n
        from u
    ) where n = 1
),
t as (
    select currency, cast(over_kg as integer) as over_kg, cast(up_to_kg as integer) as up_to_kg,
           cast(cast(price as decimal(12, 2)) * 100 as bigint) as price_minor
    from read_csv('{tiers}', all_varchar = true)
)
select l.carrier, l.invoice_no, l.line_no, l.consignment_ref, l.charge, l.currency, l.billed_minor,
       s.consignment_ref is not null as matched, s.weight_kg, t.price_minor as agreed_minor,
       l.billed_minor - t.price_minor as difference_minor
from l
left join s on l.ref_key = s.consignment_ref
left join t on l.charge = 'delivery' and l.currency = t.currency and s.weight_kg > t.over_kg
    and (s.weight_kg <= t.up_to_kg or t.up_to_kg is null)
order by l.invoice_no, l.line_no
"""


@pytest.fixture(scope="module")
def spark() -> Iterator[SparkSession]:
    started = session()
    yield started
    started.stop()


def october(spark: SparkSession) -> DataFrame:
    return priced(staged_lines(spark), latest(staged_updates(spark)), staged_tiers(spark))


def duckdb_answers(lines: Path, updates: Path, tiers: Path) -> list[tuple[object, ...]]:
    sql = DUCKDB_PRICED.format(lines=lines.as_posix(), updates=updates.as_posix(), tiers=tiers.as_posix())
    return duckdb.sql(sql).fetchall()


def by_key(rows: list[tuple[object, ...]]) -> dict[tuple[object, object], tuple[object, ...]]:
    # (invoice_no, line_no) -> (matched, weight_kg, agreed_minor, difference_minor)
    return {(row[1], row[2]): row[7:] for row in rows}


# latest


def test_the_latest_updates_are_step_0_2s_shipments(spark: SparkSession):
    with (HERE / "shipments.csv").open(encoding="utf-8", newline="") as file:
        expected = [
            (row["consignment_ref"], row["customer"], int(row["weight_kg"]), date.fromisoformat(row["delivered_on"]))
            for row in csv.DictReader(file)
        ]
    found = [tuple(row) for row in latest(staged_updates(spark)).orderBy("consignment_ref").collect()]
    assert found == expected


def test_the_latest_update_does_not_depend_on_the_order_the_rows_arrive_in(spark: SparkSession):
    updates = staged_updates(spark)
    reversed_and_spread = updates.orderBy("update_no", ascending=False).repartition(3)
    first = {row.consignment_ref: row.weight_kg for row in latest(updates).collect()}
    second = {row.consignment_ref: row.weight_kg for row in latest(reversed_and_spread).collect()}
    assert first == second
    assert first["ACM-104233"] == 2400  # updates 6 and 7 share a time; update 7, the re-weighing, is later


def test_times_are_compared_as_moments_with_their_offset(spark: SparkSession, tmp_path: Path):
    # 10:30 at +01:00 is 09:30 UTC: earlier than 10:00 UTC.
    path = tmp_path / "updates.csv"
    path.write_text(
        UPDATE_HEADER
        + "ACM-1,1,2026-10-01T10:00:00Z,delivered,acme-a,120,2026-10-01\n"
        + "ACM-1,2,2026-10-01T10:30:00+01:00,booked,acme-a,100,\n",
        encoding="utf-8",
    )
    [row] = latest(staged_updates(spark, path)).collect()
    assert row.weight_kg == 120


# priced and in_order


def test_pyspark_prices_october_exactly_as_duckdb_does(spark: SparkSession):
    expected = duckdb_answers(HERE / "lines.csv", HERE / "shipment_updates.csv", HERE / "rate_tiers.csv")
    assert in_order(october(spark)) == expected


def test_every_line_is_kept_matched_or_not(spark: SparkSession):
    rows = by_key(in_order(october(spark)))
    assert len(rows) == 13
    assert rows[("INV-7003", 3)] == (False, None, None, None)
    assert rows[("INV-7004", 1)] == (False, None, None, None)


def test_only_delivery_lines_in_the_cards_currency_are_priced(spark: SparkSession):
    rows = by_key(in_order(october(spark)))
    assert rows[("INV-7003", 1)] == (True, 640, None, None)  # euros
    assert rows[("INV-7001", 2)] == (True, 820, None, None)  # the fuel surcharge
    assert rows[("INV-7002", 1)] == (True, 2400, 110450, 0)


def test_the_rows_come_back_in_invoice_and_line_order(spark: SparkSession):
    keys = [(row[1], row[2]) for row in in_order(october(spark))]
    assert keys == sorted(keys)
    assert keys[0] == ("CN-7101", 1) and keys[-1] == ("INV-7005", 1)


def test_bounds_the_last_tier_and_the_difference_agree_with_duckdb(spark: SparkSession, tmp_path: Path):
    lines, updates = tmp_path / "lines.csv", tmp_path / "updates.csv"
    lines.write_text(
        LINE_HEADER
        + "Acme Haulage,INV-1,1,ACM-1,ACM-1,delivery,388.00,GBP\n"
        + "Acme Haulage,INV-1,2,ACM-2,ACM-2,delivery,1104.50,GBP\n"
        + "Acme Haulage,INV-1,3,ACM-3,ACM-3,delivery,1450.00,GBP\n"
        + "Acme Haulage,INV-1,4,ACM-4,ACM-4,delivery,420.00,GBP\n",
        encoding="utf-8",
    )
    updates.write_text(
        UPDATE_HEADER
        + "ACM-1,1,2026-10-01T09:00:00Z,delivered,acme-a,800,2026-10-01\n"
        + "ACM-2,2,2026-10-01T09:00:00Z,delivered,acme-a,2500,2026-10-01\n"
        + "ACM-3,3,2026-10-01T09:00:00Z,delivered,acme-a,3000,2026-10-01\n"
        + "ACM-4,4,2026-10-01T09:00:00Z,delivered,acme-a,820,2026-10-01\n",
        encoding="utf-8",
    )
    tiers = HERE / "rate_tiers.csv"
    shipments = latest(staged_updates(spark, updates))
    found = in_order(priced(staged_lines(spark, lines), shipments, staged_tiers(spark, tiers)))
    assert found == duckdb_answers(lines, updates, tiers)
    assert [row[9:] for row in found] == [(38800, 0), (110450, 0), (145000, 0), (41250, 750)]


def test_the_matched_lines_add_up_to_step_4_1s_totals(spark: SparkSession):
    totals: dict[str, int] = {}
    for row in in_order(october(spark)):
        if row[7]:
            totals[row[5]] = totals.get(row[5], 0) + row[6]
    assert totals == {"EUR": 69760, "GBP": 278213}
