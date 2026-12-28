# The same job in PySpark, and when you need it

## Concept

**The goal of this step:** run step 4.3's pricing job in PySpark and get exactly the answers DuckDB gives, and be able to tell a customer whether their data needs Spark at all.

Steps 4.1 to 4.4 run on one computer: DuckDB and dbt read October's files in a moment. Some customers have data that no single computer holds, or a data platform built on Apache Spark already, and their team will ask for the job there. Spark spreads the work over many machines, and that changes one thing a single computer gives for free: rows have no order unless the code asks for one. What the earlier steps leave unsolved is whether the job still gives the same answers when it runs that way. This step runs it in PySpark, in local mode, and the tests compare every row with DuckDB's.

| File | What it holds |
|---|---|
| `lines.csv` | Step 4.1's 13 lines |
| `shipment_updates.csv` | Step 4.2's 15 updates |
| `rate_tiers.csv` | Step 4.3's weight tiers |
| `shipments.csv` | Step 0.2's shipments, which the tests compare with `latest` |

**Before you start: PySpark needs Java.** Spark is written for the Java runtime, and PySpark starts one in the background. Spark 4.3's own files are built for Java 17 or later (the course checked the version written in them). `npm run setup` installs PySpark 4.3.0, but not Java. Check it with `java -version`: it should say 17, 21 or later. If it is missing, install a free Java 17 or 21 from [Adoptium](https://adoptium.net/), then run `java -version` again; `npm run help` and `npm run doctor:python` check it too. The tests check the Java that PySpark would start (the one in `JAVA_HOME` when that is set, otherwise the `java` on your `PATH`), so a `JAVA_HOME` left pointing at a removed Java, or a Java 8 or 11, is found before Spark starts. Without Java 17 or later, this step's first test, `test_java_17_or_later_is_installed`, **fails** with a message that says what was found and how to install Java, and every other test is **skipped**, so **Run tests** is red with the reason rather than green with nothing written. Every other step works without Java, and you can still read this lesson and the code; GitHub's Ubuntu runners, where the course's CI runs, have [Java 17 as their default](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md), so CI runs every test. The course's dev container (for GitHub Codespaces) adds Java 21.

## Theory

**A DataFrame is a plan, cut into partitions.** In PySpark, a table is a **DataFrame**: not rows in memory, but a plan for computing them, which Spark runs when you ask for a result (`collect`, `count`). Spark cuts each table into **partitions**, pieces that are processed at the same time: on a cluster, by the **workers** (the machines that run the work). In **local mode** (`local[2]` in the given `session`), Spark runs on this computer, in one Java runtime, with two **threads**, so two partitions are processed at once: the same engine as on a cluster, with no cluster.

**A join or a window moves rows, a shuffle.** To join a line to its shipment, Spark must bring rows with the same key into the same partition. Moving them is called a **shuffle**, and the rows arrive from many workers at once, in whatever order they finish. The given `session` makes this happen here as it would on large tables: `spark.sql.shuffle.partitions` is 4 (the pinned Spark's setting describes it as "the default number of partitions to use when shuffling data for joins or aggregations", 200 unless set), and `spark.sql.autoBroadcastJoinThreshold` is -1. That second setting is "the maximum size in bytes for a table that will be broadcast to all worker nodes when performing a join" (10 MB unless set), and "by setting this value to -1 broadcasting can be disabled". A small table such as the rate card would otherwise be copied whole to every worker, and the rows would never move. One more setting keeps the 4 partitions: Spark's **adaptive query execution** (it changes its plan while the job runs, on by default) merges small partitions after a shuffle, and on October's 13 lines it would merge the 4 into 1, so nothing would be spread at all. `session` switches that merging off with `spark.sql.adaptive.coalescePartitions.enabled` set to false, and a test checks that the priced lines come back in 4 partitions.

**So nothing may rely on row order.** Two mistakes look right on one computer and fail on a cluster:

- **"The last update in the file is the latest."** Grouping the updates by consignment and taking `F.last("weight_kg")` keeps whichever row Spark meets last. PySpark's own documentation of `last` says "the function is non-deterministic because its results depends on the order of the rows which may be non-deterministic after a shuffle". `latest` uses step 4.2's rule instead: `row_number` over a window partitioned by consignment and ordered by `updated_at`, then `update_no`, both newest first with `NULL`s last (`F.desc_nulls_last`), and keeps row 1. Grouping with `F.max` instead is wrong in another way, as step 4.2 shows: it keeps the largest value of each column, so a re-weighing that brings a weight down is lost. The tests load the updates in reverse order and spread over three partitions, and expect the same shipments.
- **"The rows come back in the order of the file."** After a join they come back in the order the partitions finish. `in_order` sorts by a line's key, carrier, invoice number and line number (step 0.2: two carriers may both send an invoice INV-7001), before it collects, so the order is a rule, not luck.

**The same answers, checked row by row.** The given staging refuses an amount that step 2.1 refuses, as steps 4.1 and 4.3 do: it matches the text as written against step 2.1's rule (`AMOUNT`, with `rlike`, Spark's regular-expression match) before it removes the commas, so `4,35` and `41.255` are refused, never read as 435.00 or rounded, and `F.raise_error` stops the job with the amount named. `priced` is step 4.3's mart in PySpark: a left join of the lines to the shipments, so no line is dropped, and a left join to the tier whose bounds hold the weight, for delivery lines in the card's currency only. Times are compared as moments, with their offset, and the session's time zone is UTC (otherwise Spark uses the computer's own). The tests run the same mart in DuckDB, over the same files, and expect every row of PySpark's answer to be DuckDB's, in the same order: 13 lines, two of them unmatched, every delivery line in pounds at the card's price, and the matched lines adding up to step 4.1's **£2,782.13 and €697.60**.

**When a customer needs Spark, and when not.** Spark pays for itself when the data does not fit one computer, or when the customer's platform already runs it (Databricks, for example, is built on Spark). It costs something too: a Java runtime, a start-up of several seconds (this step's tests spend most of their time starting Spark), a cluster to run and pay for, and code that must never rely on row order. acme-logistics' carriers send a few thousand invoice lines a month, which DuckDB reads in well under a second on a laptop. So this customer does not need Spark yet. Something to watch for when one does: the join to the rate card's tiers has only one equality, `currency` (the weight is compared with `>` and `<=`), so Spark moves every line in pounds into the same partition. On a cluster that is a **skewed join**: one worker gets almost all the rows while the others wait, and the job is as slow as that one worker. A team fixes it by broadcasting the small rate card on purpose (copying it whole to every worker, so the lines never move), or by spreading the one busy key over several partitions. The job is written so that moving it later changes the engine, not the answers: the same staging, the same written order, the same tests.

**What the step does not do.** It does not run on a cluster: local mode is the same engine on one computer, with no account. It does not stream: Module 5 consumes events as they arrive.

## Check questions

```question
id: last-in-file
prompt: The latest update of each consignment is taken with groupBy("consignment_ref") and F.last("weight_kg"). Why is that wrong in Spark?
options:
  - F.last is slower than a window
  - It keeps whichever row Spark meets last, and after a shuffle the rows arrive in no fixed order, so the kept weight can change from run to run
  - F.last cannot read whole numbers
answer: It keeps whichever row Spark meets last, and after a shuffle the rows arrive in no fixed order, so the kept weight can change from run to run
explanation: >-
  PySpark's documentation says F.last is non-deterministic after a shuffle. row_number over a window with a written
  order picks the same row every time.
```

```question
id: order-after-join
prompt: Why does in_order call orderBy before collect?
options:
  - collect needs sorted rows
  - Because after a join the rows come back in the order the partitions finish, not the file's order
  - To remove copies
answer: Because after a join the rows come back in the order the partitions finish, not the file's order
explanation: >-
  Spark keeps no row order through a shuffle. An order is a rule the code writes, here a line's key: carrier, invoice
  number, then line number.
```

```question
id: broadcast
prompt: What does setting spark.sql.autoBroadcastJoinThreshold to -1 do in the given session?
options:
  - It stops Spark from copying a small table whole to every worker, so a join moves rows between partitions as it does with large tables
  - It turns off joins
  - It makes Spark use one partition
answer: It stops Spark from copying a small table whole to every worker, so a join moves rows between partitions as it does with large tables
explanation: >-
  On seven shipments Spark would broadcast the table and the rows would never move. The tests should see what a
  cluster does with large tables.
```

```question
id: need-spark
prompt: In your own words, does acme-logistics need Spark for its carriers' invoices? Why or why not?
answer: >-
  Not yet. A few thousand lines a month fit one computer, and DuckDB or dbt read them in under a second, while Spark
  adds a Java runtime, seconds of start-up and a cluster to pay for. If the data outgrows one computer, or the
  customer's platform runs on Spark, the same job moves with the same answers, because it relies on written orders
  and is tested against DuckDB.
explanation: >-
  The right tool is the one the data and the customer's platform need. Writing the job so that it never relies on row
  order keeps the move cheap when it comes.
```

## Hands-on

`main.py` holds `session`, which starts Spark in local mode, `read_text`, and the staging functions `staged_lines`, `staged_updates` and `staged_tiers`, step 4.3's staging models in PySpark. Write three functions, and read `test_main.py` first:

- `latest(updates)` returns the latest update of each consignment, with `row_number` over a window, never by row order.
- `priced(lines, shipments, tiers)` returns step 4.3's mart: every line, matched or not, priced by its weight tier.
- `in_order(frame)` returns the rows as tuples, ordered by carrier, invoice number and line number.

`from pyspark.sql import functions as F` gives the column functions: `F.col("name")`, `F.desc("name")`, `F.row_number()`. Press **Run tests**. Red at the start is normal. Spark takes several seconds to start, once for all the tests. If the first test fails with a message about Java and the others say **skipped**, install Java (above).

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/48   # this step's folder: 48 is step 4.5
python main.py
```

It prints the number of shipments and every priced line, the same as step 4.3's `python main.py`. Spark also prints a few lines of its own as it starts, and may warn that it does not yet fully support pandas 3; this step does not use pandas.

## Recap and next

The pricing job now runs in PySpark with exactly DuckDB's answers, because nothing in it relies on row order, and you can say why this customer does not need Spark yet. **Next:** the recap of Module 4.
