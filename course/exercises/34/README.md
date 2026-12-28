# Joins that do not multiply money

## Concept

Step 3.2 gives 12 of October's 13 lines a reference key. Each line still has to be **joined** to its shipment: put beside the row in another table that has the same key, so that the line gets the shipment's weight and delivery date for pricing. A join is one line of code, and it can go wrong in two silent ways. If the other table has two rows for one key, the line comes out twice, and its money is counted twice. If a line finds no row, the most common join leaves it out, and nobody sees the line that was never checked. Both change the total without an error.

This step joins `lines.csv` (step 3.1's 13 lines, with step 3.2's `ref_key` worked out by the given loader) to two of acme-logistics' exports, both invented:

| File | One row per | Rows |
|---|---|---|
| `shipments.csv` | consignment: its customer, weight and delivery date, as in step 0.2 | 7 |
| `pallets.csv` | pallet: the warehouse's export, with each pallet's weight | 9, because ACM-104233 and ACM-104237 went on two pallets each |

## Theory

**Ask how many rows can match before you join.** For each side, count the rows per key. If no key repeats on a side, that side is **one**; if any key repeats, it is **many**. Together they give the join's **relationship**:

| Lines against | Lines | Other side | Relationship | Each line comes out |
|---|---|---|---|---|
| `shipments.csv` | many (a delivery and its fuel surcharge share a consignment) | one | many to one | once, or not at all |
| `pallets.csv` | many | many (ACM-104233 is on two pallets) | many to many | as many times as its key has rows on the other side |

Joined to the pallets, INV-7002's £1,104.50 delivery and its £90.00 detention each come out twice, and the invoice looks £1,194.50 higher than it is. The pallet export is not wrong: it answers another question, at another **grain** (what one row stands for). The join is wrong for it. So `join_lines` refuses any relationship other than one to one or many to one, and names the keys that repeat, so the person who owns the export knows what to look at.

A key that is missing (`null`, as for `ACM-1O4236`) is not counted on either side, because it never matches anything in a join: Polars' [`join`](https://docs.polars.io/api/python/stable/reference/dataframe/api/polars.DataFrame.join.html) documents that "by default null values will never produce matches". Polars can also check the relationship itself, with `validate="m:1"`, and raise an error when the right side's keys are not unique. Its error does not say which key, which is what a person needs, so this step counts the keys itself.

**An anti join keeps what matched nothing.** An **inner join** keeps only the lines that found a row. An **anti join** is its opposite: the lines that found none, with only the lines' own columns. Each line is in one of the two, never both: an inner join keeps a line only if it found a row, an anti join only if it found none. `ACM-104299` (shaped like a reference, but no shipment has it) and `ACM-1O4236` (no key at all) are the two unmatched lines of October. They are a result to report, not rows to drop: they hold £845.00 that nobody can yet check. Step 3.4 sends them to a person.

**Reconcile the join.** Even with the relationship checked, a pipeline compares the lines before the join with the lines after: matched plus unmatched must hold the same number of rows and the same pence in each currency. If they do not, the join is refused with both counts. These are **reconciliation checks**: they catch a difference in the count or the totals, such as a line counted twice or one lost, when an earlier check is wrong, and they cost one sum. They do not prove every line is right on its own: a lost £100.00 line and a doubled £100.00 line would cancel out. The relationship check and the inner and anti joins are what make each line come out once; the reconciliation catches the mistakes that show in the totals. For October: £3,627.13 and €697.60 before; £2,782.13 and €697.60 matched, and £845.00 unmatched.

**Say which order you want.** Polars' join documentation says the order of rows after a join "might differ across Polars versions or even between different runs" unless `maintain_order` is set. `join_lines` sets `maintain_order="left"`, so the lines come out in their own order every time, and a report or a test that reads them gets the same answer on every run.

**Polars, briefly.** `frame.get_column("ref_key").drop_nulls().is_duplicated().any()` says whether any key repeats. `lines.join(other, on="ref_key", how="inner", maintain_order="left")` is the inner join and `how="anti"` the anti join. `tests/test_library_behaviour.py` in the course repository checks these behaviours of the pinned Polars: that a null key matches nothing, and that an anti join keeps a line whose key is null.

**What the step does not do.** It does not price the matched lines; Module 2 does that, and the course's capstone puts the steps together. It does not decide what `ACM-1O4236` was meant to be; step 3.4 scores it against the real references and asks a person.

## Check questions

```question
id: many-to-many
prompt: Lines (several per consignment) are joined to a pallet export with two rows for ACM-104233. What happens to INV-7002's £1,104.50 delivery?
options:
  - It comes out once, because Polars removes the copy
  - It comes out twice, once per pallet row, so the invoice looks £1,104.50 higher
  - The join fails with an error
answer: It comes out twice, once per pallet row, so the invoice looks £1,104.50 higher
explanation: >-
  A join puts each line beside every row with its key. Polars' default, validate="m:m", checks nothing, so nothing
  stops it unless the relationship is checked first.
```

```question
id: inner-drops
prompt: Which join keeps the lines whose reference matches no shipment?
options:
  - An inner join
  - An anti join, which keeps exactly the lines that found no row
  - Neither, because such lines cannot be kept
answer: An anti join, which keeps exactly the lines that found no row
explanation: >-
  An inner join silently leaves them out. With the relationship checked, inner plus anti gives each line once.
```

```question
id: null-key
prompt: The line with ACM-1O4236 has no reference key (null). Can it match a shipment row whose key is also null?
options:
  - Yes, null matches null
  - No. By default a null key never matches in a Polars join, so the line is unmatched
  - Only in an anti join
answer: No. By default a null key never matches in a Polars join, so the line is unmatched
explanation: >-
  Polars' join documents that null values never produce matches unless nulls_equal is set. The anti join keeps the
  line, so it is reported.
```

```question
id: why-money-check
prompt: In your own words, why check the totals after the join, when the relationship was already checked before it?
answer: >-
  Because the relationship check is one piece of code and can be wrong, or a later change can break it. Comparing the
  rows and the pence per currency before and after the join is a second, independent reconciliation: it catches a
  line lost or counted twice whenever that changes the count or a total.
explanation: >-
  A cheap check of the result catches many mistakes in the steps that produced it. It cannot catch two mistakes that
  cancel out, so it sits beside the relationship check, not in place of it.
```

## Hands-on

`main.py` holds the loaders (each gives a Polars frame with `ref_key` beside the reference as written, and the lines with `minor`, their exact pence), `normalise_ref` from step 3.2, `to_minor`, `totals` (pence per currency), `pence` (which writes them as a person reads them) and the `Joined` result. Write two functions, and read `test_main.py` first:

- `relationship(left, right, on)` returns "one to one", "one to many", "many to one" or "many to many".
- `join_lines(lines, other)` refuses a join that could count a line twice, returns the matched and unmatched lines in the lines' order, and refuses a result whose rows or pence differ from the lines'.

Press **Run tests**. Red at the start is normal; the test of the given `pence` passes from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/34   # this step's folder: 34 is step 3.3
python main.py
```

It refuses the join to the pallets, joins the lines to the shipments, lists the two lines that match nothing, and prints the pence before and after.

## Recap and next

Every line is now joined to its shipment or kept as unmatched, and no join can count a charge twice or lose a line without being refused. **Next:** step 3.4 scores each unmatched reference against the real ones, and sends the near matches to a person.
