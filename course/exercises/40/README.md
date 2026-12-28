# SQL over the files with DuckDB, and Parquet

## Concept

**The goal of this step:** ask two of step 3.3's questions again in SQL, with DuckDB, and get exactly Polars' answers, and keep each landed CSV once as Parquet without a guessed type changing a value, so that a customer's data team can check the pipeline's numbers in the language it uses.

Module 3 removes copies and joins October's lines to their shipments in Python, with Polars. Many customers' data teams do not work in Python: they ask their questions in SQL, the language of databases, and they will ask whether the pipeline's numbers agree with theirs. This module does Module 3's work again in the tools such teams use. It starts with the smallest step: the same questions in SQL, over the same files, with no server to install.

[DuckDB](https://duckdb.org/docs/2.0/data/csv/overview.html) is a SQL database that runs inside the Python program, like a library, and reads CSV and Parquet files where they are. This step asks two of step 3.3's questions in SQL and checks, in the tests, that the answers are the ones Polars gives:

| File | What it holds |
|---|---|
| `lines.csv` | Step 3.3's 13 lines, with step 3.2's `ref_key` beside each reference (empty for `ACM-1O4236`, which has no key) |
| `shipments.csv` | acme-logistics' shipments, one row per consignment, as in step 0.2 |
| `northern-2026-10.csv` | Acme Northern Freight's October file from step 1.2, with leading zeros and values that do not fit their kind |

## Theory

**Read as text, then cast on purpose.** The given `connect` creates two **views** (saved queries that read the files each time they are used). Both read every column as text, with DuckDB's `all_varchar` option, which DuckDB's documentation describes as "skip type detection and assume all columns are of type `VARCHAR`" (VARCHAR is SQL's word for text). Then each column that is not text is cast on purpose, as Module 1 does: `line_no` to a whole number, the amount to exact pence. An empty field is `NULL`, SQL's word for a missing value, because the reader's NULL string is the empty string by default. A cast to `DECIMAL(12, 2)` (a number with exactly two decimal places) would round `41.255` to `41.26` without a word, so the view checks each amount first, as step 2.1 does, and DuckDB's `error` function stops the query with the amount named. The check is step 2.1's rule, matched on the text as the carrier wrote it: an optional minus, digits with a comma only between groups of three (`1,204.50`) or no commas at all, and at most two decimal places. Only then are the commas removed. The order matters: `4,35` is how a European carrier may write four euros thirty-five (a decimal comma), and with the commas removed first it would read as `435`, a hundred times too much. So `4,35`, `1,04.50` and `41.255` are all refused.

**`NULL` is not equal to anything, not even `NULL`.** In SQL, `x = NULL` is neither true nor false: it is `NULL`, and a `WHERE` keeps only rows where the condition is true. So `WHERE s.consignment_ref = NULL` keeps nothing, and the unmatched lines vanish without an error. Ask `IS NULL` instead. The usual way to find lines with no match is a **left join** (every line, with the shipment's columns where one matched and `NULL` where none did), then `WHERE s.consignment_ref IS NULL`. This is step 3.3's anti join, written in SQL.

**`NOT IN` has the same trap.** `WHERE l.ref_key NOT IN (SELECT consignment_ref FROM shipments)` looks like the same question. For `ACM-1O4236`, whose key is `NULL`, it asks whether `NULL` is not in the list, and the answer is `NULL`, not true, so that line is dropped. Polars' anti join keeps it (step 3.3); a SQL query has to be written to keep it too. The tests compare both answers, so the SQL and the Polars pipelines must agree line for line.

**Totals in SQL, per currency.** `SUM(minor) ... GROUP BY currency` adds the pence of the matched lines per currency, never across them (step 2.1). For October: **£2,782.13 and €697.60**, exactly step 3.3's matched totals. The credit note's −£45.00 is added with its sign.

**Parquet: each column stored together, with its type.** A CSV file stores rows one after another, as text, and says nothing about types. [Parquet](https://parquet.apache.org/) stores each column together, with its type written in the file. A query that needs two columns of fifty reads only those two, and a column of similar values compresses well. On a file of millions of rows that makes Parquet much smaller and faster to scan than the CSV. On a file of seven rows it is not: `northern-2026-10.csv` is 429 bytes as CSV and about 1,400 bytes as Parquet, because the file also holds its schema and other details about its columns. `python main.py` prints both sizes.

**A guessed type changes values for good.** Parquet keeps a column's type, so the type chosen when the file is written is the one every reader gets. Written with DuckDB's type detection, Acme Northern Freight's file loses information: `weight_kg` becomes a number, so `1.5e3` (scientific notation for 1.5 × 1,000) is stored as 1500.0, and `consignment_ref` becomes a number, which a reference is not. So `to_parquet` writes every column as text, exactly as the landed CSV holds it, and Module 1's contract casts it later. Leading zeros (`0007012`) and values that do not fit (`12O.00`) survive, to be checked or refused with their reasons.

**Written once, by its bytes, and never half-written.** `to_parquet` names the Parquet file by the CSV's SHA-256 fingerprint (step 1.1), so the same landed bytes are written once, and a corrected file, whose bytes differ, is written as a new Parquet file beside the old one. Because a file that exists counts as written, a crash in the middle of the write must never leave a part-written file under the final name. So `to_parquet` writes to `<64 digits>.parquet.tmp` and then renames it with `os.replace`, which on one disk either happens whole or not at all, step 1.1's rule for a landed file. Rename with `os.replace` or `Path.replace`, not `shutil.move`: when a rename fails, `shutil.move` copies the file under the final name instead, and a copy is not crash-safe. The tests stop the program just before the rename, whichever of DuckDB's ways of running SQL you use, and expect no file under the final name; then a second call must write the whole file.

**A path in SQL is text in quotes.** A path goes into a query between single quotes, so an apostrophe in a folder's name, as in `O'Brien`, would end the text early. The given `sql_path` writes a path as SQL text, with each apostrophe doubled (`''`), which is how SQL writes one; use it for every path you put into a query.

**What the step does not do.** It does not move the whole pipeline to SQL. Step 4.2 keeps one row per key with a window function, and the rest of this module builds the same work as dbt models and as a PySpark job.

## Check questions

```question
id: null-equals
prompt: A query asks WHERE s.consignment_ref = NULL to find lines with no shipment. What does it return?
options:
  - The lines with no shipment
  - No rows, because a comparison with NULL is never true, so WHERE keeps nothing
  - An error
answer: No rows, because a comparison with NULL is never true, so WHERE keeps nothing
explanation: >-
  x = NULL gives NULL, and WHERE keeps only rows where the condition is true. IS NULL asks the question that was meant.
```

```question
id: not-in-null
prompt: Why can WHERE l.ref_key NOT IN (SELECT consignment_ref FROM shipments) lose the line with reference ACM-1O4236?
options:
  - Because NOT IN is slower than a join
  - Because its key is NULL, and "NULL is not in the list" is NULL, not true, so the line is dropped
  - Because the letter O is not allowed in SQL
answer: Because its key is NULL, and "NULL is not in the list" is NULL, not true, so the line is dropped
explanation: >-
  A left join with IS NULL keeps it, as Polars' anti join does.
```

```question
id: parquet-text
prompt: Why does to_parquet write every column of Acme Northern Freight's file as text?
options:
  - Because Parquet cannot store numbers
  - Because Parquet keeps the type chosen when it is written, and a guessed type would change 1.5e3 to 1500.0 and turn references into numbers for every later reader
  - Because text files are smaller
answer: Because Parquet keeps the type chosen when it is written, and a guessed type would change 1.5e3 to 1500.0 and turn references into numbers for every later reader
explanation: >-
  The landed copy keeps exactly what the source sent. The contract's cast happens later, with a reason for every value
  that does not fit.
```

```question
id: why-compare
prompt: In your own words, why do the tests check that SQL and Polars give the same answers?
answer: >-
  Because a customer's data team will compare the two, and a difference makes both numbers doubtful. If the SQL and
  the Polars pipeline agree on every unmatched line and every total, the logic is the same in both, whichever one the
  customer runs.
explanation: >-
  Two pipelines that should agree, checked against each other, catch mistakes that each would hide on its own.
```

## Hands-on

`main.py` holds `connect`, which creates the views `lines` and `shipments`, `sql_path`, which writes a path as SQL text, and `fingerprint` from step 1.1. Write three functions, and read `test_main.py` first:

- `unmatched(con)` returns the lines that match no shipment, a missing key included, in SQL, ordered by invoice and line number with `ORDER BY` (SQL promises no order without one).
- `matched_totals(con)` returns the pence of the matched lines per currency, in SQL.
- `to_parquet(csv_path, folder)` writes a CSV once as Parquet, every column as text, named by the CSV's fingerprint, through a temporary file that it then renames.

`con.execute(sql).fetchall()` runs a query and returns its rows as tuples. Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/40   # this step's folder: 40 is step 4.1
python main.py
```

It prints the unmatched lines, the matched totals, both sizes of Acme Northern Freight's file, and the first values read back from its Parquet file.

## Recap and next

The same questions now have the same answers in SQL, and each landed CSV is kept as Parquet without a guessed type changing a value. **Next:** step 4.2 keeps one row per key in SQL, with a window function and an order that has no ties.
