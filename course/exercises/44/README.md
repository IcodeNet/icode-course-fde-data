# Models in dbt: staging, then marts

## Concept

**The goal of this step:** build step 4.1's and step 4.2's tables again as a dbt project, so that a customer's data team can read, run and change them the way it changes everything else, and so that a fix made once reaches every table after it.

Steps 4.1 and 4.2 ask their questions in SQL, one query at a time, from Python. A customer's data team rarely keeps its SQL like that. It keeps it in [dbt](https://docs.getdbt.com/), a tool that builds a folder of SQL files into tables, in the right order. Each file is a **model**: one `SELECT`, which dbt turns into one table. When a model reads another model, it says so with `ref`, and dbt works out from those names which tables to build first. What steps 4.1 and 4.2 leave unsolved is that their queries know nothing about each other: when the amount's cast changes in one, nobody knows which other queries need the same change. This step puts the same work into models that name what they read.

| File | What it holds |
|---|---|
| `lines.csv` | Step 4.1's 13 lines, with step 3.2's `ref_key` beside each reference |
| `shipment_updates.csv` | Step 4.2's 15 updates of the seven October consignments |
| `rate_tiers.csv` | The weight tiers of Acme Haulage's October rate card (step 2.4), one row per tier, with the card's currency |
| `shipments.csv` | Step 0.2's shipments, which the tests compare with the model `shipments` |
| `dbt_project.yml` | The project: its name, where its models are, and that every model is built as a table |
| `profiles.yml` | Where dbt builds the tables: one DuckDB file, with no server and no password |

## Theory

**Sources, staging and marts.** dbt's guide to [structuring a project](https://docs.getdbt.com/best-practices/how-we-structure/2-staging) puts models in layers. A **source** is a table that something outside dbt writes: here, each CSV file. A **staging model** reads one source, with the [`source` function](https://docs.getdbt.com/docs/build/sources), and does the dull, important work once: names, types and units. The guide says that staging models should have "a 1-to-1 relationship to our source tables" and that they "are the only place we'll use the `source` macro" (a macro is a small template function). A **mart** is a table built for the people who use it, here finance; it reads only other models, with `ref`. This project has three staging models (`stg_lines`, `stg_shipment_updates` and `stg_rate_tiers`, the `stg_` prefix naming the layer), one model between the layers, `shipments`, and one mart, `priced_lines`.

**Staging refuses what it cannot read exactly.** A cast to `decimal(12, 2)` (a number with exactly two decimal places) rounds: `41.255` becomes `41.26`, and Acme Northern Freight's file holds `41.255`. Removing the commas before the check misreads too: `4,35` (a decimal comma, four euros thirty-five) would become `435` and 43,500 pence, and `1,04.50` would become 10,450. Step 2.1 refuses all three, and so does `stg_lines`: it checks the amount as the carrier wrote it against step 2.1's rule (digits with a comma only between groups of three, as in `1,204.50`, or no commas, and at most two decimal places), removes the commas only after that, and sends any other amount to DuckDB's `error('...')` function, which stops the build with a message that names the amount, so nothing after staging is built on a rounded or misread number.

**`shipments` keeps step 4.2's rule whole.** The latest update of each consignment, `updated_at` then `update_no`, both newest first with `nulls last` written out, and the latest row kept whole, never the largest value of each column. The tests build updates that correct each other: a re-weighing that brings a weight down, a latest update with no delivery date yet, an update with no time, and a time written with no offset, which the profile's `settings` read as UTC (DuckDB's `TimeZone`), whatever the time zone of the computer. The same `settings` put `NULL`s first under `desc` when a query does not say (DuckDB's `default_null_order`, set to PostgreSQL's and Snowflake's order), so a model without `nulls last` gets here what it would get on those warehouses, and the tests catch it.

**`ref` builds the order.** dbt's [documentation of `ref`](https://docs.getdbt.com/reference/dbt-jinja-functions/ref) says that it "compiles to the full object name in the database" and that dbt uses these references "to automatically build the dependency graph", so it builds the models "in the correct order". `priced_lines` names `stg_lines`, `shipments` and `stg_rate_tiers` with `ref`; `shipments` names `stg_shipment_updates`. dbt builds the staging models first, then `shipments`, then the mart, and nobody writes the order down. The tests read the order from the run results dbt writes, and what each model reads from its manifest (the file in which dbt records every model and what it depends on).

**A mart that reads a source directly misses every fix in staging.** Suppose Acme Haulage confirms that `ACM-1O4236`, typed with a letter O, is shipment ACM-104236. The fix goes in one place: the staging model of the lines. Every model that reads `stg_lines` with `ref` gets the fix on the next build. A mart that reads `{{ source('acme', 'lines') }}` itself, with its own copy of the casts, does not: it still says the line matches nothing, and two tables now disagree about the same line. The tests make the fix in staging and expect the mart to price the line: ACM-104236 weighs 530 kg, so the 500 to 650 kg tier, £295.00, against £330.00 billed, a difference of £35.00.

**The mart keeps every line.** `priced_lines` joins the lines to the shipments with a **left join**, so a line with no shipment stays, with `matched` false and no weight (step 3.3's rule: never drop an unmatched line). It joins each delivery line in the card's currency to its weight tier: over the tier's lower bound and up to and including its upper bound, and the last tier has no upper bound (`up_to_kg` is `NULL`), as step 2.4 defines them. The difference is billed minus agreed, so a positive number is an overcharge, as in step 2.5. A line in euros is not priced against a card in pounds, and the fuel surcharge and the fees are left to step 2.5's Python: this mart prices the delivery charge only, so `agreed_minor` is `NULL` for the other lines. For October, every delivery line in pounds is billed exactly at the card's price, and the matched lines add up to step 4.1's totals: **£2,782.13 and €697.60**.

**dbt here: on DuckDB, on your computer, with no network.** dbt talks to a database through an **adapter**; [dbt-duckdb](https://github.com/duckdb/dbt-duckdb) is the one for DuckDB. Its README says a source can be read from an `external_location`, written as a pattern in which `{name}` stands for each table's name, and that it "can also be a function call": here `read_csv('<folder>/{name}.csv', all_varchar = true)`, every column as text, as in step 4.1. The folder is SQL text in single quotes, so the given `sources_yml` doubles each apostrophe in it (a folder named `O'Brien` would otherwise end the text early). The **profile** says which database to use. It usually lives in a `.dbt` folder in your home folder; here it is `profiles.yml` in this step's folder, which the given `build` passes to dbt with `--profiles-dir`, and the DuckDB file goes into the build folder through the environment variable `ACME_DUCKDB_PATH`. dbt can send anonymous usage statistics; `dbt_project.yml` switches them off (`send_anonymous_usage_stats: false`), and `build` also sets `DO_NOT_TRACK=1`, which [dbt's page on usage statistics](https://docs.getdbt.com/reference/global-configs/usage-stats) names as the way to opt out. The project uses no dbt packages, so nothing is downloaded. `build` runs the `dbt` command that `npm run setup` installs (dbt-core 1.12.8 and dbt-duckdb 1.12.0) as its own program, as a team runs it.

**What the step does not do.** It does not test the tables: step 4.4 adds dbt's tests and a contract, so a bad load stops before finance sees it. It does not price the fuel surcharge or the fees in SQL, and it does not move the pipeline to dbt for good: the Python of Modules 2 and 3 and these models give the same answers, and the customer's team chooses where to keep them.

## Check questions

```question
id: ref-order
prompt: How does dbt know to build shipments before priced_lines?
options:
  - The models are built in alphabetical order
  - priced_lines names shipments with ref, and dbt builds a model after every model it refs
  - The order is written in dbt_project.yml
answer: priced_lines names shipments with ref, and dbt builds a model after every model it refs
explanation: >-
  ref both names the table and records the dependency. dbt reads every ref when it parses the project and builds the
  models in that order.
```

```question
id: mart-reads-source
prompt: The staging model stg_lines fixes a reference that a carrier typed with a letter O. A mart reads source('acme', 'lines') directly. What happens on the next build?
options:
  - The mart gets the fix, because dbt applies staging to every source
  - The mart does not get the fix, so it and every model that reads stg_lines disagree about the same line
  - dbt refuses to build the mart
answer: The mart does not get the fix, so it and every model that reads stg_lines disagree about the same line
explanation: >-
  Only models that read stg_lines with ref get what stg_lines does. That is why only staging models read sources.
```

```question
id: left-join-mart
prompt: Why does priced_lines join the lines to the shipments with a left join?
options:
  - A left join is faster
  - So a line with no shipment stays in the mart, with matched false, instead of disappearing
  - So each line is priced twice
answer: So a line with no shipment stays in the mart, with matched false, instead of disappearing
explanation: >-
  An inner join drops ACM-104299 and ACM-1O4236, and their £845.00 vanish from finance's view without an error, as
  in step 3.3.
```

```question
id: profile-in-step
prompt: In your own words, why is the profile in the step's folder, and why does build set DO_NOT_TRACK=1?
answer: >-
  So that dbt runs the same on every computer and in CI: it reads no profile from a home folder that may point at
  another database, needs no server or password, and sends nothing over the network.
explanation: >-
  A build that depends on a file in someone's home folder, or on the network, cannot be repeated by a test. Keeping
  the profile with the project and switching off usage statistics keeps the build local and repeatable.
```

## Hands-on

`main.py` holds the given staging models `STG_SHIPMENT_UPDATES` and `STG_RATE_TIERS`, `sources_yml`, and `build`, which writes the project into a folder and runs `dbt build` there, with `query`, `run_order` and `depends_on` to read what it built. Write three functions, each returning the SQL of one model, and read `test_main.py` first:

- `stg_lines_sql()` returns the staging model of the lines, read from the source with `source()`, the amount as exact pence, and an amount that step 2.1 refuses (commas not between groups of three digits, or a third decimal place) stopped with `error('...')`.
- `shipments_sql()` returns the latest update of each consignment, from `stg_shipment_updates`, by step 4.2's rule.
- `priced_lines_sql()` returns the mart: every line, matched or not, priced by its weight tier, read only with `ref()`.

A model is the text of a `SELECT`, with `{{ ref('name') }}` or `{{ source('acme', 'name') }}` where a table's name goes; dbt replaces each with the table's full name. Press **Run tests**. Red at the start is normal. Each test that builds runs dbt, which takes a few seconds.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/44   # this step's folder: 44 is step 4.3
python main.py
```

It prints what dbt printed, the order it built the models in, what the mart reads, and every priced line. If a model is wrong, dbt's message names the model and the line of its SQL.

## Recap and next

The same tables are now dbt models: staging reads each source once, the mart reads only models, and `ref` gives the order. **Next:** step 4.4 tests the tables in dbt, with `unique`, `not_null`, `accepted_values` and `relationships`, and a contract that refuses a column of the wrong type.
