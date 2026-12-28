# Recap: what we learned

Module 4 does Module 3's work again in SQL, the language a customer's data team is most likely to use, so that the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor) gives the same numbers whichever tool runs it. Module 3 joins October's lines to their shipments in Python; after this module's first steps, the same unmatched lines and the same totals come out of SQL, the shipments table itself is built from the transport system's updates with an order that has no ties, and each landed CSV is kept as Parquet without a guessed type. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 4.1 · SQL over the files with DuckDB, and Parquet

- **The problem.** A data team asks its questions in SQL and compares the answers with the pipeline's. In SQL, a comparison with `NULL` is never true, so `= NULL` and `NOT IN` quietly lose the line whose key is missing. A Parquet file written with guessed types changes values for every later reader.
- **Our approach.** DuckDB runs SQL inside the program over the files where they are. Unmatched lines come from a left join with `IS NULL`, totals from `GROUP BY currency`, and the tests compare every answer with Polars'. Each landed CSV is written once as Parquet, every column as text, named by its fingerprint.
- **In production?** Yes. Teams keep landed files as Parquet (often in a cloud store), query them with DuckDB or a warehouse, and keep a test that the SQL and the Python agree on the numbers finance sees.

### 4.2 · Window functions: one row per key

- **The problem.** The shipments table is built from many updates per consignment. An order with ties lets the database choose which update is kept, so a weight can change from run to run.
- **Our approach.** `ROW_NUMBER` over each consignment, ordered by the written rule (latest time, then the highest update number), keeps row 1. The tests load the updates in two orders and expect the same answer, and `ties` names the consignments where time alone would not decide.
- **In production?** Yes. Every "latest row per key" query states a full order, and a check for ties runs on each load, because a new source can bring ties the old one never had.

## Check questions

```question
id: recap-null
prompt: Which SQL finds the lines whose key matches no shipment, a missing key included?
options:
  - WHERE l.ref_key NOT IN (SELECT consignment_ref FROM shipments)
  - A LEFT JOIN on the key, then WHERE s.consignment_ref IS NULL
  - WHERE s.consignment_ref = NULL
answer: A LEFT JOIN on the key, then WHERE s.consignment_ref IS NULL
explanation: >-
  NOT IN drops a line whose key is NULL, and = NULL keeps nothing. IS NULL asks the question that was meant.
```

```question
id: recap-parquet
prompt: What does Parquet store that a CSV file does not?
options:
  - Nothing; it is a CSV with another name
  - Each column together, with its type, so a reader gets the type chosen when the file was written
  - Only numbers
answer: Each column together, with its type, so a reader gets the type chosen when the file was written
explanation: >-
  That is why the landed copy is written as text: the contract's cast happens later, with a reason for every value
  that does not fit.
```

```question
id: recap-tie
prompt: A ROW_NUMBER is ordered by updated_at alone, and two updates of a consignment share a time. What should change?
options:
  - Nothing, the database picks the first
  - Add a column to the order that settles the tie, such as the update number, and test with the rows in another order
  - Remove one of the updates
answer: Add a column to the order that settles the tie, such as the update number, and test with the rows in another order
explanation: >-
  SQL promises no order among tied rows. A full written order makes the kept row the same on every run.
```

```question
id: recap-same-answers
prompt: In your own words, why does this module check its SQL against the Polars answers of Module 3?
answer: >-
  Because the customer's team and the pipeline must agree on every number. If two tools that should give the same
  answer do, the logic is the same in both, and a difference points straight at a mistake in one of them.
explanation: >-
  Agreement between two independent implementations is evidence; a single implementation can only be trusted.
```

## Further reading

- [DuckDB: reading CSV files](https://duckdb.org/docs/2.0/data/csv/overview.html), including `all_varchar` and how empty values are read
- [Apache Parquet](https://parquet.apache.org/), the columnar file format

**Next:** the rest of Module 4, dbt models with tests and contracts, and the same job in PySpark, is [coming soon](https://github.com/IcodeNet/icode-course-fde-data/blob/main/docs/course-plan.md).
