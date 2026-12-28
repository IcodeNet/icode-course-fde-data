"""Step 4.5: the same pricing job in PySpark, in local mode, with the same answers as DuckDB and dbt.

Apache Spark spreads table work over many machines: each table is cut into partitions, and each machine works on
some of them. PySpark is its Python interface. Here it runs in local mode, every partition on this computer, but it
works the way it does on a cluster: rows move between partitions when a join or a window needs them together, and no
row order survives that move. So the job never relies on row order: the latest update of each consignment comes from
a window with a written order, and the rows come back in an order the code asks for. PySpark needs a Java runtime;
the tests skip when there is none. Every file is invented. Run it with `python main.py`.
"""

from pathlib import Path
from typing import Any

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

HERE = Path(__file__).parent


def session() -> SparkSession:
    """A Spark session in local mode, on this computer only. Given.

    `local[2]` runs two workers in this process's Java runtime. Each join and window moves rows into 4 partitions
    (`spark.sql.shuffle.partitions`), and no table is ever copied whole to every worker
    (`spark.sql.autoBroadcastJoinThreshold` -1), so a join moves rows as it does on a cluster with large tables. No
    web page for the job (`spark.ui.enabled`), every time in UTC, and every connection on this computer (127.0.0.1).
    """
    spark = (
        SparkSession.builder.master("local[2]")
        .appName("acme-freight-pricing")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.sql.autoBroadcastJoinThreshold", "-1")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def read_text(spark: SparkSession, path: Path) -> DataFrame:
    """A CSV file with a header, every column as text (Spark guesses no types unless asked to), and an empty field
    as NULL, Spark's default. Given."""
    return spark.read.option("header", True).csv(str(path))


def staged_lines(spark: SparkSession, path: Path = HERE / "lines.csv") -> DataFrame:
    """Step 4.3's `stg_lines`: the lines, `line_no` as a whole number and the amount as exact pence. Given."""
    pence = F.regexp_replace("amount", ",", "").cast("decimal(12,2)") * 100
    return read_text(spark, path).select(
        "carrier",
        "invoice_no",
        F.col("line_no").cast("int").alias("line_no"),
        "consignment_ref",
        "ref_key",
        "charge",
        "currency",
        pence.cast("long").alias("billed_minor"),
    )


def staged_updates(spark: SparkSession, path: Path = HERE / "shipment_updates.csv") -> DataFrame:
    """Step 4.3's `stg_shipment_updates`: each update, its time as a moment (the offset taken into account). Given."""
    return read_text(spark, path).select(
        "consignment_ref",
        F.col("update_no").cast("int").alias("update_no"),
        F.col("updated_at").cast("timestamp").alias("updated_at"),
        "status",
        "customer",
        F.col("weight_kg").cast("int").alias("weight_kg"),
        F.col("delivered_on").cast("date").alias("delivered_on"),
    )


def staged_tiers(spark: SparkSession, path: Path = HERE / "rate_tiers.csv") -> DataFrame:
    """Step 4.3's `stg_rate_tiers`: each weight tier, its price in exact pence. Given."""
    return read_text(spark, path).select(
        "currency",
        F.col("over_kg").cast("int").alias("over_kg"),
        F.col("up_to_kg").cast("int").alias("up_to_kg"),
        (F.col("price").cast("decimal(12,2)") * 100).cast("long").alias("price_minor"),
    )


def latest(updates: DataFrame) -> DataFrame:
    """The latest update of each consignment, by step 4.2's written rule (the latest `updated_at`, then the higher
    `update_no`), with `row_number` over a window. Never by the order the rows happen to arrive in.

    Columns: consignment_ref, customer, weight_kg, delivered_on.
    """
    newest_first = Window.partitionBy("consignment_ref").orderBy(F.desc("updated_at"), F.desc("update_no"))
    numbered = updates.withColumn("n", F.row_number().over(newest_first))
    return numbered.where(F.col("n") == 1).select("consignment_ref", "customer", "weight_kg", "delivered_on")


def priced(lines: DataFrame, shipments: DataFrame, tiers: DataFrame) -> DataFrame:
    """Step 4.3's mart `priced_lines`: every line, matched or not, with its shipment's weight and, for a delivery
    line in the tier's currency, the price of its weight tier (over `over_kg`, up to and including `up_to_kg`, and no
    upper bound when `up_to_kg` is NULL).

    Columns: carrier, invoice_no, line_no, consignment_ref, charge, currency, billed_minor, matched, weight_kg,
    agreed_minor and difference_minor (billed minus agreed).
    """
    in_tier = (
        (F.col("line.charge") == "delivery")
        & (F.col("line.currency") == F.col("tier.currency"))
        & (F.col("shipment.weight_kg") > F.col("tier.over_kg"))
        & ((F.col("shipment.weight_kg") <= F.col("tier.up_to_kg")) | F.col("tier.up_to_kg").isNull())
    )
    return (
        lines.alias("line")
        .join(shipments.alias("shipment"), F.col("line.ref_key") == F.col("shipment.consignment_ref"), "left")
        .join(tiers.alias("tier"), in_tier, "left")
        .select(
            "line.carrier",
            "line.invoice_no",
            "line.line_no",
            "line.consignment_ref",
            "line.charge",
            "line.currency",
            "line.billed_minor",
            F.col("shipment.consignment_ref").isNotNull().alias("matched"),
            "shipment.weight_kg",
            F.col("tier.price_minor").alias("agreed_minor"),
            (F.col("line.billed_minor") - F.col("tier.price_minor")).alias("difference_minor"),
        )
    )


def in_order(frame: DataFrame) -> list[tuple[Any, ...]]:
    """The rows of a table of lines as tuples, ordered by invoice number and then line number. Spark keeps no row
    order through a join, so the order is asked for before the rows are collected."""
    return [tuple(row) for row in frame.orderBy("invoice_no", "line_no").collect()]


if __name__ == "__main__":
    spark = session()
    shipments = latest(staged_updates(spark))
    print(f"{shipments.count()} shipments, the latest update of each consignment.")
    rows = in_order(priced(staged_lines(spark), shipments, staged_tiers(spark)))
    for _, invoice_no, line_no, _, charge, currency, billed, matched, weight, agreed, difference in rows:
        found = f"{weight} kg" if matched else "no shipment"
        price = "" if agreed is None else f"agreed {agreed}, difference {difference}"
        print(f"    {invoice_no} line {line_no} {charge:15} {billed:>7} {currency}  {found:12} {price}")
    spark.stop()
