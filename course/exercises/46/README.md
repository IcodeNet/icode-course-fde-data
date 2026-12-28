# Tests and contracts in dbt

## Concept

**The goal of this step:** make the dbt project of step 4.3 check its own tables on every build, so that a line sent twice, a currency nobody agreed or a shipment with two rows stops the build before the mart, and every line that matches no shipment is named for a person.

Step 4.3 builds the tables in the right order, and nothing checks them. If the transport system sent a consignment twice, the mart would join each of its lines twice and count their money twice (step 3.3), and dbt would report success. Step 1.3 turned a source's contract into checks on every row, in Python. A customer's data team writes the same checks in dbt, next to the models, so they run each time the tables are built. This step adds them.

The files are step 4.3's: `lines.csv`, `shipment_updates.csv` and `rate_tiers.csv` as the sources, `dbt_project.yml` and `profiles.yml` for dbt. `main.py` gives step 4.3's models, with one column added to `stg_lines`: `line_key`, the carrier, the invoice number and the line number together (`"Acme Haulage"/"INV-7001"/1`).

## Theory

**A data test is a query for the rows that break a rule.** dbt's [data tests](https://docs.getdbt.com/reference/resource-properties/data-tests) are written in YAML next to the models, and dbt turns each into a `SELECT` that returns the rows that break the rule. No rows, and the test passes. dbt has four built in:

| Test | What dbt's documentation says it checks | Here |
|---|---|---|
| `unique` | "no duplicate values present in a field" | `line_key`: one line, one key; `consignment_ref` in `shipments`: one row per consignment |
| `not_null` | "no `null` values present in a column" | `line_key`, `consignment_ref`, and `ref_key` (see below) |
| `accepted_values` | "all of the non-`null` values in a column are present in a supplied list" | `currency`: GBP or EUR, the contracts' currencies |
| `relationships` | "all of the records in a child table have a corresponding record in a parent table", which it calls referential integrity | `ref_key` in `stg_lines` (the child) against `consignment_ref` in `shipments` (the parent) |

`unique` checks one column, which is why `stg_lines` has `line_key`: the carrier, the invoice number and the line number together are the line's key. [Step 0.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/02/README.md) puts the carrier in the key, because two carriers may both send an invoice INV-7002; without it, Acme Northern Freight's INV-7001 line 1 and Acme Haulage's would share a key, and `unique` would stop the whole month's mart over two lines that are both right. Each part is normalised before it goes into the key, as step 0.1 compares key values: the spaces around the text removed and the line number read as a whole number, so a line sent again as ` 1` gets the key of line `1`, and `unique` catches it. Each text part is written as JSON text with DuckDB's `to_json`: in double quotes, with any quote inside it escaped. Joined with a bare `/`, carrier `Acme/North` with invoice `INV-1` and carrier `Acme` with invoice `North/INV-1` would both give `Acme/North/INV-1/1`, and `unique` would stop the month over two different lines; in quotes they are `"Acme/North"/"INV-1"/1` and `"Acme"/"North/INV-1"/1`. Invoice numbers such as `INV/2026/001` are common. A part that is empty or only spaces becomes `NULL` (`nullif(trim(x), '')`), and joining text to a `NULL` with `||` gives `NULL`, so such a line has no key at all and `not_null` stops the build; without `nullif`, an invoice number of three spaces would give a key that passes both tests. Each test's settings go under `arguments`, which the documentation says is "available in v1.10.5 and higher", and how it fails goes under `config`.

**The relationship goes from the lines to the shipments.** "Every line's key is a shipment's" is the rule: the lines are the child, the shipments the parent. For October, the test finds one line, `ACM-104299`, and dbt keeps the rows it found in a table of their own (`+store_failures: true` in `dbt_project.yml`), so a person can see them. Written the other way round, "every shipment has a line", the test passes, because all seven October shipments are invoiced, and the line that matches nothing passes unseen. Written on the wrong column, `consignment_ref` as the carrier typed it, it reports four references, two of which (`acm 104232` and `104234`) match a shipment once their key is normalised (step 3.2), so a person checks lines that are fine. The rule is on the normalised key, from the child to the parent.

**A missing key passes the relationship test.** The [relationships test's SQL](https://github.com/dbt-labs/dbt-adapters/blob/main/dbt-adapters/src/dbt/include/global_project/macros/generic_test_sql/relationships.sql) reads the child's column `where {{ column_name }} is not null`: a line with no key is never compared, the same `NULL` rule as step 4.1. `ACM-1O4236` has no key, so only a `not_null` test on `ref_key` finds its line. Each rule needs its own test, and `accepted_values` skips `NULL` too, for the same reason.

**Error stops the models after it; warn reports and goes on.** dbt's page on [severity](https://docs.getdbt.com/reference/resource-configs/severity) says a test's severity is `error` by default, and that a test with `severity: warn` "will only ever return a warning, and not cause errors". [`dbt build`](https://docs.getdbt.com/reference/commands/build) builds each model and then runs its tests, and says that "a test failure will cause those downstream resources to skip entirely": with `error`, a failed test on `stg_lines` stops `priced_lines`. Which severity each rule gets is a decision about the business, written down:

- A line sent twice (`unique` on `line_key`), a line with no `line_key` (`not_null` on `line_key`), or a currency no contract names (`accepted_values` on `currency`): **error**. The mart would be wrong, so finance must not see it.
- A shipment with two rows, or with no reference (`unique` and `not_null` on `shipments.consignment_ref`): **error**, before the join can count a line twice.
- A line whose `ref_key` matches no shipment (`relationships`), or that has no `ref_key` (`not_null` on `ref_key`): **warn**. Such lines are expected every month; they go to a person (step 3.4's review queue), and the other lines are still priced. As `error`, one unmatched line would stop the whole month's mart.

**A warning names the line, not only the reference.** A person settles a line of an invoice, so a warning must say which: the carrier, the invoice number and the line number. The `not_null` test keeps each failing row whole. The `relationships` test keeps only the references it found (in a column named `from_field`), and two lines can share one unknown reference, so the given `warned_lines` reads each line back from `stg_lines` by its reference. For October it names Acme Haulage INV-7003 line 3 (`ACM-104299`) and INV-7004 line 1 (`ACM-1O4236`).

**A model contract refuses a column of the wrong type.** A test checks the rows after the table is built. A [model contract](https://docs.getdbt.com/docs/mesh/govern/model-contracts) checks the shape before: with `contract: {enforced: true}`, the contract "must include every column's `name` and `data_type`", and dbt runs "a 'preflight' check to ensure that the model's query will return a set of columns with names and data types matching the ones you have defined". If `shipments` ever gives `weight_kg` as text, leaves out a column the contract names, or gives one it does not name, dbt refuses to build it, prints a table of the columns that do not fit, and skips every model after it. It is step 1.3's contract again, on a table instead of a file: the mart can rely on the weight being a whole number, because nothing else gets built.

**What the step does not do.** It does not decide what happens to the unmatched lines: step 3.4's review queue does. Module 6 adds quality checks with owners and a gate that the AI step reads behind.

**A reading, at no cost: dbt on a cloud warehouse.** Most customers run dbt on a cloud warehouse such as Snowflake, BigQuery or Databricks, not on DuckDB. Nothing here needs an account; this is a reading only. [dbt's list of supported data platforms](https://docs.getdbt.com/docs/supported-data-platforms) says that "dbt connects with data platforms by using a dedicated adapter plugin for each", and lists DuckDB beside them. When the same project moves to a warehouse:

- **What changes.** The adapter (`dbt-snowflake` instead of `dbt-duckdb`) and its connection profile, which then holds an account, a role and a secret read from the environment, never a file in the repository. The SQL dialect: functions such as `replace`, the `timestamptz` type and `read_csv` differ, and a source is a table the customer's loading tool writes, not a file. How tables are built and paid for: the warehouse charges for the computing time and storage of each build, so teams build only the models that changed and make large tables **incremental**: each build processes only the new rows. [dbt's page on incremental models](https://docs.getdbt.com/docs/build/incremental-models) says: "Defining the optional `unique_key` parameter enables updating existing rows instead of just appending new rows." With a `unique_key`, a row whose key is already in the table is updated, which is what a correction needs. Without one, the page says, "most adapters will result in `append`-only behavior": every row is added again, so a corrected line would sit in the table beside the line it corrects.
- **What stays the same.** The models, `ref` and `source`, the order dbt builds them in, the tests and their severities, and the contracts. That is why the tests are written in dbt: they move with the project.

## Check questions

```question
id: relationship-direction
prompt: A relationships test is written on shipments.consignment_ref, to stg_lines.ref_key. What does it find for October?
options:
  - The line whose reference ACM-104299 matches no shipment
  - Nothing, because every shipment has a line, so the line that matches no shipment passes unseen
  - Every line in euros
answer: Nothing, because every shipment has a line, so the line that matches no shipment passes unseen
explanation: >-
  The rule is that every line's key is a shipment's: the lines are the child and the shipments the parent. The other
  way round asks a different question.
```

```question
id: relationship-null
prompt: Why does the line with reference ACM-1O4236, whose key is NULL, pass the relationships test?
options:
  - Because dbt corrects the letter O
  - Because the test reads only rows whose key is not NULL, so a missing key is never compared; a not_null test finds it
  - Because it matches ACM-104236
answer: Because the test reads only rows whose key is not NULL, so a missing key is never compared; a not_null test finds it
explanation: >-
  The relationships test's SQL has where column is not null. Each rule needs its own test.
```

```question
id: severity-choice
prompt: Why is the relationships test on ref_key set to severity warn, while unique on line_key is error?
options:
  - Because warn tests run faster
  - Because unmatched lines are expected and go to a person while the rest are priced, but a line counted twice makes the mart wrong
  - Because dbt allows only one error test per model
answer: Because unmatched lines are expected and go to a person while the rest are priced, but a line counted twice makes the mart wrong
explanation: >-
  An error stops every model after the test. Severity is a business decision: stop what would mislead finance,
  report what a person can settle.
```

```question
id: contract-vs-test
prompt: In your own words, what does the contract on shipments catch that a data test does not?
answer: >-
  A column of the wrong type, a missing one or one it does not name, before the table is built: dbt checks the
  query's columns against the contract and refuses to build the model, so nothing after it reads a weight stored as
  text. A data test checks the rows after the table is built.
explanation: >-
  Tests check values; a contract checks the shape. Together they hold a table to the same promise that step 1.3
  holds a file to.
```

## Hands-on

`main.py` holds step 4.3's models, `build`, which writes the project with your tests and contract and runs `dbt build`, and `outcomes`, `model_status`, `failing_rows` and `warned_lines`, which read what dbt reported. Write two functions, each returning the YAML entry of one model as a Python dict (the given `schema` writes them out), and read `test_main.py` first:

- `line_tests()` returns the tests of `stg_lines`: `unique` and `not_null` on `line_key`, `accepted_values` on `currency`, and `not_null` and `relationships` on `ref_key`, with severity `warn`.
- `shipments_contract()` returns the enforced contract of `shipments`, each column with its type, and `unique` and `not_null` on `consignment_ref`.

A test with no settings is its name (`"unique"`); one with settings is a dict of its name to `{"arguments": {...}, "config": {...}}`. Press **Run tests**. Red at the start is normal. Each test that builds runs dbt, which takes a few seconds.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/46   # this step's folder: 46 is step 4.4
python main.py
```

It prints the end of dbt's report, each model's status, and each test's outcome with the rows it found: two warnings, each naming its line by carrier, invoice and line number: INV-7003 line 3 (`ACM-104299`) and INV-7004 line 1 (`ACM-1O4236`).

## Recap and next

The project now checks itself on every build: what would mislead finance stops the mart, what a person can settle is named, and the contract keeps the shipments' shape. **Next:** step 4.5 does the same pricing job in PySpark, and says when a customer needs it.
