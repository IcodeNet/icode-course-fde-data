# Recap: what we learned

**The goal of this step:** go back over Module 4, step by step, so that you can say what each step solved, how, and what a team does at work, and can explain to a customer's data team why the SQL, dbt and PySpark versions of the job give the same numbers.

Module 4 does Module 3's work again where a customer's data team works: in SQL, in dbt and in PySpark, so that the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor) gives the same numbers whichever tool runs it. Module 3 joins October's lines to their shipments in Python; after this module, the same unmatched lines and the same totals come out of DuckDB's SQL, the shipments table is built from the transport system's updates with an order that has no ties, the whole job is a dbt project that tests itself on every build, and the same job runs in PySpark with DuckDB's answers, row for row. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 4.1 · SQL over the files with DuckDB, and Parquet

- **The problem.** A data team asks its questions in SQL and compares the answers with the pipeline's. In SQL, a comparison with `NULL` is never true, so `= NULL` and `NOT IN` quietly lose the line whose key is missing. A Parquet file written with guessed types changes values for every later reader.
- **Our approach.** DuckDB runs SQL inside the program over the files where they are. Unmatched lines come from a left join with `IS NULL`, in an order `ORDER BY` writes, totals from `GROUP BY currency`, and the tests compare every answer with Polars'. An amount is checked against step 2.1's rule as the carrier wrote it, before its commas are removed, so `4,35` (a decimal comma) is refused, not read as 435.00, and a third decimal place is refused, not rounded by the cast. Each landed CSV is written once as Parquet, every column as text, named by its fingerprint, through a temporary file that is renamed, so a crash leaves no part-written file under the final name.
- **In production?** Yes. Teams keep landed files as Parquet (often in a cloud store), query them with DuckDB or a warehouse, and keep a test that the SQL and the Python agree on the numbers finance sees.

### 4.2 · Window functions: one row per key

- **The problem.** The shipments table is built from many updates per consignment. An order with ties lets the database choose which update is kept, so a weight can change from run to run. `GROUP BY` with `max()` keeps the largest value of each column, not the latest update, so a re-weighing that brings a weight down is lost.
- **Our approach.** `ROW_NUMBER` over each consignment, ordered by the written rule (latest time, then the highest update number, both with `NULLS LAST` written out, and a time with no offset read as UTC), keeps row 1 whole. The tests load the updates in two orders and expect the same answer, and `ties` names the consignments where time alone would not decide.
- **In production?** Yes. Every "latest row per key" query states a full order, and a check for ties runs on each load, because a new source can bring ties the old one never had.

### 4.3 · Models in dbt: staging, then marts

- **The problem.** Queries kept one by one know nothing about each other: a fix made in one does not reach the others, and nobody writes down which table must be built first.
- **Our approach.** A dbt project on DuckDB: one staging model per source, which types each column once, the shipments built from their updates, and a mart of every line priced by its weight tier, which reads only models with `ref`. dbt builds them in the order the `ref`s give, with its profile in the step's folder and no network. The tests make a fix in staging and expect the mart to have it.
- **In production?** Yes. Teams keep the project in git, review each model change in a pull request, and run `dbt build` on a schedule; only staging models read sources.

### 4.4 · Tests and contracts in dbt

- **The problem.** dbt builds wrong tables as happily as right ones: a line sent twice, a currency nobody agreed or a shipment with two rows reaches finance with a green build.
- **Our approach.** `unique` and `not_null` on each line's key (its carrier, invoice and line number, each normalised, as step 0.2 defines it), `accepted_values` on its currency, and `unique` on each shipment, with severity `error`, so they stop every model after them. A `relationships` test from the lines to the shipments, and `not_null` on the key, with severity `warn`, so every unmatched line is named for a person, by its carrier, invoice and line, and the rest are still priced. An enforced contract on the shipments refuses a column of the wrong type, a missing one or one it does not name.
- **In production?** Yes. Each test's severity is agreed with the people who use the table, the failing rows are kept for a person to see, and the same project moves to a cloud warehouse with its tests and contracts unchanged.

### 4.5 · The same job in PySpark, and when you need it

- **The problem.** On Spark, the work is spread over partitions and rows move between them in every join and window, so code that relies on row order (the last row in the file, the order rows come back in) gives different answers on different runs.
- **Our approach.** The same staging and mart in PySpark, in local mode: the latest update with `row_number` over a window with a written order, and the rows sorted before they are collected. The tests compare every row with DuckDB's answer, with the updates reversed and spread over 4 partitions that adaptive execution may not merge. Without Java 17 or later, the first test fails with how to install it, and the others are skipped.
- **In production?** Only when the data outgrows one computer or the customer's platform runs on Spark. acme-logistics' few thousand lines a month do not need it yet, and the job is written so that moving it changes the engine, not the answers.

## Check questions

```question
id: recap-mart-source
prompt: Why does the mart priced_lines read stg_lines with ref instead of reading the source lines directly?
options:
  - Because dbt cannot read a source in a mart
  - Because a fix made once in staging then reaches the mart and every other model that reads stg_lines, and dbt builds staging first
  - Because ref is faster than source
answer: Because a fix made once in staging then reaches the mart and every other model that reads stg_lines, and dbt builds staging first
explanation: >-
  ref names the table and records the dependency. A mart with its own copy of the staging work misses every fix,
  and two tables disagree about the same line.
```

```question
id: recap-severity
prompt: A relationships test from stg_lines.ref_key to shipments.consignment_ref finds one line. With severity warn, what happens?
options:
  - The build stops and the mart is skipped
  - The line is reported, with the rows the test found kept for a person, and the mart is still built
  - The line is removed from stg_lines
answer: The line is reported, with the rows the test found kept for a person, and the mart is still built
explanation: >-
  Unmatched lines are expected and go to a person. A rule whose failure would mislead finance, such as a line sent
  twice, is an error that stops every model after it.
```

```question
id: recap-row-order
prompt: In your own words, why does the PySpark job give the same answers as DuckDB on every run?
answer: >-
  Because nothing in it relies on the order rows happen to arrive in: the latest update comes from row_number over a
  window with a full written order, the rows are sorted before they are collected, and the tests compare every row
  with DuckDB's answer with the input reversed and spread over partitions.
explanation: >-
  Spark moves rows between partitions in every join and window. Written orders and a comparison with an
  independent engine are what make the answer the same everywhere.
```

## Further reading

- [DuckDB: reading CSV files](https://duckdb.org/docs/2.0/data/csv/overview.html), including `all_varchar` and how empty values are read
- [Apache Parquet](https://parquet.apache.org/), the columnar file format
- [dbt: how we structure our dbt projects, staging](https://docs.getdbt.com/best-practices/how-we-structure/2-staging), and the [`ref` function](https://docs.getdbt.com/reference/dbt-jinja-functions/ref)
- [dbt: data tests](https://docs.getdbt.com/reference/resource-properties/data-tests), [severity](https://docs.getdbt.com/reference/resource-configs/severity) and [model contracts](https://docs.getdbt.com/docs/mesh/govern/model-contracts)
- [dbt-duckdb](https://github.com/duckdb/dbt-duckdb), the adapter, with sources read from files
- [dbt's supported data platforms](https://docs.getdbt.com/docs/supported-data-platforms), for the same project on a cloud warehouse
- [PySpark's documentation](https://spark.apache.org/docs/latest/api/python/), and [Adoptium](https://adoptium.net/) for a free Java runtime

**Next:** Module 5, streams of late and out-of-order events from Kafka, starts with [step 5.1, a consumer you can restart](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/50/README.md).
