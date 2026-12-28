# Window functions: one row per key

## Concept

**The goal of this step:** build the one-row-per-consignment shipments table from the transport system's updates in SQL, with a window function and a written order, so that the row kept for each consignment, and so the weight that prices its charge, is the same on every run.

Step 4.1 joins October's lines to `shipments.csv`, one row per consignment, as if that file simply existed. It does not: acme-logistics' transport system records every **update** to a shipment (booked, delivered, re-weighed), and the shipments file is built from those updates by keeping the latest one of each consignment. Step 3.3 shows what a join to a table with more than one row per key does to money. This step builds the one-row-per-key table in SQL, the way a customer's data team does, and makes sure the row it keeps cannot change from one run to the next.

`shipment_updates.csv` holds 15 invented updates of the seven October consignments. The latest of each must be exactly step 0.2's `shipments.csv`, and a test checks that it is.

## Theory

**A window function works over the rows of a group without merging them.** `GROUP BY` turns each group into one row. A **window function** keeps every row and adds a value computed over its group, which SQL calls a **window**. `ROW_NUMBER() OVER (PARTITION BY consignment_ref ORDER BY ...)` numbers the updates of each consignment 1, 2, 3, ... in the order given. Keep the rows numbered 1, and each consignment has one row.

**The order is the rule, so write it down.** "The latest update" is a rule, and the `ORDER BY` inside the window is that rule in SQL. acme-logistics' rule:

1. The update with the latest `updated_at` (a moment, with its offset from UTC, so 10:30 at +01:00 is earlier than 10:00 UTC). A time written with no offset is read as UTC: the given `connect` sets DuckDB's `TimeZone` to UTC, because otherwise DuckDB reads such a time in the computer's own time zone, and the same file gives different moments on different computers.
2. Of two updates with the same time, the one with the higher `update_no`, which the transport system gives in the order it records them.
3. An update with no time is never the latest while another update has one. `NULLS LAST` says so. DuckDB and Spark put `NULL`s last under `DESC` unless told otherwise, but PostgreSQL and Snowflake put them first, so a query that leaves it out changes its answer when it moves to another database. The given `connect` sets DuckDB's `default_null_order` (where `NULL`s go when a query does not say) to PostgreSQL's order, `nulls_last_on_asc_first_on_desc`, so here, too, a query without `NULLS LAST` keeps the update with no time, and the tests catch it.

**Keep the latest row whole, not the largest of each column.** `GROUP BY consignment_ref` with `max(weight_kg)` and `max(delivered_on)` gives one row per consignment too, and on October's file it even gives the right answer, because there each later update weighs more. It is still wrong: it takes each column's largest value, from whichever update holds it. When a depot re-weighs a pallet at 100 kg after a driver's 120 kg, `max` keeps 120 kg, and the charge is priced on a weight nobody recorded last. The tests have such an update.

**An order with ties picks at random.** Updates 6 and 7 of ACM-104233 both carry 15:10 on 14 October: the driver's "delivered" at 2,350 kg, then the depot's re-weighing at 2,400 kg, recorded in the same minute. Ordered by time alone, they tie, and `ROW_NUMBER` gives 1 to whichever row it meets first. SQL does not promise any order for rows that tie, so the answer can change when the data is loaded in another order, read with more threads or moved to another database. The tests load the same updates in the file's order and in the reverse order, and expect the same result; ordered by time alone, ACM-104233's weight changes from one load to the other. A charge priced on 2,350 kg one day and 2,400 kg the next is a pipeline nobody can audit. The second column, `update_no`, breaks the tie, and nothing is left to chance.

**Find the ties before they find you.** `ties` lists the consignments whose latest time is shared by more than one update: the places where time alone would not decide. For October it is ACM-104233. A team runs a check like this when it chooses an order, and again on every load, because a new source can bring ties the old one never had.

**What the step does not do.** It does not choose between updates on their content: a re-weighing could be wrong, and the rule trusts the latest. Step 4.3 builds the same tables as dbt models, and step 4.4 tests that each has one row per key.

## Check questions

```question
id: window-vs-group
prompt: What does ROW_NUMBER() OVER (PARTITION BY consignment_ref ORDER BY updated_at DESC, update_no DESC) give each update?
options:
  - The number of updates of its consignment
  - Its place, 1 for the latest, among the updates of its consignment, in the written order
  - A random number
answer: Its place, 1 for the latest, among the updates of its consignment, in the written order
explanation: >-
  A window function keeps every row and numbers it within its group. Keeping row 1 gives one row per consignment.
```

```question
id: tie-random
prompt: Two updates of ACM-104233 share the same time. What happens if the window is ordered by updated_at alone?
options:
  - SQL keeps the first one in the file
  - SQL keeps the one with the larger weight
  - Either can be kept, and which one can change when the data is loaded in another order, so the weight can change from run to run
answer: Either can be kept, and which one can change when the data is loaded in another order, so the weight can change from run to run
explanation: >-
  SQL promises no order among rows that tie. A second column in the order, update_no, settles it.
```

```question
id: offset
prompt: An update at 10:30 +01:00 and another at 10:00 UTC. Which is later?
options:
  - 10:30 +01:00, because 10:30 is after 10:00
  - 10:00 UTC, because 10:30 +01:00 is 09:30 UTC
  - They are the same moment
answer: 10:00 UTC, because 10:30 +01:00 is 09:30 UTC
explanation: >-
  Times are compared as moments, with their offsets, as in step 0.2.
```

```question
id: why-same-twice
prompt: In your own words, why do the tests load the same updates in two orders?
answer: >-
  Because a tie only shows when the rows arrive in another order. If the result is the same both ways, the written
  order decides every consignment; if it changes, the order leaves a tie that the database settles by chance.
explanation: >-
  A test that runs once in one order can pass with a tie in it. Changing the order is how a test catches one.
```

## Hands-on

`main.py` holds `connect`, which loads the updates into a table `updates`, in the file's order or, with `reverse=True`, in the reverse order. Write two functions, and read `test_main.py` first:

- `latest(con)` returns the latest update of each consignment, by the written rule, with `ROW_NUMBER`.
- `ties(con)` returns the consignments whose latest time is shared by two or more updates.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/42   # this step's folder: 42 is step 4.2
python main.py
```

It prints the latest update of each consignment, which is step 0.2's shipments file, and the consignment with a tie on time.

## Recap and next

Each consignment now has one row, chosen by a written order with no ties, whatever order the rows arrive in. **Next:** step 4.3 builds the same tables as a dbt project, with staging models and a mart, in the order `ref` gives.
