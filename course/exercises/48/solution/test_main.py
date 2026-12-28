"""Tests for step 4.5. PySpark runs in local mode on the invented files beside main.py, or on rows written in a test,
and DuckDB answers the same questions to compare. PySpark needs Java 17 or later: without it, the first test fails
with how to install it, and every other test is skipped."""

import csv
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import duckdb
import pytest
from pyspark.sql import DataFrame, SparkSession

from main import HERE, in_order, java_problem, latest, priced, session, staged_lines, staged_tiers, staged_updates

# Checked once: `java -version` of the Java that PySpark would start. None when it is Java 17 or later.
JAVA_PROBLEM = java_problem()

UPDATE_HEADER = "consignment_ref,update_no,updated_at,status,customer,weight_kg,delivered_on\n"
LINE_HEADER = "carrier,invoice_no,line_no,consignment_ref,ref_key,charge,amount,currency\n"

# Step 4.3's mart in DuckDB, over the same files: the answers PySpark must give.
DUCKDB_PRICED = """
with
l as (
    select carrier, invoice_no, cast(line_no as integer) as line_no, consignment_ref, ref_key, charge, currency,
           cast(cast(replace(amount, ',', '') as decimal(12, 2)) * 100 as bigint) as billed_minor
    from read_csv({lines}, all_varchar = true)
),
u as (
    select consignment_ref, cast(update_no as integer) as update_no, cast(updated_at as timestamptz) as updated_at,
           customer, cast(weight_kg as integer) as weight_kg
    from read_csv({updates}, all_varchar = true)
),
s as (
    select * from (
        select *, row_number() over (
            partition by consignment_ref order by updated_at desc nulls last, update_no desc nulls last
        ) as n
        from u
    ) where n = 1
),
t as (
    select currency, cast(over_kg as integer) as over_kg, cast(up_to_kg as integer) as up_to_kg,
           cast(cast(price as decimal(12, 2)) * 100 as bigint) as price_minor
    from read_csv({tiers}, all_varchar = true)
)
select l.carrier, l.invoice_no, l.line_no, l.consignment_ref, l.charge, l.currency, l.billed_minor,
       s.consignment_ref is not null as matched, s.weight_kg, t.price_minor as agreed_minor,
       l.billed_minor - t.price_minor as difference_minor
from l
left join s on l.ref_key = s.consignment_ref
left join t on l.charge = 'delivery' and l.currency = t.currency and s.weight_kg > t.over_kg
    and (s.weight_kg <= t.up_to_kg or t.up_to_kg is null)
order by l.carrier, l.invoice_no, l.line_no
"""


def test_java_17_or_later_is_installed():
    # Red, with the reason, so that a starter run without Java is not green with nothing written.
    assert JAVA_PROBLEM is None, JAVA_PROBLEM


@pytest.fixture(scope="module")
def spark() -> Iterator[SparkSession]:
    if JAVA_PROBLEM is not None:
        pytest.skip(JAVA_PROBLEM)
    started = session()
    yield started
    started.stop()


def october(spark: SparkSession) -> DataFrame:
    return priced(staged_lines(spark), latest(staged_updates(spark)), staged_tiers(spark))


@pytest.fixture(scope="module")
def october_rows(spark: SparkSession) -> list[tuple[object, ...]]:
    """October's priced lines, as in_order collects them: computed once, because each Spark job takes seconds."""
    return in_order(october(spark))


def sql_path(path: Path) -> str:
    return "'" + path.as_posix().replace("'", "''") + "'"  # SQL text in single quotes, each apostrophe doubled


def duckdb_answers(lines: Path, updates: Path, tiers: Path) -> list[tuple[object, ...]]:
    sql = DUCKDB_PRICED.format(lines=sql_path(lines), updates=sql_path(updates), tiers=sql_path(tiers))
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")  # a time with no offset is UTC, as in Spark's session
    return con.execute(sql).fetchall()


def by_key(rows: list[tuple[object, ...]]) -> dict[tuple[object, object], tuple[object, ...]]:
    # (invoice_no, line_no) -> (matched, weight_kg, agreed_minor, difference_minor). October has one carrier.
    keys = [(row[0], row[1], row[2]) for row in rows]
    assert len(keys) == len(set(keys)), f"a line is in the mart more than once: {keys}"
    return {(row[1], row[2]): row[7:] for row in rows}


def write(path: Path, header: str, *rows: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(header + "".join(row + "\n" for row in rows), encoding="utf-8")
    return path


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


@pytest.fixture(scope="module")
def corrections(spark: SparkSession, tmp_path_factory: pytest.TempPathFactory) -> dict[str, tuple[object, ...]]:
    """The latest update of consignments whose updates correct each other, from one file, by consignment."""
    path = write(
        tmp_path_factory.mktemp("corrections") / "updates.csv",
        UPDATE_HEADER,
        # A depot's re-weighing brings the weight down and corrects the date.
        "ACM-1,1,2026-10-01T09:00:00Z,delivered,acme-a,120,2026-10-02",
        "ACM-1,2,2026-10-01T10:00:00Z,re-weighed,acme-a,100,2026-10-01",
        # The latest update has no delivery date yet.
        "ACM-2,3,2026-10-01T09:00:00Z,delivered,acme-b,50,2026-10-02",
        "ACM-2,4,2026-10-01T10:00:00Z,booked,acme-b,40,",
        # An update with no time.
        "ACM-3,5,2026-10-01T09:00:00Z,delivered,acme-a,120,2026-10-01",
        "ACM-3,6,,re-weighed,acme-a,100,2026-10-01",
        # A time with no offset, against 10:30 at +01:00, which is 09:30 UTC.
        "ACM-4,7,2026-10-01T10:00:00,delivered,acme-a,120,2026-10-01",
        "ACM-4,8,2026-10-01T10:30:00+01:00,booked,acme-a,100,",
        # 10:00 UTC written with its Z, against 10:30 at +01:00 again.
        "ACM-5,9,2026-10-01T10:00:00Z,delivered,acme-a,120,2026-10-01",
        "ACM-5,10,2026-10-01T10:30:00+01:00,booked,acme-a,100,",
    )
    return {row.consignment_ref: tuple(row)[1:] for row in latest(staged_updates(spark, path)).collect()}


def test_the_latest_update_is_kept_whole_even_when_its_weight_and_date_are_lower(
    corrections: dict[str, tuple[object, ...]],
):
    # Not the largest of each column, which groupBy with F.max would give.
    assert corrections["ACM-1"] == ("acme-a", 100, date(2026, 10, 1))
    assert corrections["ACM-2"] == ("acme-b", 40, None)


def test_an_update_with_no_time_is_never_the_latest(corrections: dict[str, tuple[object, ...]]):
    assert corrections["ACM-3"] == ("acme-a", 120, date(2026, 10, 1))


def test_a_time_with_no_offset_is_read_as_utc(corrections: dict[str, tuple[object, ...]]):
    # The session's time zone is UTC: 10:00 with no offset is 10:00 UTC, later than 09:30 UTC.
    assert corrections["ACM-4"][1] == 120


def test_times_are_compared_as_moments_with_their_offset(corrections: dict[str, tuple[object, ...]]):
    # 10:30 at +01:00 is 09:30 UTC: earlier than 10:00 UTC.
    assert corrections["ACM-5"][1] == 120


# priced and in_order


def test_pyspark_prices_october_exactly_as_duckdb_does(october_rows: list[tuple[object, ...]]):
    expected = duckdb_answers(HERE / "lines.csv", HERE / "shipment_updates.csv", HERE / "rate_tiers.csv")
    assert october_rows == expected


def test_every_line_is_kept_matched_or_not(october_rows: list[tuple[object, ...]]):
    rows = by_key(october_rows)
    assert len(rows) == 13
    assert rows[("INV-7003", 3)] == (False, None, None, None)
    assert rows[("INV-7004", 1)] == (False, None, None, None)


def test_only_delivery_lines_in_the_cards_currency_are_priced(october_rows: list[tuple[object, ...]]):
    rows = by_key(october_rows)
    assert rows[("INV-7003", 1)] == (True, 640, None, None)  # euros
    assert rows[("INV-7001", 2)] == (True, 820, None, None)  # the fuel surcharge
    assert rows[("INV-7002", 1)] == (True, 2400, 110450, 0)


def test_the_rows_come_back_in_invoice_and_line_order(october_rows: list[tuple[object, ...]]):
    keys = [(row[1], row[2]) for row in october_rows]
    assert keys == sorted(keys)
    assert keys[0] == ("CN-7101", 1) and keys[-1] == ("INV-7005", 1)


def test_two_carriers_lines_with_the_same_invoice_number_are_both_kept_in_carrier_order(
    spark: SparkSession, tmp_path: Path
):
    # Step 0.2: the carrier is part of a line's key. The file holds Acme Northern Freight's INV-1 line 1 first.
    lines = write(
        tmp_path / "lines.csv",
        LINE_HEADER,
        "Acme Northern Freight,INV-1,1,ACM-104231,ACM-104231,delivery,412.50,GBP",
        "Acme Haulage,INV-1,2,ACM-104232,ACM-104232,delivery,388.00,GBP",
        "Acme Haulage,INV-1,1,ACM-104231,ACM-104231,delivery,412.50,GBP",
    )
    found = in_order(priced(staged_lines(spark, lines), latest(staged_updates(spark)), staged_tiers(spark)))
    assert [row[:3] for row in found] == [
        ("Acme Haulage", "INV-1", 1),
        ("Acme Haulage", "INV-1", 2),
        ("Acme Northern Freight", "INV-1", 1),
    ]
    assert found == duckdb_answers(lines, HERE / "shipment_updates.csv", HERE / "rate_tiers.csv")


def test_an_amount_with_a_third_decimal_place_is_refused_not_rounded(spark: SparkSession, tmp_path: Path):
    lines = write(tmp_path / "lines.csv", LINE_HEADER, "Acme Haulage,INV-1,1,ACM-1,ACM-1,delivery,41.255,GBP")
    with pytest.raises(Exception, match="41.255"):
        staged_lines(spark, lines).collect()


@pytest.mark.parametrize("amount", ["4,35", "1,04.50"])
def test_an_amount_whose_commas_are_not_between_groups_of_three_digits_is_refused(
    spark: SparkSession, tmp_path: Path, amount: str
):
    # Step 2.1 refuses both. 4,35 is a decimal comma (four euros thirty-five): with the commas removed before the
    # check, it would be 43500 cents, a hundred times too much.
    lines = write(
        tmp_path / "lines.csv", LINE_HEADER, f'Acme Euro Transport,INV-1,1,ACM-1,ACM-1,delivery,"{amount}",EUR'
    )
    with pytest.raises(Exception, match=f"the amount {amount} is not an amount"):
        staged_lines(spark, lines).collect()


def test_an_amount_with_commas_between_groups_of_three_digits_is_read(spark: SparkSession, tmp_path: Path):
    lines = write(tmp_path / "lines.csv", LINE_HEADER, 'Acme Haulage,INV-1,1,ACM-1,ACM-1,delivery,"1,204.50",GBP')
    assert [row.billed_minor for row in staged_lines(spark, lines).collect()] == [120450]


def test_joins_move_rows_into_4_partitions_as_on_a_cluster(spark: SparkSession):
    # Adaptive execution's merging of small partitions is switched off, so the 4 partitions are really used.
    assert october(spark).rdd.getNumPartitions() == 4


def test_bounds_the_last_tier_and_the_difference_agree_with_duckdb(spark: SparkSession, tmp_path: Path):
    # In a folder with an apostrophe in its name, which DuckDB's SQL must read too.
    (tmp_path / "O'Brien").mkdir()
    lines, updates = tmp_path / "O'Brien" / "lines.csv", tmp_path / "O'Brien" / "updates.csv"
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


def test_the_matched_lines_add_up_to_step_4_1s_totals(october_rows: list[tuple[object, ...]]):
    totals: dict[str, int] = {}
    for row in october_rows:
        if row[7]:
            totals[row[5]] = totals.get(row[5], 0) + row[6]
    assert totals == {"EUR": 69760, "GBP": 278213}
