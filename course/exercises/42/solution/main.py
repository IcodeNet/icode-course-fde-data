"""Step 4.2: keep one row per consignment in SQL, with a window function and an order that leaves no ties.

acme-logistics' transport system exports every update to a shipment: booked, delivered, re-weighed. Step 0.2's
shipments file is one row per consignment: the latest update of each. This step builds it in SQL with ROW_NUMBER, a
window function that numbers the rows of each consignment in a written order, and keeps row 1. Two updates of
ACM-104233 carry the same time, so an order by time alone leaves a tie, and the row kept could change from run to
run. Every update is invented. Run it with `python main.py`.
"""

from datetime import date
from pathlib import Path

import duckdb

HERE = Path(__file__).parent

# The given table. Every column is read as text, then cast on purpose; an empty field is NULL. The rows are stored
# in the file's order, or in the reverse order when `reverse` is true, so a test can check that the answer does not
# depend on the order the rows happen to be in. One thread, so DuckDB reads them in that order. The session's time
# zone is UTC: a time written with no offset is then read as UTC, the same on every computer, instead of in the
# computer's own time zone, which is DuckDB's default. NULLs go where PostgreSQL and Snowflake put them when a query
# does not say: last under ASC, first under DESC (DuckDB's own default is last under both). So a query that leaves out
# NULLS LAST gets here what it would get on those databases.
TABLE = """
SET threads = 1;
SET TimeZone = 'UTC';
SET default_null_order = 'nulls_last_on_asc_first_on_desc';
CREATE TABLE updates AS
SELECT consignment_ref, CAST(update_no AS INTEGER) AS update_no, CAST(updated_at AS TIMESTAMPTZ) AS updated_at,
       status, customer, CAST(weight_kg AS INTEGER) AS weight_kg, CAST(delivered_on AS DATE) AS delivered_on
FROM read_csv({path}, all_varchar = true)
ORDER BY CAST(update_no AS INTEGER) {direction};
"""


def sql_path(path: Path) -> str:
    """A path written as a SQL text literal: in single quotes, with each apostrophe in it doubled. Given."""
    return "'" + path.as_posix().replace("'", "''") + "'"


def connect(path: Path = HERE / "shipment_updates.csv", reverse: bool = False) -> duckdb.DuckDBPyConnection:
    """A DuckDB database in memory with the table `updates`: one row per update to a shipment. Given."""
    con = duckdb.connect()
    con.execute(TABLE.format(path=sql_path(path), direction="DESC" if reverse else "ASC"))
    return con


def latest(con: duckdb.DuckDBPyConnection) -> list[tuple[str, str, int, date | None]]:
    """The latest update of each consignment, as (consignment_ref, customer, weight_kg, delivered_on), ordered by
    consignment reference. In SQL, with ROW_NUMBER.

    The written rule: the update with the latest `updated_at`; of two with the same time, the one with the higher
    `update_no`, which the transport system gives in the order it records updates. Nothing is left to chance: no two
    updates of a consignment share both. An update with no time is never the latest while another has one: write
    `nulls last`, because where NULLs go under `desc` differs between databases.
    """
    return con.execute(
        """
        SELECT consignment_ref, customer, weight_kg, delivered_on
        FROM (
            SELECT *,
                   ROW_NUMBER() OVER (
                       PARTITION BY consignment_ref ORDER BY updated_at DESC NULLS LAST, update_no DESC NULLS LAST
                   ) AS n
            FROM updates
        )
        WHERE n = 1
        ORDER BY consignment_ref
        """
    ).fetchall()


def ties(con: duckdb.DuckDBPyConnection) -> list[str]:
    """The consignments whose latest `updated_at` is shared by two or more updates, so that an order by time alone
    would not say which one is latest. In SQL, sorted."""
    return [
        ref
        for (ref,) in con.execute(
            """
            SELECT consignment_ref
            FROM updates
            WHERE (consignment_ref, updated_at) IN (
                SELECT consignment_ref, MAX(updated_at) FROM updates GROUP BY consignment_ref
            )
            GROUP BY consignment_ref
            HAVING COUNT(*) > 1
            ORDER BY consignment_ref
            """
        ).fetchall()
    ]


if __name__ == "__main__":
    con = connect()
    count = con.execute("SELECT COUNT(*) FROM updates").fetchone()
    print(f"{count[0] if count else 0} updates; the latest of each consignment:")
    for ref, customer, weight, delivered in latest(con):
        print(f"    {ref}  {customer:24} {weight:>5} kg  delivered {delivered}")
    print(f"Ties on time alone: {', '.join(ties(con)) or 'none'}.")
