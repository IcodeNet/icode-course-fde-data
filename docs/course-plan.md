# Course plan: Data pipelines for AI

Course 6 of the forward deployed AI engineer track, in [Icode Workshop](https://github.com/IcodeNet/Icode-workshop). It follows the shape of the worked examples in [AGENTS.md](../AGENTS.md#plan-a-course-from-these-examples) and the plans of course 1, [Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python/blob/main/docs/course-plan.md), and course 5, [Eval gates and production monitoring](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/docs/course-plan.md). Modules 0 to 7 are written; Module 8, the capstone, is described below.

**What we set out to build, and why.** The capstone builds the first version of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor), project 6 in iCode's logistics portfolio. Shippers and freight forwarders lose part of their freight spend to billing errors (wrong weight tiers, charges billed twice, old fuel surcharges, fees nobody agreed), because nobody can check thousands of invoice lines by hand against rate cards and delivery records. The auditor checks every line, works out the exact overcharge, and gives a person the evidence to approve or dispute it. A learner who finishes the course can show an employer or a customer a working pipeline that joins messy batch files and a stream of events into numbers a finance team trusts, with every number traced to its source.

Every example follows acme-logistics, an invented freight company with depots in the English Midlands, its invented carriers (Acme Haulage, Acme Northern Freight, Acme Euro Transport) and its invented customers. Every company, invoice, consignment, price, rate, person and postcode is made up.

## Problem

A customer wants AI on its data: "read our carrier invoices and tell us which charges are wrong". The data is not ready for that, and nobody says so. Each carrier sends invoices in its own file layout; one sends a file twice; references to the same shipment are typed three ways; some amounts are in euros and some weights in tonnes; the delivery events that prove a driver waited arrive days late from handsets with no signal; and drivers' names and phone numbers sit in free-text notes. A model put on top of that reads the wrong rows, joins the wrong shipments and adds pounds to euros, and its answers look as confident as when the data is right. The work that decides whether the AI is right happens before any AI step.

## Goal

Move a customer's data from its sources into an AI system the way production teams do, in Python: land each file once and read it with an explicit schema; hold every source to a data contract; keep money exact with its currency and weights with their units; remove copies and join on keys that are written in many ways without multiplying money; do the same work in SQL, dbt and PySpark when the customer's platform asks for it; consume a stream of events that arrive late and out of order; record where every number came from; stop the load when a quality check fails; reconcile the totals and report every difference to finance; and keep personal data out of the AI step. Every test runs offline on invented files and recorded events, at no cost. The capstone is the first version of the freight invoice and rate-card auditor.

## Main terms

| Term | The question it answers |
|---|---|
| Batch and stream | Does the data come as files at intervals, or as a flow of events that never ends? |
| Data contract | What does a source promise: its fields and their kinds, its key, its units, how late it may be, and who answers for it? |
| Schema and schema drift | What shape does the data have, and what happens when a source changes it without saying so? |
| Key and deduplication | Which fields identify one row, and how do we keep one copy when a row arrives twice? |
| Join on messy keys | How do we match rows from two sources when each writes the shared reference its own way? |
| Money and units | How do we add and compare amounts and weights exactly, without mixing currencies or units? |
| Event time and processing time | When did it happen, and when did it reach us? |
| Late and out-of-order events | What do we do with an event that arrives after we have reported on its period, or before an earlier one? |
| Watermark | How long do we wait for late events before we report a period, and what counts as late after that? |
| Lineage | Which file, row, contract version and rule produced this number? |
| Data quality check | Which rule, run on every load, tells us the data is complete, valid and fresh, and what happens when it fails? |
| Reconciliation | Do the totals agree at every stage, and where exactly do two sources disagree? |
| Personal data (PII) | Which fields name or identify a person, and what may the pipeline keep, show or send to a model? |

How they differ: a contract is the promise, a schema is its shape, a quality check is the test of the promise on each load; deduplication works within one source, a join across two; event time belongs to the world, processing time to the pipeline, and a late event is one whose two times are too far apart; lineage says where a number came from, reconciliation says whether the numbers agree; personal data is a kind of field that every other step must treat with care.

## Before

Course 1 of the track, or the same skills, is the only prerequisite. The capstone also uses course 5's quality gate and course 2's structured output for its one model step; both are linked where they are used, and neither is needed before Module 8. This course links them step by step instead of teaching them again:

| From | Used here for |
|---|---|
| Course 1, [2.1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/20/README.md) and [2.2](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/22/README.md): Pydantic models and safe errors | Every contract, row and finding is a Pydantic model; rejected rows carry safe reasons |
| Course 1, [3.1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/30/README.md) and [3.3](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/34/README.md): parametrised and property-based tests | Rounding and normalisation rules tested over many cases |
| Course 1, [4.5](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/48/README.md): safe to repeat with an idempotency key | Landing a file once, and a consumer that processes an event once |
| Course 1, [6.1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/60/README.md) and [6.7](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/66/README.md): SQLAlchemy 2 and a day in the hotel's time zone | Module 4's tables; Module 5's periods in UK time |
| Course 2, Module 2: structured output | The capstone reads invoices that arrive as text, with a model played by recorded replies |
| Course 4, [Retrieval in the enterprise](https://github.com/IcodeNet/icode-course-fde-retrieval/blob/main/docs/course-plan.md), Module 4: content hashes and freshness per source | The same ideas for documents; linked from steps 1.1 and 6.3 |
| Course 5, [1.3](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/14/README.md) and [1.4](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/16/README.md): redaction with consistent placeholders, a canonical content hash | Step 7.3's personal data; step 1.1's file hash |
| Course 5, the AI quality gate | The capstone's overcharge findings are gated with course 5's harness |

## How it runs: £0, offline by default

- **Every test reads invented files.** Invoices as CSV, rate cards and checks as JSON, events as JSON Lines, all beside `main.py`. No test reads the network.
- **Polars, DuckDB, dbt and PySpark run in the process or on the learner's computer.** No warehouse account is needed. DuckDB is a SQL database that runs inside the Python program, with no server; dbt (a tool that builds a folder of SQL queries into tested tables, in the right order) runs on it through `dbt-duckdb`; PySpark is Python for Apache Spark, which spreads table work over many machines, run here in local mode on one; it needs Java 17 or later, which the dev container includes; without it, step 4.5's first test fails with how to install Java, its other tests are skipped, and every other step works. dbt runs with no network: its usage statistics are switched off in the project and with `DO_NOT_TRACK=1`, it uses no packages, and its profile is in the step's folder, not the home folder.
- **Kafka (a system that carries streams of events between programs) is played in tests.** A consumer is written against a small interface, and tests give it an in-memory fake that delivers records, offsets and crashes on cue. Running the same consumer against Redpanda (a Kafka-compatible broker, the program that carries the events, that runs in one container) on the learner's own computer is optional, and no test needs it.
- **The capstone's model step is played by recorded replies,** through `httpx2.MockTransport`, as course 2 teaches. A real model is optional: free with Ollama (`npm run local-model`, llama3.2), or with a paid key in a step marked `paid-optional`.
- **CI never calls a provider, a broker or a warehouse.**

## Lessons

Folder IDs follow the track's rule: Module M owns `M0`–`M9`, recap at `M9`; learners see M.N. Every step has a failing starter (`Not implemented: <name>`), the same `test_main.py` in `problem/` and `solution/`, and planted bugs in `tests/test_planted_bugs.py`. The libraries named are the ones a module adds; versions are pinned when the module is written.

### Module 0 · Start here (written)

| Step | ID | Title | The learner builds | Planted bugs the tests catch |
|---|---|---|---|---|
| 0.1 | `01` | Start here: the goal, the terms and the path | The three opening paragraphs, the main terms and the track; `contract_problems`, which says what stops each source's contract from being a promise a test can check, and `key_problems`, which checks the promised key on a sample of rows | An owner of only spaces accepted; a key field that is not a field missed; any weight unit accepted, "tonnes" included; a lateness limit of 0 accepted; key values compared with their spaces; a row with a missing key field counted as a copy; only two of three rows that share a key reported; the shared key printed as its first row wrote it; key fields reported in alphabetical order |
| 0.2 | `02` | An invoice check that is not evidence yet | The problem in one exercise: a spreadsheet's "every line is within the rate card" checked against its files. `repeated_lines` (lines sent again in a second file), `unmatched_lines` (references that match no shipment, after normalising both sides) and `late_events` (events from the period that reached us after the check ran); a given `audit` adds amounts in euros added to pounds | Copies found by the whole row, so a re-sent line written differently is missed; carriers left out of the key; the first line counted as a copy; references compared without normalising on either side; late events found by the time received alone; an event received exactly at the cutoff counted as on time; an event that happened exactly at the cutoff counted in the period; invoice numbers compared without their case; only copies from another file counted; two lines with one unmatched reference reported once |
| 0.3 | `09` | Recap: what we learned | | |

### Module 1 · Ingestion, schemas and contracts (written)

Written: [step 1.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/10/README.md), [step 1.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/12/README.md), [step 1.3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/14/README.md), [step 1.4](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/16/README.md) and [the recap, step 1.5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/19/README.md).

Step 0.1 writes the contracts down; step 0.2 shows a file landed twice and rows read without checking them. This module lands every file once and reads it against its contract.

| Step | ID | Title | Goal | Libraries | Planted bugs |
|---|---|---|---|---|---|
| 1.1 | `10` | Land each file once | A landing area with a manifest: each file's SHA-256 content hash, size, source, arrival time and version, with the bytes stored once under their hash; the same bytes landed twice are one file, the same name with new bytes is a new version, and the file to read is the highest version of each name | (none: `hashlib`) | A file known by its name, so a corrected file is ignored; the hash taken after the CSV is parsed; line endings normalised before hashing; a copy under another name landed again; every version numbered 1; the first or the last entry read instead of the highest version; the manifest appended to in place, so a crash can leave half a line |
| 1.2 | `12` | Read with an explicit schema | Every column read as text in Polars and pandas, then cast by the contract with every failure kept with its reason; why type inference turns invoice number `0007012` into `7012` and accepts `1.5e3` as a weight, and why pandas reads the service code `NA` as missing | polars, pandas | Inference left on in Polars or pandas, so leading zeros vanish; pandas reading `NA` as missing; a failed cast becomes a null with no reason; an empty value counted as a failure; a row with a failure dropped; a value stripped of its spaces before the cast; a quoted empty field (`""`) read as text in Polars; pandas skipping a blank line, so the row numbers differ; an amount too large for its column accepted |
| 1.3 | `14` | The contract as code | Step 0.1's contract turned into rules on each row (required, kind, agreed values, key); rows that fail go to a quarantine table with the rule, the column, the value and the file, and the load reports rows read, accepted and quarantined | polars, pydantic | A rejected row dropped with no record; the counts not adding up to the file's rows; an empty optional field reported; a value that does not fit its kind also checked against its list; a quarantined first row giving up its key; a row with an empty key field checked for its key; accepted rows kept as text; a quoted empty field read as text, so the required rule misses it; keys compared as written, so a key with a space at one end is a new key |
| 1.4 | `16` | Schema drift | A new, missing or renamed column found from the header before the load; a contract version that maps the new layout, agreed with the source's owner, with the dates it is in force; each file read with the version in force when it landed; the load refused, with what changed, for a layout no version describes | polars | A renamed column read as a new, empty one; a new version applied to files landed before it; an old version applied after it ends; the version in force used whatever the layout; a new column ignored; the earlier of two fitting versions chosen; column names compared without their case; a landing time with an offset labelled UTC without converting it |
| 1.5 | `19` | Recap: what we learned | | | |

### Module 2 · Money and units (written)

Written: [step 2.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/20/README.md), [step 2.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/22/README.md), [step 2.3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/24/README.md), [step 2.4](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/26/README.md), [step 2.5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/28/README.md) and [the recap, step 2.6](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/29/README.md).

Module 1 gives typed rows; step 0.2 shows euros added to pounds. This module makes every amount and weight exact, and turns the rate card into data.

| Step | ID | Title | Goal | Libraries | Planted bugs |
|---|---|---|---|---|---|
| 2.1 | `20` | Money in minor units, with its currency | Amounts as whole pence or cents with their currency, read with `Decimal`; where rounding happens (per line or per invoice) and which rule (half up, or half to even); VAT on a line | (none: `decimal`) | An amount read as a float, so £4.35 becomes 434 pence; a total rounded per line when the rate card rounds per invoice, and per invoice when it rounds per line; pounds added to euros; half up and half even swapped; an amount with three decimal places accepted; the exact lines added as floats before the total is rounded |
| 2.2 | `22` | Exchange rates on the right date | An invented table of daily rates; each line converted at the rate of its invoice date, never today's, with the rate's date kept beside the result | (none) | Today's rate used; a weekend date with no rate filled from the next day instead of the last; a rate weeks old used as if the rates were complete; the invoice date kept instead of the rate's own date; the pounds rounded half even; an amount already in pounds converted |
| 2.3 | `24` | Weights and chargeable weight | Kilograms and tonnes to one unit; volumetric weight from a pallet's dimensions and the carrier's divisor; the chargeable weight as the larger of the two | (none) | Tonnes read as kilograms; the divisor applied to centimetres as if they were metres; only one pallet counted; the smaller weight charged; the chargeable weight rounded down; `KG` accepted as a unit; a weight of zero or below accepted |
| 2.4 | `26` | The rate card as data | A versioned rate card: weight tiers with clear bounds, a fuel surcharge that changes by date, and the list of agreed extra fees; a check that the tiers leave no gap and do not overlap | pydantic | A weight exactly on a tier's bound priced in the wrong tier; a surcharge taken from the wrong week; a gap or an overlap between tiers missed; the tiers sorted before they are checked; a closed last tier accepted |
| 2.5 | `28` | The agreed price of a line | The price the rate card gives for one line, explained step by step, and the difference from what the carrier billed | (none) | A fee that is not on the card priced at what was billed instead of at zero; the fuel surcharge rounded down; a fee's quantity ignored; the difference taken as agreed minus billed; an undercharge not reported; a fee matched without its case; a line in another currency priced against the card; a card whose tiers overlap still pricing lines; a delivery's quantity other than 1 accepted |
| 2.6 | `29` | Recap: what we learned | | | |

### Module 3 · Deduplication and joins on messy keys (written)

Written: [step 3.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/30/README.md), [step 3.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/32/README.md), [step 3.3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/34/README.md), [step 3.4](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/36/README.md) and [the recap, step 3.5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/39/README.md).

Module 2 prices a line once it is matched. Step 0.2's first two findings are still open: lines sent twice, and references that match nothing.

| Step | ID | Title | Goal | Libraries | Planted bugs |
|---|---|---|---|---|---|
| 3.1 | `30` | Copies and corrections | Copies removed by key and content (the amount as exact pence, with its currency); a corrected line that replaces an earlier one by a written rule (a later version of the same file); every other disagreement held for a person; credit notes kept as their own lines, never as deletions; totals per currency | polars | The latest file wins over a correction; a credit note dropped as a copy, because copies are found by consignment and charge; the amount compared as written, so 1204.50 is not a copy of 1,204.50; the currency left out of the content; the last copy kept and the first marked; a disagreement settled by keeping the first row; a correction accepted from any file with a higher version; pounds and euros added together; the content without the charge and the reference, so another line with the same amount is dropped; a later version that goes back to an earlier amount treated as a copy; the corrections of a held line still reported; the copies of a held row held too |
| 3.2 | `32` | Keys written many ways | Normalising consignment references, postcodes and carrier names with rules tested on every variant seen; a normalised key kept beside the original, never instead of it; no key for a value that does not fit | (none: `re`) | A rule that also changes a reference with a typing mistake (a letter O) into a real one; the normalised reference written over the original; every character that is not a letter or digit removed, not only separators; digits matched with `\d`, so digits from another script pass; a reference of any length accepted; a postcode's space not put back; a carrier taken from the start of its name; a carrier name compared with its case; a legal-form word removed anywhere in the name |
| 3.3 | `34` | Joins that do not multiply money | Checking how many rows can match on each side before a join (one to one, many to one); an anti-join that keeps unmatched lines; rows and totals compared before and after; the lines' order kept | polars | A many-to-many join that counts a charge twice; unmatched lines dropped, as an inner join drops them; missing keys counted as a repeated key; the totals not checked after the join; only the lines' side counted for the relationship; the matched lines sorted by key instead of kept in order |
| 3.4 | `36` | Near matches, with a person to decide | Similarity scores for references that nearly match (a letter O for a zero); a threshold; matches above a money limit (one per currency) always sent to a person; ties never settled by order; the review queue as a table | rapidfuzz | A near match accepted automatically on a large charge; two candidates with the same score settled by order; tied candidates left in the order given; a line exactly at the limit matched automatically; a large credit matched automatically; the money limit checked before a tie; references that clean to the same text scored once, so their order decides; the money limit applied to lines in pounds only; a reference scoring exactly the threshold left out; an empty reference scored, so it matches an empty one at 100 |
| 3.5 | `39` | Recap: what we learned | | | |

### Module 4 · SQL, dbt and PySpark (written)

Written: [step 4.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/40/README.md), [step 4.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/42/README.md), [step 4.3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/44/README.md), [step 4.4](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/46/README.md), [step 4.5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/48/README.md) and [the recap, step 4.6](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/49/README.md).

Modules 1 to 3 work in Python with Polars. A customer's data team often works in SQL, with dbt, or on Spark. This module does the same work there, and says when each is the right tool.

| Step | ID | Title | Goal | Libraries | Planted bugs |
|---|---|---|---|---|---|
| 4.1 | `40` | SQL over the files with DuckDB, and Parquet | The landed files queried in SQL in the process, with the same answers as Polars, checked by tests; each landed CSV written once as Parquet, a columnar file (each column stored together, with its type), every column as text, named by its fingerprint; why it is smaller and faster to scan on large files, and not on a file of seven rows | duckdb | `NULL` compared with `=`, so unmatched lines vanish; `NOT IN`, so the line whose key is `NULL` is lost; the CSV written to Parquet with guessed types, so references become numbers and `1.5e3` becomes 1500.0; the Parquet file written again every time; the Parquet file written straight under its final name, so a crash leaves a part-written file there; the file moved with `shutil.move`, which copies it under the final name when the rename fails; the unmatched lines with no `ORDER BY`; a path put into the SQL with its apostrophe as it is; the matched lines added up across currencies; every amount cast, so a third decimal place is rounded; the amount checked after its commas are removed, so `4,35` is read as 435.00 |
| 4.2 | `42` | Window functions: one row per key | `ROW_NUMBER` over a key, ordered by a written rule, to keep the right version of each row: the shipments file built from the transport system's updates, the same in either load order, and the ties that time alone cannot settle | duckdb | An order with ties, so the kept row changes from run to run; the earliest update kept; the largest of each column kept with `GROUP BY` and `max()`; an update with no time sorted first; `NULLS LAST` left out, which the given table's PostgreSQL null order catches; a tie on any earlier time reported |
| 4.3 | `44` | Models in dbt: staging, then marts | A dbt project on DuckDB: a staging model per source (the lines, the shipment updates and the rate card's weight tiers) that types each column once, the shipments built from their updates, and a mart of every line, matched or not, priced by its weight tier; the mart reads only models, so a fix in staging reaches it, and `ref` builds the order; dbt runs as its own program with its profile in the step's folder and no network | dbt-core, dbt-duckdb | A mart that reads a source directly, so a staging fix does not reach it; an inner join that drops the unmatched lines; a weight exactly on a tier's bound priced in the tier above; the last tier, with no upper bound, never matched; the difference taken as agreed minus billed; a line in euros priced against a card in pounds; the earliest update of each consignment kept; the largest of each column kept with `max()`; `nulls last` left out, which the profile's PostgreSQL null order catches; an amount with a third decimal place rounded instead of refused; the amount checked after its commas are removed, so `4,35` becomes 43,500 pence |
| 4.4 | `46` | Tests and contracts in dbt | `unique` and `not_null` on each line's key and `accepted_values` on its currency, which stop the build before the mart; a `relationships` test from the lines to the shipments, and `not_null` on the key, as warnings that name every unmatched line and keep the rows for a person; `unique` on the shipments; an enforced model contract that refuses a column of the wrong type or one it does not name; ends with a reading on dbt on a cloud warehouse | dbt-core, dbt-duckdb | A relationship test that points at the lines' own key instead of the shipments', so unmatched lines pass; a relationship test on the reference as typed, so lines that match are reported; no `not_null` on the key, so the line with no key passes; the relationship as an error, so one unmatched line stops the mart; no `unique` on the line's key, so a line sent twice reaches the mart; no `unique` on the shipments; the contract not enforced; the carrier left out of the line's key, so two carriers' INV-7001 line 1 stop the mart; the key built from the line number as text, so ` 1` slips past `unique`; the key's parts joined with a bare `/`, so `Acme/North` + `INV-1` and `Acme` + `North/INV-1` share a key; a part of only spaces kept as empty text, so it passes `not_null`; the amount checked after its commas are removed |
| 4.5 | `48` | The same job in PySpark, and when you need it | The pricing job in PySpark in local mode, with every row the same as DuckDB's; joins that move rows between partitions, as on a cluster; the latest update by a window with a written order, never by row order; rows sorted before they are collected; when a customer needs Spark, and why this one does not yet. PySpark runs on Java 17 or later: CI runs every test (GitHub's Ubuntu runners have Java 17), the dev container adds Java 21, and without Java 17 or later (checked with `java -version`, through `JAVA_HOME` when it is set) the first test fails with a message that says how to install it and the others are skipped; `npm test` then checks the step for that message instead | pyspark | The latest update taken as the last row met (`F.last`), which relies on row order; the rows collected without an order; the largest of each column kept with `F.max`; the rows collected without an order, or ordered without the carrier; an inner join that drops the unmatched lines; a weight exactly on a tier's bound priced in the tier above; the amount checked after its commas are removed, so `4,35` becomes 435.00 |
| 4.6 | `49` | Recap: what we learned | | | |

**A reading, at no cost: dbt on a cloud warehouse.** Most customers run dbt on a cloud warehouse such as Snowflake, BigQuery or Databricks, not on DuckDB. Step 4.4 ends with a reading, with no account and no step to run: what changes when the same project moves there (the adapter and its connection profile, the SQL dialect, how tables are built and paid for) and what stays the same (the models, `ref`, tests and contracts), from [dbt's list of supported data platforms](https://docs.getdbt.com/docs/supported-data-platforms).

### Module 5 · Streams: late and out-of-order events (written)

Written: [step 5.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/50/README.md), [step 5.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/52/README.md), [step 5.3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/54/README.md), [step 5.4](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/56/README.md), [step 5.5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/58/README.md) and [the recap, step 5.6](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/59/README.md).

The batch files are trusted now. Step 0.2's last finding is still open: delivery events that reached us after the check ran. Detention charges (a fee for a driver kept waiting) can only be checked against those events. Every step reads the same 16 invented events (step 0.2's eight, with a postcode each, and eight more), and step 5.1 reads them as a topic of 17 messages, in the order received, with EV-003 sent twice.

| Step | ID | Title | Goal | Libraries | Planted bugs |
|---|---|---|---|---|---|
| 5.1 | `50` | A consumer you can restart | A Kafka consumer of delivery events into SQLite: each event stored and the database committed before its offset is committed (`commit(message=..., asynchronous=False)`), so a crash repeats events rather than losing them; a store keyed by `event_id` with `ON CONFLICT DO NOTHING`, so each event is kept once; `enable.auto.commit` off and `auto.offset.reset` at `earliest`; a message with an error stops the consumer; tested with an in-memory fake broker that returns confluent-kafka's own `Message` and crashes before or after a commit; Redpanda on the learner's computer, optional | confluent-kafka | Offsets committed before the store, so a crash loses events; no primary key, so a repeated event is stored twice; `INSERT OR REPLACE`, so a repeat replaces the first row; the row never committed to the database; a message's error not checked; a commit that does not wait (`asynchronous=True`), which the fake refuses |
| 5.2 | `52` | Event time and processing time | Each event placed in its UK month by when it happened, not by when it arrived; a month's UTC bounds in British Summer Time and in GMT (October 2026 runs from 23:00 UTC on 30 September to midnight UTC on 1 November); a time with no offset refused | tzdata (`zoneinfo`) | Events grouped by the time received; the month taken in UTC; a month starting and ending at midnight UTC in British Summer Time; a time with no offset read in the computer's time zone; a month's events listed by the time received; events at the same moment left in the order given |
| 5.3 | `54` | Out of order: watermarks | A watermark from version 2 of the events contract's lateness limit (72 hours): `now` minus the limit; a month is closed when its end is at or before it, and holds the events received by then; events received after it closed are late, kept apart; events in any order give the same result | (none) | A period closed on the newest event's time, before the lateness limit has passed; the limit written in the code; a month whose end is exactly at the watermark kept open; events not received yet counted; an event judged late by its month's end, not its close; a late event added to its closed month; closed months left in the order their events came |
| 5.4 | `56` | Late events: corrections, not silence | Every version of a month's report kept, frozen; a late event adds the next version, with its counts, what changed and why; an event already in the latest version, or a second copy, changes nothing; an event for a month never reported is refused | pydantic | A late event dropped; the earlier version replaced; a late event already in the report counted again; a correction that does not say what changed; the last version read taken as the latest; a late event for a month never reported accepted; the new version's ids not sorted; late events listed by id, not in the order they arrived |
| 5.5 | `58` | Detention from events, joined to invoices | Each visit from an arrival and the next departure at the same consignment and postcode, by event time (Polars' `shift` over a written order); the free time per visit from the detention terms that go with step 2.5's rate card; each detention line backed, not backed, or waiting for evidence while its month is open, with its reason | polars | A departure matched to the first arrival of the day, so two visits become one; a departure at another address ending a visit; events paired in the order read; "waiting for evidence" reported as "not backed"; the free time subtracted once per line; a line backed only above its billed minutes; a line in another currency checked as pounds; billed minutes worked out with floats; the amount divided before it is multiplied by 60, so £70.10 bills 70.0999… minutes |
| 5.6 | `59` | Recap: what we learned | | | |

### Module 6 · Lineage and data quality (written)

Written: [step 6.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/60/README.md), [step 6.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/62/README.md), [step 6.3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/64/README.md), [step 6.4](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/66/README.md) and [the recap, step 6.5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/69/README.md).

Modules 1 to 5 produce priced, matched and backed lines. Finance asks "where did this number come from?", and nothing yet stops a bad load from reaching them. Step 6.1 traces step 0.2's £100.00 difference on INV-7002 line 1; steps 6.2 and 6.4 read the same recorded loads.

| Step | ID | Title | Goal | Libraries | Planted bugs |
|---|---|---|---|---|---|
| 6.1 | `60` | Lineage on every number | Lineage columns (file, row, contract version) added as each file is read, named for their side so that a join keeps both; each priced line carries the version of the rule that priced it; any priced line traced back in one call | polars | Lineage lost in a join; the rule version of the first run kept after the rule changes; rows numbered from 0; a line that was not priced traced to another line's lineage; a line priced twice traced as if once |
| 6.2 | `62` | Quality checks as code | Completeness, validity, uniqueness and range checks, as data, with a severity (warn or stop) and an owner, run on whole loads and tested on four recorded loads (one passes, one warns, one stops, one is empty) | pydantic | A check that passes on an empty table; a "stop" check reported as a warning; a share of exactly one in a hundred passed; a value of only spaces counted as present; values compared without their case; values stripped of their spaces, so `GBP ` passes; completeness that looks at the first column only; only the second row of a repeated key listed; a value that is not an amount let through |
| 6.3 | `64` | Freshness and volume per source | Each source's newest load, by when it landed, against its contract's `fresh_within_hours` and `min_rows`; late, thin and missing alerts for the source's owner | (none) | A source that sends nothing raises no alert; the newest load taken as the last one logged; the rows of every load added together; a load exactly at the limit called late; another source's loads counted |
| 6.4 | `66` | A quality gate before any AI step | Step 6.2's checks run on each load as it lands, with a record of its outcome and reasons; a load passes unless a stop check failed; the AI step reads the newest passed load, named by version, and nothing when none has passed | pydantic | The AI step reads the newest load instead of the newest passed load; a load that only warns stopped; the newest found by the order of the records; no passed load handed over as an empty input |
| 6.5 | `69` | Recap: what we learned | | | |

### Module 7 · Reconciliation and personal data (written)

Written: [step 7.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/70/README.md), [step 7.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/72/README.md), [step 7.3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/74/README.md), [step 7.4](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/76/README.md) and [the recap, step 7.5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/79/README.md).

The data is traced and checked. Finance needs one report it can act on, and the AI step must never see more about people than it needs. Steps 7.1 and 7.2 read step 6.1's 11 October lines; step 7.3 reads five delivery notes for the same consignments; step 7.4 reads the lines, five of Module 5's events, step 7.3's notes and what step 7.3 gave the AI step.

| Step | ID | Title | Goal | Libraries | Planted bugs |
|---|---|---|---|---|---|
| 7.1 | `70` | Control totals | The sum of each invoice's lines, its header total and the remittance (paid, and deducted with a reason) compared per carrier, invoice and currency, from all three sources; a missing total is `None`, never 0; every difference written as a sentence, to the penny; the month ties out only when every control ties, because October's pounds net to nothing while two headers are £10.00 out | (none) | The month tied out on the sum of its differences, so an overcharge hides an undercharge; every line counted as pounds; a missing header compared as zero; only the invoices in the lines checked; a deduction counted as paid; a header above its lines called less; a control that ties when the header equals the lines, whatever was paid; a payment with no header and no lines described as both; money held back with no reason, or a reason of only spaces, that ties |
| 7.2 | `72` | The reconciliation report for finance | Per carrier, month and currency: every line in exactly one of five groups (agreed, overcharged, undercharged, unmatched, waiting for evidence), each explained from its lineage; every group shown, empty ones too; overcharges and undercharges with their own totals; the report ties only when its groups add up to step 7.1's control total | pydantic | A line that was not priced also counted as unmatched (a line in two groups); overcharges and undercharges swapped; a report that ties whatever its control total; a report with no control total that ties; an empty group left out; a line waiting for evidence reported as unmatched; lines of another currency in the same report; the row in the explanation counted from 0; an undercharge written with a minus sign |
| 7.3 | `74` | Personal data in a freight pipeline | Drivers' and recipients' names and phone numbers in delivery notes: which fields are personal data, minimisation (the AI step gets no phone or recipient field), a pseudonym for each driver from HMAC-SHA256 under a key kept apart from the data, and redaction of every known name (full names before single words, in one pass) and every UK mobile number in its usual forms before any AI step, following the UK GDPR's data protection principles as the Information Commissioner's Office (ICO, the UK regulator) explains them; course 5's step 1.3 is linked for redaction with consistent placeholders | (none: `hmac`) | An unkeyed hash, which anyone can reverse by hashing known names; a name left in a note when only one word of it is written; names matched with their case; a name hashed as written, so "Aisha  Patel" is another person; the recipient left in the note; a name matched inside another word; phone numbers left in the note; a first name matched before a full name another person shares, so Tom Smith gets Tom Reed's pseudonym; a placeholder already written read again as a name; a mobile number written with hyphens left in the note |
| 7.4 | `76` | Keeping and deleting | A written retention schedule (a rule and a reason per table; invoice lines kept 6 years, as GOV.UK says for VAT records); keeping counted in calendar months, on the month's last day when it is shorter; rows due on any day; a person's data erased on request by name or pseudonym, deleted or anonymised as the schedule says, into new tables with a list of every change, and every total finance has seen unchanged | (none) | A month counted as 30 days; a row kept on the day its keeping ends; deletion that changes a reported total (events deleted instead of anonymised); a table with no rule kept for ever; a person found by name only, so a pseudonym in a redacted note is missed; a name compared as written; the tables given changed in place; every field searched, not only the personal ones; the last day of a shorter month not used |
| 7.5 | `79` | Recap: what we learned | | | |

### Module 8 · Capstone (advanced): the freight invoice and rate-card auditor

The first version of **Logistics 6, the freight invoice and rate-card auditor**, from iCode's logistics portfolio, in [icode-logistics-invoice-auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor): a deterministic reconciliation pipeline with one AI step, for acme-logistics and three carriers.

| Step | ID | Title | Goal | Planted bugs |
|---|---|---|---|---|
| 8.1 | `80` | The brief, the contracts and the success criteria | The customer's brief, a contract per source, and success criteria written as evals in course 5's form: zero approved out-of-contract fees, every overcharge found to the penny | A criterion with no owner accepted |
| 8.2 | `81` | Three carriers and the event stream | Landing, contracts, drift and quarantine for three carriers' layouts, and the events consumer (Modules 1 and 5) | A carrier's new layout loaded under the old contract |
| 8.3 | `82` | Invoices that arrive as text | One carrier sends invoices as text: a model extracts the lines as structured output, played by recorded replies (course 2), and every extracted line passes the same contract as a CSV line | An extracted line trusted without the contract's checks |
| 8.4 | `83` | Prices and matches | The rate card, money, units, copies and joins (Modules 2 and 3), run as one job, in Polars and as dbt models | A join that multiplies a detention charge |
| 8.5 | `84` | Every difference, to the penny | Overcharges with their evidence, split weights, rounding at the card's rule, detention backed by events, and no out-of-contract fee ever approved | An unagreed fee approved because it matches last month's bill |
| 8.6 | `85` | Lineage, the quality gate and the report | Lineage, checks and the reconciliation report (Modules 6 and 7) | A report built from a load that failed its gate |
| 8.7 | `86` | A dispute for a person to approve | A dispute email drafted by a model from the findings, played by recorded replies, with personal data redacted, sent only after a person approves it | A draft that names a driver |
| 8.8 | `87` | Gated, and handed over | The auditor's findings scored on every change by course 5's quality gate, on a golden set of invoices with hidden overcharges, and a handover note | A golden case whose expected overcharge is computed by the code under test |
| 8.9 | `89` | Recap: what we learned | | |

## What's new here

Every lesson, with the existing lesson it builds on, or "new". Each "builds on" lesson is linked from the step and not taught again.

| Step | Builds on | What is new here |
|---|---|---|
| 0.1 Start here | Course 1 and 5 step 0.1 (shape of the opening) | New: the data contract and its parts; a key checked on rows |
| 0.2 An invoice check that is not evidence yet | Course 5 step 0.2 (a number that is not evidence) | New: copies, messy references, mixed currencies and late events in one audit |
| 1.1 Land each file once | Course 1 4.5 (idempotency keys); course 5 1.4 (content hash); course 4 Module 4 (content hashes for documents) | New: a landing manifest for files |
| 1.2 Read with an explicit schema | Course 1 2.1 (Pydantic types) | New: type inference in pandas and Polars, and how to switch it off |
| 1.3 The contract as code | Step 0.1; course 1 2.2 (safe errors) | New: a quarantine table with reasons |
| 1.4 Schema drift | Step 1.3 | New |
| 2.1 Money in minor units | Course 5 0.1 (exact arithmetic with `Fraction`) | New: `Decimal`, rounding rules and where rounding happens |
| 2.2 Exchange rates on the right date | | New |
| 2.3 Weights and chargeable weight | | New |
| 2.4 The rate card as data | Course 1 2.1 (Pydantic models) | New: tiers checked for gaps and overlaps |
| 2.5 The agreed price of a line | Steps 2.1 to 2.4 | New |
| 3.1 Copies and corrections | Step 0.2; course 5 1.3 (a duplicate key) | New: corrections and credit notes |
| 3.2 Keys written many ways | Course 5 1.1 (normalising a postcode) | New: references and carrier names, original kept |
| 3.3 Joins that do not multiply money | | New |
| 3.4 Near matches, with a person to decide | | New |
| 4.1 SQL over the files with DuckDB, and Parquet | Course 1 6.1 (SQL through SQLAlchemy) | New: DuckDB on files; columnar files |
| 4.2 Window functions | | New |
| 4.3 Models in dbt | | New |
| 4.4 Tests and contracts in dbt | Step 1.3 | New: the same contract in dbt |
| 4.5 The same job in PySpark | | New |
| 5.1 A consumer you can restart | Course 1 4.5 (safe to repeat); course 4 Module 4 (a queue in PostgreSQL) | New: Kafka offsets and at-least-once delivery |
| 5.2 Event time and processing time | Course 1 6.7 (a day in the hotel's time zone) | New: periods by event time |
| 5.3 Out of order: watermarks | Step 0.1 (the lateness limit) | New |
| 5.4 Late events: corrections | | New |
| 5.5 Detention from events | Steps 2.4 and 3.3 | New |
| 6.1 Lineage on every number | | New |
| 6.2 Quality checks as code | Step 1.3 | New: severities, owners and recorded loads |
| 6.3 Freshness and volume per source | Course 4 Module 4 (freshness per source) | New: volume as well as lateness |
| 6.4 A quality gate before any AI step | Course 5 Module 3 (a gate in CI) | New: a gate on data, before the model |
| 7.1 Control totals | | New |
| 7.2 The reconciliation report | Step 6.1 | New |
| 7.3 Personal data in a freight pipeline | Course 5 1.3 (redaction with placeholders) | New: keyed pseudonyms and minimisation |
| 7.4 Keeping and deleting | | New |
| 8.1 The brief, the contracts and the success criteria | Course 5 Module 7 (the eval spec) | New: applied to the capstone |
| 8.2 Three carriers and the event stream | Modules 1 and 5 | New: applied to the capstone |
| 8.3 Invoices that arrive as text | Course 2 Module 2 (structured output) | New: extracted lines held to the same contract |
| 8.4 Prices and matches | Modules 2 to 4 | New: applied to the capstone |
| 8.5 Every difference, to the penny | Module 2 | New: no false approvals, tested on hidden overcharges |
| 8.6 Lineage, the quality gate and the report | Modules 6 and 7 | New: applied to the capstone |
| 8.7 A dispute for a person to approve | Course 2 (recorded replies); course 3 (human approval) | New: a draft with personal data redacted |
| 8.8 Gated, and handed over | Course 5 Module 8 (the AI quality gate); course 1 6.8 (a handover note) | New: the auditor gated by course 5's harness |

## Ends with

The freight invoice and rate-card auditor, first version: three carriers' files and an event stream landed once and held to versioned contracts; money, currencies and weights exact; copies removed and messy references joined without multiplying money, in Polars and in dbt; detention charges backed by events that arrive late and out of order; lineage on every number; a quality gate before the one AI step; a reconciliation report finance can act on; personal data kept out of the model; and a golden set of invoices with hidden overcharges, gated by course 5's harness. The reviewed solution becomes the start of [icode-logistics-invoice-auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor).

## Next

- **Course 7, [Ship it in the customer's environment](https://github.com/IcodeNet/icode-course-fde-ship),** runs the pipeline where the customer runs things: containers, scheduled jobs, secrets for the broker and the warehouse, and data kept in the UK.
- **Course 8, [The field engagement](https://github.com/IcodeNet/icode-course-fde-capstone),** starts every engagement with the data: its discovery step profiles the customer's data the way Module 1 reads a source.
- **The Forward Deployed newsletter** can link Module 3 (joins on messy keys) and Module 6 (lineage and quality) once each is live and reviewed.

## Libraries

Pinned exactly in `pyproject.toml` when the module that uses them is written; each version is checked against PyPI then.

| Module | Adds |
|---|---|
| 0 | pydantic 2.14.4, packaging 26.4, pytest 9.2.0, uv 0.14.0, ruff 0.17.8, mypy 2.5.0 (course 5's pins) |
| 1 | polars 2.2.0, pandas 3.1.2, and pandas-stubs 3.1.2.261202 (pandas' type hints, so that `mypy --strict` checks code that uses pandas) |
| 2 | none |
| 3 | rapidfuzz 3.14.7 (the newest 3.x: dbt-core 1.12.8 needs metricflow, which needs rapidfuzz below 4) |
| 4 | duckdb 2.0.1, dbt-core 1.12.8, dbt-duckdb 1.12.0 and pyspark 4.3.0 (which needs Java 17 or later, not installed by `npm run setup`) |
| 5 | confluent-kafka 2.16.2 (the Python client for Kafka, with wheels for Windows, macOS and Linux, so no compiler is needed) and tzdata 2026.6 (the time zone database, which Python's `zoneinfo` documentation recommends where the system has none, as on Windows) |
| 6 and 7 | none |
| 8 | anthropic and httpx2, at course 2's pins |

## Facts checked for Module 5, and how

- confluent-kafka 2.16.2 is the newest release on PyPI (18 November 2026), with wheels for CPython 3.12 to 3.15 on Windows (x86-64), macOS and Linux, and no required dependency on Python 3.11 or later. Its `Message` can be built in memory, which the fake broker uses; `tests/test_library_behaviour.py` checks that and the two docstring sentences step 5.1 quotes.
- librdkafka's defaults (`enable.auto.commit` true, `auto.commit.interval.ms` 5000, `auto.offset.reset` largest) are read from its [CONFIGURATION.md at v2.16.0](https://github.com/confluentinc/librdkafka/blob/v2.16.0/CONFIGURATION.md), the version confluent-kafka 2.16.2 reports.
- Kafka's delivery semantics are quoted from [its design documentation](https://kafka.apache.org/42/design/design/), compared word for word with its source in the Apache Kafka repository.
- Redpanda: the single-broker set-up's commands (`docker compose up -d`, `docker compose down -v`), its external address `localhost:19092`, and that `--mode dev-container` sets `auto_create_topics_enabled: true`, from Redpanda's documentation. No test runs a broker, and step 5.1's `--broker` path was not run against one.
- The UK's clock changes in 2026 and 2027 (GOV.UK's rule, and the 2027 dates in its table) agree with the pinned time zone database, which a library test checks.
- Flink's definition of a watermark is quoted from its documentation's source on the `release-2.2` branch.

## Facts checked for Module 7, and how

- The ICO's guidance was read on its own pages on 29 December 2026: [what personal data is](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/personal-information-what-is-it/what-is-personal-data/what-is-personal-data/), [the data protection principles](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/) (and their [guide as a PDF](https://ico.org.uk/media/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles-0-0.pdf), for data minimisation), [pseudonymisation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/pseudonymisation/), [storage limitation](https://ico.org.uk/for-organisations/guide-to-the-general-data-protection-regulation-gdpr/principles/storage-limitation/) and [the right to erasure](https://ico.org.uk/for-organisations/guide-to-dp/guide-to-the-uk-gdpr/individual-rights/right-to-erasure). Steps 7.3 and 7.4 quote them word for word. The principles page says the guidance is under review after the Data (Use and Access) Act 2025, so both lessons say to read the pages again before a pipeline goes live, and that they are not legal advice.
- The ICO's pseudonymisation page does not name HMAC; it advises against hashing without additional data "(eg a salt, pepper or encryption key)". Step 7.3 says so, and calls a keyed hash one way to add that key.
- Six years for VAT records is GOV.UK's [keeping VAT records](https://www.gov.uk/charge-reclaim-record-vat/keeping-vat-records): "You must keep VAT (Value Added Tax) records for at least 6 years". Every other retention period in step 7.4 is an invented business choice, and the lesson says so.
- The phone numbers in step 7.3 are in the range Ofcom keeps [for drama](https://www.ofcom.org.uk/phones-and-broadband/phone-numbers/numbers-for-drama), 07700 900000 to 900999, which is never given to a real line.
- ico.org.uk and ofcom.org.uk answer the link checker in CI with HTTP 403, so both hosts are in `scripts/link-allowlist.json`, each with the day its links were opened by hand and a date to review it by.

## To check before the module that needs it is written

- That the exchange rates in step 2.2 are clearly invented and dated, and no lesson implies they are real.

## Departures from plans/fde-track.md

- **The AI step is small on purpose.** The Logistics 6 portfolio entry names a RAG extractor on Azure. Here the one extraction step reads text invoices with structured output on recorded replies (course 2), because the course's subject is what happens before any AI step. Azure is course 7's.
- **TypeScript and Vitest.** The portfolio names deterministic TypeScript rules and Vitest. The track is Python, so the rules are Python and the tests pytest.
- **Reuses: classic machine learning and text analysis.** The track's plan names the classic machine learning and text analysis course for data handling. This course does not depend on it, and teaches the data handling it needs; when that course's data-handling lessons exist, steps 1.2 and 3.2 link them.
- **No React front end.** The capstone produces the reconciliation report and the dispute drafts as files; a front end is out of scope for a Python course.
