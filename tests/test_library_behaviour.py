"""What the lessons say about the libraries, checked against the pinned versions.

Step 1.2's table of what Polars and pandas guess, and its note on Polars' decimal cast, are claims about other
people's code. A new release can change them, so these tests read the step's own invented file with the pinned
packages and fail when a claim stops being true.
"""

import hashlib
import io
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd
import polars as pl
import pytest

FILE = Path(__file__).resolve().parents[1] / "course" / "exercises" / "12" / "solution" / "northern-2026-10.csv"


def test_polars_guesses_digits_as_numbers_and_drops_their_leading_zeros():
    frame = pl.read_csv(FILE)
    assert frame.schema["invoice_no"] == pl.Int64()
    assert frame["invoice_no"].to_list()[0] == 7012
    assert frame["account_no"].to_list()[0] == 731


def test_polars_guesses_an_exponent_as_a_weight_and_keeps_na_as_text():
    frame = pl.read_csv(FILE)
    assert frame["weight_kg"].to_list()[6] == 1500.0
    assert frame["weight_kg"].to_list()[3] is None
    assert frame["service"].to_list()[0] == "NA"


def test_pandas_guesses_digits_as_numbers_and_reads_na_as_missing():
    frame = pd.read_csv(FILE)
    assert frame["invoice_no"].tolist()[0] == 7012
    assert frame["account_no"].tolist()[0] == 731
    assert frame["weight_kg"].tolist()[6] == 1500.0
    assert frame["service"].isna().tolist() == [True, True, False, False, False, False, True]


@pytest.mark.parametrize("word", ["NA", "N/A", "null", "NULL", "None", "nan"])
def test_pandas_reads_each_word_on_its_list_as_missing(word: str):
    assert pd.read_csv(io.StringIO(f"service\n{word}\n"), dtype=str)["service"].isna().tolist() == [True]


def test_polars_decimal_cast_rounds_and_reads_an_exponent_without_a_word():
    cast = pl.Series(["41.255", "1e3"]).cast(pl.Decimal(12, 2), strict=False).to_list()
    assert cast == [Decimal("41.26"), Decimal("1000.00")]


def test_sha256_of_abc_is_the_published_example():
    expected = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert hashlib.sha256(b"abc").hexdigest() == expected


def test_polars_reads_a_quoted_empty_field_as_empty_text_unless_told_it_is_missing():
    text = 'a,b\n"",\n'
    assert pl.read_csv(io.StringIO(text), infer_schema=False).row(0) == ("", None)
    assert pl.read_csv(io.StringIO(text), infer_schema=False, null_values=[""]).row(0) == (None, None)


def test_pandas_skips_a_blank_line_unless_told_not_to_and_polars_keeps_it():
    text = "a,b\n1,2\n\n3,4\n"
    assert len(pd.read_csv(io.StringIO(text), dtype=str)) == 2
    assert len(pd.read_csv(io.StringIO(text), dtype=str, skip_blank_lines=False)) == 3
    assert pl.read_csv(io.StringIO(text), infer_schema=False).row(1) == (None, None)


def test_polars_renames_a_repeated_column_name():
    assert pl.read_csv(io.StringIO("a,amount,amount\n1,2,3\n"), infer_schema=False).columns == [
        "a",
        "amount",
        "amount_duplicated_0",
    ]


def test_a_float_loses_a_penny_and_decimal_does_not():
    # Step 2.1's example.
    assert float("4.35") * 100 == 434.99999999999994
    assert int(float("4.35") * 100) == 434
    assert Decimal("4.35") * 100 == 435


def test_pythons_round_sends_a_half_to_the_even_neighbour():
    assert (round(2.5), round(3.5), round(-2.5)) == (2, 4, -2)


@pytest.mark.parametrize(("exact", "half_up", "half_even"), [("2.5", 3, 2), ("3.5", 4, 4), ("-2.5", -3, -2)])
def test_decimal_half_up_goes_away_from_zero_and_half_even_to_the_even_neighbour(
    exact: str, half_up: int, half_even: int
):
    assert int(Decimal(exact).quantize(Decimal(1), rounding=ROUND_HALF_UP)) == half_up
    assert int(Decimal(exact).quantize(Decimal(1), rounding=ROUND_HALF_EVEN)) == half_even


# Module 3: what steps 3.1, 3.3 and 3.4 say about Polars and RapidFuzz.


def test_polars_is_first_distinct_on_a_struct_marks_the_first_row_of_each_set_of_values():
    frame = pl.DataFrame({"key": [1, 1, 2, 1], "pence": [5, 5, 5, 6]})
    assert frame.select(pl.struct("key", "pence").is_first_distinct()).to_series().to_list() == [
        True,
        False,
        True,
        True,
    ]


def test_a_polars_join_never_matches_a_null_key_and_an_anti_join_keeps_it():
    left = pl.DataFrame({"ref": ["A", None]}, schema={"ref": pl.String})
    right = pl.DataFrame({"ref": ["A", None], "weight": [1, 2]}, schema={"ref": pl.String, "weight": pl.Int64})
    assert left.join(right, on="ref", how="inner").height == 1
    assert left.join(right, on="ref", how="anti").get_column("ref").to_list() == [None]


def test_a_polars_join_repeats_a_line_once_per_matching_row_by_default():
    left = pl.DataFrame({"ref": ["A"], "pence": [110450]})
    right = pl.DataFrame({"ref": ["A", "A"], "pallet": [1, 2]})
    assert left.join(right, on="ref").get_column("pence").sum() == 220900


def test_polars_validate_m1_refuses_a_repeated_key_on_the_right_without_naming_it():
    left = pl.DataFrame({"ref": ["A"]})
    right = pl.DataFrame({"ref": ["A", "A"]})
    with pytest.raises(pl.exceptions.ComputeError) as error:
        left.join(right, on="ref", validate="m:1")
    assert str(error.value).startswith("join keys did not fulfill m:1 validation")


def test_rapidfuzz_ratio_is_the_normalised_indel_similarity():
    from rapidfuzz import fuzz
    from rapidfuzz.distance import Indel

    assert Indel.distance("ACM1O4236", "ACM104236") == 2
    assert fuzz.ratio("ACM1O4236", "ACM104236") == pytest.approx(100 * (1 - 2 / 18))
    assert round(fuzz.ratio("ACM104299", "ACM104231"), 1) == 77.8


def test_rapidfuzz_extract_orders_equal_scores_by_their_place_in_the_list():
    from rapidfuzz import fuzz, process

    found = process.extract("ACM10423", ["ACM104237", "ACM104231"], scorer=fuzz.ratio, limit=None)
    assert [choice for choice, _, _ in found] == ["ACM104237", "ACM104231"]


# Module 4: what steps 4.1 and 4.2 say about DuckDB.

NORTHERN = Path(__file__).resolve().parents[1] / "course" / "exercises" / "40" / "solution" / "northern-2026-10.csv"


def sql_path(path: Path) -> str:
    """A path as SQL text in single quotes, each apostrophe doubled, as the Module 4 steps write one."""
    return "'" + path.as_posix().replace("'", "''") + "'"


def test_duckdb_rounds_a_third_decimal_place_in_a_cast_to_two_places_without_a_word():
    # Steps 4.1, 4.3, 4.4 and 4.5 refuse such an amount before the cast, because the cast does not.
    import duckdb

    assert duckdb.sql("SELECT CAST(CAST('41.255' AS DECIMAL(12, 2)) * 100 AS BIGINT)").fetchall() == [(4126,)]


def test_duckdb_reads_a_time_with_no_offset_in_the_sessions_time_zone():
    # Steps 4.2 to 4.4 set the time zone to UTC, so such a time is the same moment on every computer.
    import duckdb

    con = duckdb.connect()
    con.execute("SET TimeZone = 'Asia/Tokyo'")
    tokyo = con.execute("SELECT epoch(CAST('2026-10-01T10:00:00' AS TIMESTAMPTZ))").fetchall()
    con.execute("SET TimeZone = 'UTC'")
    utc = con.execute("SELECT epoch(CAST('2026-10-01T10:00:00' AS TIMESTAMPTZ))").fetchall()
    assert utc[0][0] - tokyo[0][0] == 9 * 3600


def test_duckdb_puts_nulls_last_under_desc_by_default():
    # Step 4.2: DuckDB's default; PostgreSQL and Snowflake put them first, so the steps write NULLS LAST.
    import duckdb

    rows = duckdb.sql("SELECT x FROM (VALUES (1), (NULL), (2)) AS t(x) ORDER BY x DESC").fetchall()
    assert rows == [(2,), (1,), (None,)]


def test_duckdb_compares_null_with_null_as_null_and_not_in_drops_a_null_key():
    import duckdb

    assert duckdb.sql("SELECT NULL = NULL").fetchall() == [(None,)]
    assert duckdb.sql("SELECT 1 WHERE NULL NOT IN (SELECT 'ACM-104236')").fetchall() == []


def test_duckdb_guesses_number_types_for_acme_northern_freights_file():
    import duckdb

    types = dict(
        duckdb.sql(f"SELECT column_name, column_type FROM (DESCRIBE SELECT * FROM {sql_path(NORTHERN)})").fetchall()
    )
    assert (types["weight_kg"], types["consignment_ref"]) == ("DOUBLE", "BIGINT")


def test_duckdb_all_varchar_reads_every_column_as_text_and_an_empty_field_as_null():
    import duckdb

    query = f"SELECT * FROM read_csv({sql_path(NORTHERN)}, all_varchar = true)"
    assert {kind for _, kind, *_ in duckdb.sql(f"DESCRIBE {query}").fetchall()} == {"VARCHAR"}
    assert duckdb.sql(f"SELECT weight_kg FROM ({query}) WHERE line_no = '2' AND invoice_no = '0007013'").fetchall() == [
        (None,)
    ]


def test_duckdb_row_number_settles_a_tie_by_the_order_the_rows_arrive_in():
    import duckdb

    con = duckdb.connect()
    con.execute("SET threads = 1")
    con.execute("CREATE TABLE t AS SELECT * FROM (VALUES ('A', 1, 10, 'x'), ('A', 2, 10, 'y')) v(k, n, ts, val)")
    con.execute("CREATE TABLE r AS SELECT * FROM t ORDER BY n DESC")
    query = "SELECT val FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY k ORDER BY ts DESC) AS rn FROM {}) WHERE rn = 1"
    assert con.execute(query.format("t")).fetchall() != con.execute(query.format("r")).fetchall()


# Module 4: what steps 4.3 to 4.5 say about dbt, dbt-duckdb and PySpark.


def test_dbt_relationships_test_skips_a_null_key_and_accepted_values_skips_null():
    # Step 4.4: the relationship test reads only rows whose key is not NULL, and accepted_values compares with NOT IN,
    # which is never true for NULL. Read from the pinned dbt's own macros.
    from importlib.resources import files

    macros = files("dbt.include.global_project") / "macros" / "generic_test_sql"
    relationships = (macros / "relationships.sql").read_text(encoding="utf-8")
    accepted = (macros / "accepted_values.sql").read_text(encoding="utf-8")
    assert "where {{ column_name }} is not null" in relationships
    assert "where parent.to_field is null" in relationships
    assert "where value_field not in (" in accepted


def test_dbt_honours_do_not_track():
    # Step 4.3: DO_NOT_TRACK=1 switches off dbt's anonymous usage statistics, in the pinned dbt-core's flags.
    import inspect

    import dbt.cli.flags

    source = inspect.getsource(dbt.cli.flags)
    assert 'os.getenv("DO_NOT_TRACK", "")' in source
    assert 'object.__setattr__(self, "SEND_ANONYMOUS_USAGE_STATS", False)' in source


def test_spark_4_3_is_built_for_java_17_or_later():
    # Step 4.5: the class files in PySpark's Spark jars carry class-file version 61, which is Java 17's.
    import zipfile
    from importlib.resources import files

    jars = files("pyspark") / "jars"
    [core] = [path for path in jars.iterdir() if path.name.startswith("spark-core_") and path.name.endswith(".jar")]
    with zipfile.ZipFile(str(core)) as jar:
        header = jar.read("org/apache/spark/SparkContext.class")[:8]
    assert header[:4] == b"\xca\xfe\xba\xbe" and int.from_bytes(header[6:8], "big") == 61


def test_pysparks_last_says_it_depends_on_row_order():
    from pyspark.sql import functions as F

    assert "non-deterministic because its results depends on the order of the\nrows" in (F.last.__doc__ or "")


def test_confluent_kafkas_consumer_and_message_have_what_step_5_1s_fake_plays():
    # Step 5.1: FakeConsumer plays poll and commit, and returns confluent-kafka's own Message, built in memory.
    from confluent_kafka import Consumer, KafkaError, Message

    for name in ("poll", "commit", "subscribe", "close"):
        assert callable(getattr(Consumer, name))
    message = Message(topic="delivery-events", partition=0, offset=5, value=b"{}")
    assert (message.topic(), message.partition(), message.offset(), message.value(), message.error()) == (
        "delivery-events",
        0,
        5,
        b"{}",
        None,
    )
    failed = Message(topic="delivery-events", partition=0, offset=4, error=KafkaError(KafkaError._TRANSPORT))
    assert failed.value() is None and "Broker transport failure" in str(failed.error())
    # The documentation that step 5.1 quotes: a commit records the next offset to read.
    assert "Commit the message's offset+1" in (Consumer.commit.__doc__ or "")
    assert "The application must check the returned" in (Consumer.poll.__doc__ or "")


def test_sqlites_upsert_does_nothing_on_a_repeated_key_and_says_so_in_rowcount():
    # Step 5.1: INSERT ... ON CONFLICT DO NOTHING (SQLite 3.24 or later) adds no row and reports a rowcount of 0.
    import sqlite3

    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE events (event_id TEXT PRIMARY KEY, offset_seen INTEGER)")
    insert = "INSERT INTO events VALUES (?, ?) ON CONFLICT (event_id) DO NOTHING"
    assert con.execute(insert, ("EV-003", 4)).rowcount == 1
    assert con.execute(insert, ("EV-003", 5)).rowcount == 0
    assert con.execute("SELECT * FROM events").fetchall() == [("EV-003", 4)]


def test_the_uk_clocks_go_back_at_01_00_utc_on_25_october_2026():
    # Step 5.2: the pinned time zone database (tzdata, where the system has none) moves the UK from BST to GMT.
    from datetime import UTC, datetime, timedelta
    from zoneinfo import ZoneInfo

    uk = ZoneInfo("Europe/London")
    before = datetime(2026, 10, 25, 0, 59, 59, tzinfo=UTC).astimezone(uk)
    after = datetime(2026, 10, 25, 1, 0, tzinfo=UTC).astimezone(uk)
    assert (before.utcoffset(), after.utcoffset()) == (timedelta(hours=1), timedelta(0))
    assert datetime(2026, 10, 1, tzinfo=uk).astimezone(UTC) == datetime(2026, 9, 30, 23, 0, tzinfo=UTC)


def test_polars_shift_over_an_ordered_group_gives_each_row_its_next_row():
    # Step 5.5: shift(-1).over(group, order_by=...) is the next row of the same group in that order, put back beside
    # each row wherever it stands, and null for the last row of a group.
    frame = pl.DataFrame({"group": ["a", "b", "a", "a"], "at": [3, 1, 1, 2], "kind": ["z", "y", "x", "w"]})
    following = frame.with_columns(next=pl.col("kind").shift(-1).over("group", order_by="at"))
    assert following["next"].to_list() == [None, None, "w", "z"]
