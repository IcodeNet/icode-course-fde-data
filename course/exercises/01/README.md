# Start here: the goal, the terms and the path

## Concept

**The goal.** By the end of this course, you move a customer's data into an AI system the way production teams do, in Python, and you build the first version of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor), the sixth of iCode's logistics portfolio projects (the projects iCode builds for logistics and lists on [icode.net](https://icode.net)). Why it matters: shippers and freight forwarders lose part of their freight spend to billing errors (wrong weight tiers, charges billed twice, old fuel surcharges, fees nobody agreed), because nobody can check thousands of invoice lines by hand. The auditor checks every line against the rate card and the delivery records, works out the exact overcharge, and gives a person the evidence to approve or dispute it. On the way you land files once and read them against a data contract, keep money exact with its currency, remove copies and join on messy keys, do the same work in SQL, dbt and PySpark, consume a stream of late and out-of-order events, record where every number came from, stop a bad load with quality checks, reconcile the totals, and keep personal data out of the model. Afterwards you can show an employer or a customer a working, tested pipeline that turns messy batch files and a stream of events into numbers a finance team trusts.

**The problem behind the goal.** A customer asks for AI on its data: "read our carriers' invoices and tell us which charges are wrong". The model is the easy part. The hard part is the data under it: each carrier sends its own file layout, one sends the same file twice, the reference that links an invoice to a shipment is typed three ways, some amounts are in euros and some weights in tonnes, and the events that prove a driver waited arrive days late. A model given that data answers with the same confidence whether the rows are right or wrong. This course teaches the work that decides whether the AI is right, and it all happens before any AI step.

**Who it is for.** You write production Python: you have finished [Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python), course 1 of the track, or you already work the way it teaches (uv, ruff, mypy, Pydantic, pytest with fakes). The capstone gates its findings with [Eval gates and production monitoring](https://github.com/IcodeNet/icode-course-fde-evals), course 5, and its one model step uses structured output from [Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models), course 2. You need no SQL, Kafka or Spark experience: the course starts each from the beginning, for this customer's data. You need no API key.

**How it runs.** Every example follows acme-logistics, an invented freight company with depots in the English Midlands. It pays carriers (other haulage firms) to move some of its customers' goods, and each month the carriers send invoices that the finance team has to check against the **rate card**, the prices both sides agreed. Every company, invoice, consignment, price and person is made up. `npm run setup` installs the course's packages into its own Python environment. Every test reads invented files beside the step's code, so the tests run offline, give the same answer every time and cost nothing.

```text
Module 0   start here: the goal, the terms, and an invoice check that is not evidence yet
Module 1   ingestion, schemas and contracts: land each file once and read it against its contract
Module 2   money and units: exact amounts with their currency, weights, and the rate card as data
Module 3   deduplication and joins on messy keys: copies, corrections, and joins that do not multiply money
Module 4   SQL, dbt and PySpark: the same work where the customer's data team works
Module 5   streams: a Kafka consumer, event time, watermarks (how long to wait for late events) and late events
Module 6   lineage and data quality: where every number came from, and a gate before any AI step
Module 7   reconciliation and personal data: totals that tie out, a report for finance, and what the model may see
Module 8   capstone (advanced): the freight invoice and rate-card auditor
```

Modules 0 to 8 are written: [Module 5 starts at step 5.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/50/README.md), [Module 6 at step 6.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/60/README.md), [Module 7 at step 7.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/70/README.md) and [Module 8, the capstone, at step 8.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/80/README.md). Each module starts with what the module before it leaves unsolved.

**New to Icode Workshop?** Watch how it works before you go on: the [short video](https://cdn.jsdelivr.net/gh/IcodeNet/Icode-workshop@bd0797be1fec09676fd2e42664b6fc4026d1062d/docs/video/workshop-how-it-works-90s.mp4) (1 minute 24 seconds) or the [full tour](https://cdn.jsdelivr.net/gh/IcodeNet/Icode-workshop@bd0797be1fec09676fd2e42664b6fc4026d1062d/docs/video/workshop-how-it-works-3min.mp4) (3 minutes 20 seconds). Both show how to read a lesson, run the tests, reset your code and compare it with the solution. They are filmed in another iCode course, so the lessons look different and the buttons are the same. The voice is AI-generated, and [captions](https://github.com/IcodeNet/Icode-workshop/tree/main/docs/video) are available.

## Theory

**The main terms.** These come up in every module.

| Term | What it means | At acme-logistics |
|---|---|---|
| Batch and stream | A batch is data that arrives as a file, or a set of rows, at intervals. A stream is a flow of small records (events) that never ends | Carrier invoices arrive as monthly CSV files; delivery events arrive one by one from drivers' handsets, through acme-logistics' telematics (the devices in its vans and handsets that report where they are and what happens) |
| Data contract | What a source promises about its data, written down with the person who answers for it: the fields and their kinds, the key, the units, how late a row may arrive, and the version | Acme Haulage's invoice file has the fields `invoice_no`, `line_no`, `amount` in GBP and `weight` in kg, keyed by invoice and line |
| Schema and schema drift | A schema is the shape of the data: its columns and their types. Drift is the shape changing without anyone saying so | A carrier renames `weight` to `gross_weight_kg` one month |
| Key and deduplication | A key is the set of fields that identify one row. Deduplication keeps one copy when the same row arrives twice | Invoice INV-7002, line 1 arrives in the October file and again in a re-sent file |
| Join on messy keys | Matching rows from two sources on a shared reference that each source writes its own way | `ACM-104232`, `acm 104232` and `104232` are one shipment |
| Money and units | Amounts kept exact, in whole pence or cents, always with their currency; weights always with their unit | €640.00 is not £640.00, and 2.4 t is 2,400 kg |
| Event time and processing time | When something happened, and when the pipeline received it | A driver leaves a depot at 13:05 on 14 October; the handset, out of signal, sends the event on 2 November |
| Late event and watermark | A late event arrives after the pipeline has reported on the period it belongs to. A watermark is the pipeline's rule for how long to wait for late events before it reports: "October is complete once it is 72 hours past midnight on 31 October" | The departure that proves a detention charge reaches acme-logistics after October's check ran |
| Lineage | The record of where a number came from: which file, which row, which contract version and which rule | "This £90.00 overcharge comes from row 5 of the October file, priced by rate card v3" |
| Data quality check | A rule run on every load that says the data is complete, valid and fresh, with what happens when it fails | Every invoice line has a consignment reference; the load stops if one in a hundred has none |
| Reconciliation | Checking that totals agree at every stage, and finding exactly where two sources disagree | The lines add up to the invoice's total, and the total to what finance pays |
| Personal data (PII) | Any field that names or identifies a living person, such as a name or a phone number. PII stands for personally identifiable information | A driver's name and mobile number in a delivery note |

How they differ:

- A **data contract** is the promise; a **schema** is the shape it promises; a **data quality check** tests the promise on every load.
- **Deduplication** works inside one source; a **join** works across two. Both go wrong when the key is wrong.
- **Event time** belongs to the world; **processing time** belongs to the pipeline. A **late event** is one whose two times are far enough apart that a report has already gone out without it.
- **Lineage** says where a number came from; **reconciliation** says whether the numbers agree. Finance needs both before it believes a finding.
- **Personal data** is not a step but a kind of field, and every step decides what to keep, show or send of it.

**Tools you will meet.** Each module names the tool it adds, and teaches it from the beginning, for this customer's data. All of them are free and run on your own computer.

| Tool | What it is, in plain words | Where |
|---|---|---|
| [Polars](https://docs.polars.io/) and [pandas](https://pandas.pydata.org/docs/) | Python libraries for tables of data: read a file, filter, join and add up columns. pandas is the older and more common; Polars is newer and faster | Modules 1 to 3 |
| [DuckDB](https://duckdb.org/docs/) | A SQL database that runs inside your Python program, with no server, and reads CSV and Parquet files directly. Parquet is a file format that stores each column together, so it is smaller and faster to scan than CSV | Module 4 |
| [dbt](https://docs.getdbt.com/) | A tool that turns a folder of SQL queries into tables built in the right order, with tests on each, the way many customers' data teams work | Module 4 |
| [PySpark](https://spark.apache.org/docs/latest/api/python/) | Python for Apache Spark, which spreads the same table work over many machines when the data is too big for one. It runs on Java 17 or later, which `npm run setup` does not install: `java -version` checks it, and [Adoptium](https://adoptium.net/) has a free one. Without Java 17 or later, step 4.5's first test fails with how to install it, its other tests are skipped, and every other step works | Module 4 |
| [Kafka](https://kafka.apache.org/documentation/) | A system that carries streams of events between programs and keeps them in order, so a program can read them and pick up where it stopped | Module 5 |
| [Redpanda](https://docs.redpanda.com/home/) | A Kafka-compatible system that runs as one program on your computer, in a Docker container, for trying a real stream. Optional: the tests play Kafka with a fake, and [step 5.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/50/README.md) shows how to start it | Module 5 |

**Where this course fits.** It is course 6 of the **forward deployed AI engineer** track: engineers who build AI systems inside a customer's organisation and stay until the customer's team runs them.

| Course | What it adds |
|---|---|
| 1. [Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python) | Projects, checks, validation, tests, calls to other systems and a service |
| 2. [Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models) | Calling hosted models safely, tested on recorded replies |
| 3. [MCP servers and agent skills for customer systems](https://github.com/IcodeNet/icode-course-fde-agents) | Giving agents safe access to a customer's systems |
| 4. [Retrieval in the enterprise](https://github.com/IcodeNet/icode-course-fde-retrieval) | Finding the right passage in a customer's own documents |
| 5. [Eval gates and production monitoring](https://github.com/IcodeNet/icode-course-fde-evals) | Proving the system works before release, and watching it after |
| **6. Data pipelines for AI (this course)** | Moving a customer's data into AI systems, in batches and as streams, so the numbers can be trusted |
| 7. [Ship it in the customer's environment](https://github.com/IcodeNet/icode-course-fde-ship) | Containers and deployment where the customer runs things |
| 8. [The field engagement](https://github.com/IcodeNet/icode-course-fde-capstone) | A whole engagement, from first meeting to handover |

Course 4 keeps a customer's documents fresh for search; this course does the same for rows and events, and links its lessons where the ideas meet. After this course, course 7 runs the pipeline where the customer runs things, and course 8 starts every engagement by reading the customer's data the way Module 1 does.

**What it costs: nothing.** No step needs an API key, a cloud account, a warehouse or a running broker. Kafka is played in the tests by a fake that delivers events on cue; running a real broker (the program that carries the events, such as Redpanda) on your own computer is optional. The capstone's one model step is played by recorded replies.

**Try a real model for free (optional).** [Ollama](https://ollama.com/download) is a free program that runs open models on your own computer. No test needs it. To try the capstone's model step on a real model at no cost, install it, then run `npm run local-model` in the `course` folder: it checks that Ollama runs, starts it if it is installed and stopped, and downloads the course's model, llama3.2 (about 2 GB, once). If Ollama is missing, it prints how to install it, and installs nothing itself. Module 8 is the first to use it.

**A step.** Each step is a folder with a lesson (this page), a starter (`problem/`, shown as **Starter**), tests and a reference solution (`solution/`, shown as **Solution**). You edit your own copy of the starter in **Your code**, and the tests run with **Run tests**. A starter fails with `Not implemented: <function>` until you write the function. The tests are the specification: read them before you write code. [Step 0.1 of course 1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/01/README.md) explains the workshop's buttons in full.

**A contract a test can check.** Before reading a single invoice, the engineer sits down with each source and writes its contract. A contract is ready when it names, for its source:

- an **owner**: the person at the source who answers for the data and agrees any change. Without one, nobody fixes the data when it is wrong;
- a **version**, such as v1: when a field or the key changes, the version changes, so every load can say which promise it was read against;
- a **key** whose fields are all in the contract: the key is how copies are found and how other sources join to this one;
- a **unit** for every amount and weight: a currency (`GBP` for pounds, `EUR` for euros: the three-letter ISO 4217 codes that banks use) and a weight unit (`kg` or `t`, the symbols of the International System of Units, SI). Codes and symbols are exact: `gbp`, `KG` and `tonnes` are not codes;
- a **lateness limit**: how many hours after the event a row may still arrive. Without one, the pipeline cannot tell a late row from a missing one.

A contract is a promise, and a promise is only worth what the data does. The second half of the exercise checks the key that Acme Haulage promises on six rows from a draft of its October file. A key holds when no two rows share it and no row lacks part of it. Compare key values the way a person reads them: `" 1"` with a stray space is still line 1.

## Check questions

```question
id: contract-or-check
prompt: What is the difference between a data contract and a data quality check?
options:
  - They are the same thing, written in two places
  - The contract is the promise a source makes about its data; a quality check tests that promise on every load
  - A quality check is written by the source, and the contract by the engineer
answer: The contract is the promise a source makes about its data; a quality check tests that promise on every load
explanation: >-
  The contract says what the data should be, agreed with its owner. A check is code that runs on each load and says
  whether this load keeps the promise. Module 1 turns contracts into checks, and Module 6 adds severities and owners.
```

```question
id: why-unit
prompt: A carrier's contract lists "amount" as money with no currency. Why is that a problem before any total is added up?
options:
  - It is not a problem, because every carrier bills in pounds
  - Because 640.00 means nothing until you know whether it is pounds or euros, and adding the two as numbers gives a wrong total that looks right
  - Because a CSV file cannot hold currency symbols
answer: Because 640.00 means nothing until you know whether it is pounds or euros, and adding the two as numbers gives a wrong total that looks right
explanation: >-
  An amount without its currency is a number, not money. Nothing crashes when pounds and euros are added; the total
  is simply wrong. Module 2 keeps every amount with its currency.
```

```question
id: key-with-spaces
prompt: Rows 3 and 5 of a file have the invoice number INV-7002 and the line numbers "1" and " 1". Does the key hold?
options:
  - Yes, because "1" and " 1" are different strings
  - No, because a person reads both as line 1, so two rows share one key
answer: No, because a person reads both as line 1, so two rows share one key
explanation: >-
  Keys are compared the way people mean them, not the way bytes differ. A stray space is one of the commonest ways a
  copy slips past a check. Step 0.2 finds the same line in two files, written differently.
```

```question
id: event-or-processing
prompt: In your own words, why does a delivery event need both the time it happened and the time it reached us?
answer: >-
  The time it happened decides which period, and which charge, it belongs to. The time it reached us decides whether
  a report on that period could have seen it. With only one of the two, you cannot tell an event that never happened
  from one that arrived after the report went out.
explanation: >-
  Event time and processing time are the two clocks of a stream. Step 0.2 finds events that reached acme-logistics
  after the check ran, and Module 5 builds the pipeline that handles them.
```

## Hands-on

Before the lessons, check acme-logistics' contracts. `main.py` holds `Field` and `Contract`, Pydantic models of a contract's parts, `CONTRACTS`, the four contracts written so far, and `SAMPLE`, six rows from a draft of Acme Haulage's October file, before it was sent, as text. Write two functions, and read `test_main.py` first:

- `contract_problems(contract)` returns one line for each problem, in the order of its docstring, and an empty list for a contract that is ready.
- `key_problems(rows, key)` returns one line for each row that lacks part of the key, then one for each key that more than one row shares.

Press **Run tests**. Red at the start is normal.

**Then run it.** Leave the terminal that runs `npm start` open. Open a second one, go to the `course` folder in it, and run:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/01   # this step's folder: 01 is step 0.1
python main.py
```

On Windows, activate with `.venv\Scripts\activate`. Two of the four contracts are ready: Acme Haulage's invoices and acme-logistics' own shipments. The other two show what to ask each source next. Then the ready contract meets its data, and its key does not hold.

## Recap and next

You know the goal of the course and what it builds, its main terms and how they differ, where it sits on the forward deployed AI engineer track, that it costs nothing, and how to tell a contract a test can check from one it cannot. **Next:** step 0.2, a spreadsheet that says every October invoice line is within the rate card, and four reasons it is not yet evidence.
