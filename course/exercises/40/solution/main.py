"""Step 4.1: the same questions in SQL, with DuckDB inside the program, and each landed CSV kept once as Parquet.

Module 3 answers its questions in Python with Polars. A customer's data team often asks them in SQL. DuckDB is a SQL
database that runs inside this Python program, with no server, and reads the CSV files where they are. This step asks
two of step 3.3's questions in SQL (which lines match no shipment, and what the matched lines add up to) and checks
that the answers are Polars' answers. Then it writes a landed CSV once as Parquet, a file that stores each column
together with its type, without letting a guessed type change a single value. Every file is invented. Run it with
`python main.py`.
"""

import hashlib
import os
import tempfile
from pathlib import Path

import duckdb

HERE = Path(__file__).parent

# The views the given `connect` creates. Every column is read as text first (as Module 1 reads files), then each one
# that is not text is cast on purpose. An empty field is NULL: DuckDB's CSV reader reads it so when its NULL string is
# the empty string, its default. `minor` is the amount in exact pence, as step 2.1 reads it. First the text as the
# carrier wrote it must match step 2.1's rule: an optional minus, digits with a comma only between groups of three
# (`1,204.50`) or no commas at all, and at most two decimal places. Only then are the commas removed and the rest read
# as a decimal with 2 places, times 100. Anything else is refused: DuckDB's `error` stops the query with the amount
# named. So `4,35` (a decimal comma: four euros thirty-five) is never read as 435.00, and `41.255` is never rounded to
# 41.26, as a cast to DECIMAL(12, 2) alone would do without a word.
VIEWS = """
CREATE VIEW lines AS
SELECT carrier, invoice_no, CAST(line_no AS INTEGER) AS line_no, consignment_ref, ref_key, charge, amount, currency,
       CASE
           WHEN amount IS NULL THEN NULL
           WHEN regexp_full_match(amount, '-?([0-9]{{1,3}}(,[0-9]{{3}})+|[0-9]+)([.][0-9]{{1,2}})?')
               THEN CAST(CAST(replace(amount, ',', '') AS DECIMAL(12, 2)) * 100 AS BIGINT)
           ELSE error('the amount ' || amount || ' is not an amount step 2.1 can read')
       END AS minor
FROM read_csv({lines}, all_varchar = true);

CREATE VIEW shipments AS
SELECT consignment_ref, customer, CAST(weight_kg AS INTEGER) AS weight_kg, CAST(delivered_on AS DATE) AS delivered_on
FROM read_csv({shipments}, all_varchar = true);
"""


def sql_path(path: Path) -> str:
    """A path written as a SQL text literal: in single quotes, with each apostrophe in it doubled, as SQL writes one
    (a folder such as `O'Brien` would otherwise end the text early). Given."""
    return "'" + path.as_posix().replace("'", "''") + "'"


def connect(lines: Path = HERE / "lines.csv", shipments: Path = HERE / "shipments.csv") -> duckdb.DuckDBPyConnection:
    """A DuckDB database in memory, with the views `lines` (step 3.3's lines, with step 3.2's `ref_key`) and
    `shipments` (acme-logistics' own, one row per consignment, as in step 0.2). Given."""
    con = duckdb.connect()
    con.execute(VIEWS.format(lines=sql_path(lines), shipments=sql_path(shipments)))
    return con


def fingerprint(data: bytes) -> str:
    """The SHA-256 of the bytes, as step 1.1 writes it: "sha256:" and 64 hexadecimal digits. Given."""
    return "sha256:" + hashlib.sha256(data).hexdigest()


def unmatched(con: duckdb.DuckDBPyConnection) -> list[tuple[str, str, int, str]]:
    """The lines whose `ref_key` matches no shipment's `consignment_ref`, a missing key included, as (carrier,
    invoice_no, line_no, consignment_ref), ordered by invoice number and line number. In SQL."""
    return con.execute(
        """
        SELECT l.carrier, l.invoice_no, l.line_no, l.consignment_ref
        FROM lines AS l
        LEFT JOIN shipments AS s ON l.ref_key = s.consignment_ref
        WHERE s.consignment_ref IS NULL
        ORDER BY l.invoice_no, l.line_no
        """
    ).fetchall()


def matched_totals(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """The pence of the lines that match a shipment, added up per currency, in alphabetical order of the currency.
    In SQL."""
    rows = con.execute(
        """
        SELECT l.currency, SUM(l.minor)
        FROM lines AS l
        JOIN shipments AS s ON l.ref_key = s.consignment_ref
        GROUP BY l.currency
        ORDER BY l.currency
        """
    ).fetchall()
    return {currency: int(pence) for currency, pence in rows}


def to_parquet(csv_path: Path, folder: Path) -> Path:
    """`csv_path` written once as Parquet in `folder`, named by the CSV's fingerprint: `<64 digits>.parquet`.

    Every column is written as text (VARCHAR), exactly as the CSV holds it, so no guessed type changes a value. If
    the Parquet file for those bytes is already there, nothing is written, and its path is returned. The file is
    written under a temporary name (`<64 digits>.parquet.tmp`) and then renamed, as step 1.1 writes a landed file, so
    a crash in the middle of the write never leaves a part-written file under the final name. Paths go into the SQL
    through `sql_path`.
    """
    digits = fingerprint(csv_path.read_bytes()).removeprefix("sha256:")
    target = folder / f"{digits}.parquet"
    if not target.exists():
        folder.mkdir(parents=True, exist_ok=True)
        temporary = folder / f"{digits}.parquet.tmp"
        con = duckdb.connect()
        con.execute(
            f"COPY (SELECT * FROM read_csv({sql_path(csv_path)}, all_varchar = true))"
            f" TO {sql_path(temporary)} (FORMAT parquet)"
        )
        con.close()
        os.replace(temporary, target)
    return target


if __name__ == "__main__":
    con = connect()
    print("Lines that match no shipment:")
    for carrier, invoice_no, line_no, ref in unmatched(con):
        print(f"    {carrier} {invoice_no} line {line_no}: {ref!r}")
    print(f"Pence of the matched lines: {matched_totals(con)}")
    with tempfile.TemporaryDirectory() as folder:
        csv_path = HERE / "northern-2026-10.csv"
        parquet = to_parquet(csv_path, Path(folder))
        print(f"{csv_path.name}: {csv_path.stat().st_size} bytes as CSV, {parquet.stat().st_size} bytes as Parquet.")
        read = duckdb.connect()
        print(read.execute(f"DESCRIBE SELECT * FROM {sql_path(parquet)}").fetchall()[:2])
        print(read.execute(f"SELECT invoice_no, account_no, weight_kg FROM {sql_path(parquet)} LIMIT 3").fetchall())
