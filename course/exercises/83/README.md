# Prices and matches

## Concept

Steps 8.2 and 8.3 give 26 lines from three carriers, each held to its contract. A line says what was billed; to say what was agreed, the auditor needs the consignment it bills: its weight, its size, where and when it was delivered. That comes from acme-logistics' transport system, in `shipments.csv`, and the system sends an update each time a consignment changes. ACM-200104 was weighed again the next day, so it has two updates: 870 kg, then 900 kg.

Join the lines to every update and ACM-200104's three lines become six: its delivery, its tail lift and its detention charge each counted twice. Nothing fails, and the month's total is £620.00 too high. This step keeps one shipment per consignment and joins without multiplying money, using what Modules 3 and 4 taught.

## Theory

**One row per key: the latest update (step 4.2).** `latest_shipments` gives each update a key, its reference normalised by step 3.2's rules (`ACM 200105` and `ACM-200105` are one consignment), and keeps the update with the latest `updated_at`. Two things go wrong easily:

- **Text is not time.** `updated_at` is read as text (step 1.2). As text, `2026-11-05T10:00:00+01:00` sorts after `2026-11-05T09:30:00+00:00`, but it is 09:00 in UTC, half an hour earlier. The times are compared as moments, converted to UTC first.
- **A tie has no winner.** Two updates of one consignment at the same latest moment leave nothing to choose between them. Taking whichever comes first in the file would make the result depend on the order of the export, so `latest_shipments` refuses, and the transport team fixes the source.

**Count before you join (step 3.3).** A join of lines (many per consignment) to shipments (one each) is a many-to-one join: each line finds at most one partner, so no line is copied. If the shipments' side repeats a key, every line of that key is copied once per repeat. So `join_lines` counts the rows per key on the shipments' side first and refuses, naming the keys, before anything is joined. Polars' join has a `validate` argument for the same check ([`DataFrame.join`](https://docs.polars.io/api/python/stable/reference/dataframe/api/polars.DataFrame.join.html)); counting first gives a message a person can act on.

**A line that matches nothing is kept.** NF-3342 line 6 bills `ACM-2OO299`, with the letter O twice where zeros belong. Step 3.2's rules give it no key, on purpose: guessing would turn a typing mistake into a real consignment. It is joined with a left join, kept as unmatched, and step 8.5 reports it for a person to look at. Dropping it would hide £210.00 from finance.

**Check after the join.** After the join, the lines matched and unmatched must be exactly the lines given: the same number, and the same pence in each currency, added separately, because pounds and euros are never added together (step 2.1). A join that changes either is refused.

**Why Polars, and not dbt or Spark here.** Step 4.3 builds the same pricing job as dbt models, and step 4.5 shows when Spark is worth it. November's 26 lines fit in memory many times over, so the auditor's first version runs the join in Polars in the same process. [icode-logistics-invoice-auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor) keeps it that way until a customer's volume needs more.

## Check questions

```question
id: multiply
prompt: The lines are joined to every update instead of the latest. ACM-200104 has two updates. What happens to its detention line?
options:
  - It is counted twice, and the month's total grows by its amount without any error
  - The join fails with an error
answer: It is counted twice, and the month's total grows by its amount without any error
explanation: >-
  A join copies a line once per matching row on the other side. That is why join_lines counts the shipments per key and
  refuses a repeat before joining.
```

```question
id: text-time
prompt: Why is updated_at compared as a moment and not as text?
options:
  - Because times with different UTC offsets sort wrongly as text
  - Because text cannot be sorted
answer: Because times with different UTC offsets sort wrongly as text
explanation: >-
  10:00 at UTC+01:00 sorts after 09:30 at UTC+00:00 as text, but happened half an hour before it.
```

```question
id: unmatched
prompt: NF-3342 line 6 bills ACM-2OO299. What does join_lines do with it?
options:
  - Keeps it as unmatched, so a person sees it
  - Matches it to ACM-200299, the closest reference
  - Drops it, because it has no key
answer: Keeps it as unmatched, so a person sees it
explanation: >-
  A reference that only looks close is not a match (step 3.2). Dropping it would hide its £210.00 from the report.
```

## Hands-on

`main.py` holds `Shipment`, `Match`, `Joined`, `load_updates`, `to_shipment` and `november_lines`, which reads November's lines as steps 8.2 and 8.3 do. `common.py`, `ingest.py` and `extract.py` are the earlier steps' code. Write two functions, and read `test_main.py` first:

- `latest_shipments(updates)` keeps one row per consignment, its latest update.
- `join_lines(lines, shipments)` joins every line to its shipment, or keeps it unmatched.

Press **Run tests**. Red at the start is normal.

**Then run it.** In a second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/83   # this step's folder: 83 is step 8.4
python main.py
```

It prints 12 updates for 11 consignments, 25 lines matched and one unmatched, and the refusal you get when you join to every update instead.

## Recap and next

One shipment per consignment, chosen by time with no ties, and a join that loses no line and copies none. **Next:** step 8.5 prices every matched line and explains every difference to the penny.
