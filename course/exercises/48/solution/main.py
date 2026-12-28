"""Step 4.5: the same pricing job in PySpark, in local mode, with the same answers as DuckDB and dbt.

Apache Spark spreads table work over many machines: each table is cut into partitions, and each machine works on
some of them. PySpark is its Python interface. Here it runs in local mode, every partition on this computer, but it
works the way it does on a cluster: rows move between partitions when a join or a window needs them together, and no
row order survives that move. So the job never relies on row order: the latest update of each consignment comes from
a window with a written order, and the rows come back in an order the code asks for. PySpark needs Java 17 or later:
without it, one test fails with how to install it, and the others are skipped. Every file is invented. Run it with
`python main.py`.
"""

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

HERE = Path(__file__).parent
# Spark 4.3's own files are built for Java 17 (class-file version 61), so an older Java cannot run them.
MIN_JAVA = 17
INSTALL_JAVA = "Install a free Java 17 or 21 from https://adoptium.net/, then run `java -version` to check it."
# How long `java -version` may take before the check gives up on it: a real Java answers in well under a second.
JAVA_ANSWER_SECONDS = 10
# Step 2.1's rule for an amount, matched on the text as the carrier wrote it: an optional minus, then digits with a
# comma only between groups of three (`1,204.50`) or no commas at all (`1204.50`), then at most two decimal places.
# The commas are removed only after the amount matches, so `4,35` (a decimal comma: four euros thirty-five) is
# refused, never read as 435.00.
AMOUNT = "^-?([0-9]{1,3}(,[0-9]{3})+|[0-9]+)([.][0-9]{1,2})?$"
REFUSED = " is not an amount step 2.1 can read"


def java_major(version_text: str) -> int | None:
    """The major version in what `java -version` prints: 21 for `openjdk version "21.0.5"`, 8 for `"1.8.0_412"` (Java
    8 and older wrote "1." first). None when there is no version in the text. Given."""
    found = re.search(r'version "(\d+)(?:\.(\d+))?', version_text)
    if found is None:
        return None
    first, second = int(found[1]), found[2]
    return int(second) if first == 1 and second is not None else first


def java_problem(environ: Mapping[str, str] = os.environ, seconds: float = JAVA_ANSWER_SECONDS) -> str | None:
    """None when PySpark can start Java 17 or later on this computer; otherwise what is wrong and how to fix it. Given.

    PySpark starts `bin/java` in the folder that `JAVA_HOME` names when it is set, and the `java` on `PATH` when it
    is not, so this checks that same program: it runs `java -version` and reads the major version. A `JAVA_HOME`
    that names a removed Java is found here, not by a Spark error later. A Java that does not answer within
    `seconds` (10 by default) is reported as such, so the check never hangs.
    """
    home = environ.get("JAVA_HOME")
    if home:
        java = str(Path(home) / "bin" / ("java.exe" if sys.platform == "win32" else "java"))
        if not Path(java).is_file():
            return (
                f"PySpark needs Java {MIN_JAVA} or later. JAVA_HOME is {home}, which holds no bin/java (was that Java "
                f"removed?). Point JAVA_HOME at a Java {MIN_JAVA} or later, or unset it. {INSTALL_JAVA}"
            )
    else:
        on_path = shutil.which("java", path=environ.get("PATH"))
        if on_path is None:
            return f"PySpark needs Java {MIN_JAVA} or later, and no Java was found. {INSTALL_JAVA}"
        java = on_path
    try:
        ran = subprocess.run([java, "-version"], capture_output=True, text=True, timeout=seconds, env=dict(environ))
    except subprocess.TimeoutExpired:
        return (
            f"PySpark needs Java {MIN_JAVA} or later, and `{java} -version` did not answer within "
            f"{seconds:g} s. {INSTALL_JAVA}"
        )
    except OSError as error:
        return f"PySpark needs Java {MIN_JAVA} or later, and `{java} -version` did not run ({error}). {INSTALL_JAVA}"
    major = java_major(ran.stderr + ran.stdout)
    if ran.returncode != 0 or major is None:
        return f"PySpark needs Java {MIN_JAVA} or later, and `{java} -version` printed no version. {INSTALL_JAVA}"
    if major < MIN_JAVA:
        return f"PySpark needs Java {MIN_JAVA} or later, and {java} is Java {major}. {INSTALL_JAVA}"
    return None


def session() -> SparkSession:
    """A Spark session in local mode, on this computer only. Given.

    `local[2]` runs Spark in this process's Java runtime with two threads, so two tasks (pieces of work, one per
    partition) run at the same time. Each join and window moves rows into 4 partitions
    (`spark.sql.shuffle.partitions`), and no table is ever copied whole to every worker
    (`spark.sql.autoBroadcastJoinThreshold` -1), so a join moves rows as it does on a cluster with large tables.
    Adaptive query execution (Spark changing its plan while the job runs) would merge those 4 small partitions into
    1, so its merging is switched off (`spark.sql.adaptive.coalescePartitions.enabled`). No web page for the job
    (`spark.ui.enabled`), every time in UTC, and every connection on this computer (127.0.0.1).
    """
    spark = (
        SparkSession.builder.master("local[2]")
        .appName("acme-freight-pricing")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.sql.adaptive.coalescePartitions.enabled", "false")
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
    """Step 4.3's `stg_lines`: the lines, `line_no` as a whole number and the amount as exact pence. An amount that
    step 2.1 refuses (`AMOUNT`) stops the job with the amount named (`raise_error`): it is never rounded or
    misread. Given."""
    exact = F.regexp_replace("amount", ",", "")
    refused = F.concat(F.lit("the amount "), F.col("amount"), F.lit(REFUSED))
    pence = (
        F.when(F.col("amount").isNull(), F.lit(None))
        .when(F.col("amount").rlike(AMOUNT), (exact.cast("decimal(12,2)") * 100).cast("long"))
        .otherwise(F.raise_error(refused))
    )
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
    `update_no`), with `row_number` over a window. Never by the order the rows happen to arrive in. NULLs go last,
    written out (`F.desc_nulls_last`), so an update with no time is never the latest. The latest row is kept whole,
    never the largest value of each column.

    Columns: consignment_ref, customer, weight_kg, delivered_on.
    """
    newest_first = Window.partitionBy("consignment_ref").orderBy(
        F.desc_nulls_last("updated_at"), F.desc_nulls_last("update_no")
    )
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
    """The rows of a table of lines as tuples, ordered by a line's key: carrier, then invoice number, then line number
    (two carriers may both send an invoice INV-7001, step 0.2). Spark keeps no row order through a join, so the order
    is asked for before the rows are collected."""
    return [tuple(row) for row in frame.orderBy("carrier", "invoice_no", "line_no").collect()]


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
