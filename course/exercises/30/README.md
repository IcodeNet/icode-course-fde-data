# Copies and corrections

## Concept

Module 2 prices a line exactly, once the line is known and matched to its shipment. Two of step 0.2's findings are still open before that: lines sent twice, and references that match nothing. This step closes the first. Step 1.1 lands each file once by its bytes, but a file with new bytes can still hold lines that are already landed, and a later file can change a line on purpose. A pipeline that adds up every landed row pays some lines twice; one that keeps "the latest row" lets an old copy undo a correction.

Acme Haulage's October lines reached the landing area in four files (`landed.csv`, 26 invented rows, in the order they landed):

| Landed | File | Version | What it holds |
|---|---|---|---|
| 2 November, 08:14 | `acme-haulage-2026-10.csv` | 1 | October's 11 lines, as in step 0.2 |
| 3 November, 09:02 | `acme-haulage-2026-10-resent.csv` | 1 | INV-7002 lines 1 and 2 again (line 1 written `1204.50`, without its comma), and a new invoice, INV-7005 |
| 5 November, 16:40 | `acme-haulage-2026-10.csv` | 2 | The same 11 lines, with INV-7002 line 1 corrected from £1,204.50 to £1,104.50, as in step 1.1 |
| 9 November, 10:20 | `acme-haulage-credit-2026-11.csv` | 1 | Credit note CN-7101: −£45.00 for the tail lift on ACM-104236, which acme-logistics disputed because the delivery needed none |

The version is the one step 1.1's manifest gives: 1 for the first file with a name, 2 for the next file with the same name and new bytes.

## Theory

**A copy is the same line with the same content.** The key (step 0.1) identifies a line: the carrier, the invoice number and the line number. The **content** is what the line says: the consignment reference, the charge, the amount and its currency. A row whose key and content both equal an earlier row's is a **copy**, whichever file it came in. The first row is the original. Compare the amount as exact pence (step 2.1), never as the text the carrier wrote: `1,204.50` and `1204.50` are the same 120,450 pence. Compare the currency too: 640.00 in euros and 640.00 in pounds are two different amounts. And compare the reference and the charge: £90.00 of detention on ACM-104233 and £90.00 for another consignment, or as another charge, are not the same line, so a row like that is never dropped as a copy.

**A row with the same key and other content is not a copy.** Something changed, and the pipeline needs a rule, written down and agreed with the carrier, that says which row is right. Acme Haulage's rule, from its contract:

1. A row from a **later version of the same file** (the same name, a higher version) is a **correction**: it replaces the line. Version 2 of October's file corrects INV-7002 line 1 to £1,104.50.
2. **Any other disagreement** (another file, or two amounts in the same version) is not settled by the pipeline. Every row of that line, except its copies, is **held** for a person, and the line is in neither the lines to price, the corrections nor the totals until someone decides.
3. A row from **another file** with content the line already had is a copy, so it cannot bring an old amount back. A **later version of the same file** that goes back to an earlier amount is not a copy: it undoes a correction, and a person should see that, so the line is held.

"The latest row wins" is the rule to avoid. A month's statement that lists INV-7002 line 1 as first billed, landing after version 2, would put the £100.00 back. Arrival order says which file came last, not which file is right.

**A credit note is a line, not a deletion.** CN-7101 has its own key, so it is never a copy of the line it credits, even though it names the same consignment and the same charge. It is kept with its negative amount, and the tail lift on INV-7004 stays too. Deleting both would lose the evidence that the carrier billed £45.00 and then gave it back. Finance's ledger needs both rows, and an auditor asks for both. A copy rule keyed on what was delivered (the consignment and the charge) instead of on the document would drop the credit note as a copy, and the total would be £45.00 too high.

**The rule in Polars.** [`is_first_distinct`](https://docs.polars.io/api/python/stable/reference/expressions/api/polars.Expr.is_first_distinct.html) gives true for the first row with each distinct value and false for every later one, in the frame's order. A [`pl.struct`](https://docs.polars.io/api/python/stable/reference/expressions/api/polars.struct.html) puts several columns together into one value per row, so applied to a struct of the key and content columns, `is_first_distinct` compares all of them as one. So `~pl.struct(KEY + CONTENT).is_first_distinct()` is true exactly for the copies, as long as the frame is in landing order. The given `load_rows` and `to_frame` keep that order, and `tests/test_library_behaviour.py` in the course repository checks this behaviour of the pinned Polars. The correction rule runs in plain Python over the marked rows, because it compares each row with the line it may replace.

**What October comes to.** 26 rows: 12 copies (the re-sent INV-7002 lines and the 10 unchanged lines of version 2), 1 correction, nothing held, and 13 lines to price, in the order each line first landed. The totals are kept per currency, as Module 2 requires: **£3,627.13 and €697.60**. Step 0.2's spreadsheet said £5,764.23. The difference is the two copies (£1,294.50), the euros counted as pounds (€697.60 added as £697.60), the correction (£100.00) and the credit note (£45.00).

**What the step does not do.** It does not match lines to shipments: `acm 104232`, `104234`, `ACM-104299` and `ACM-1O4236` are still written as the carrier wrote them. Step 3.2 normalises references, and step 3.3 joins.

## Check questions

```question
id: copy-or-correction
prompt: INV-7002 line 1 lands at £1,204.50 in October's file, then at £1,104.50 in version 2 of the same file. Is the second row a copy?
options:
  - Yes, because it has the same key
  - No. It has the same key and other content, and it comes from a later version of the same file, so it is a correction that replaces the line
  - No. It is a new line, so both are paid
answer: No. It has the same key and other content, and it comes from a later version of the same file, so it is a correction that replaces the line
explanation: >-
  A copy needs the same key and the same content. A changed amount needs the written rule, and the rule says a later
  version of the same file corrects the line.
```

```question
id: latest-row-wins
prompt: After version 2 corrects a line to £1,104.50, a statement file lands with the line at its first amount, £1,204.50. What should the pipeline keep?
options:
  - £1,204.50, because the statement landed last
  - £1,104.50, because the statement's row has the same key and content as version 1's row, so it is a copy and cannot undo the correction
  - Nothing, because the files disagree
answer: £1,104.50, because the statement's row has the same key and content as version 1's row, so it is a copy and cannot undo the correction
explanation: >-
  Arrival order says which file came last, not which file is right. The rule says a correction is undone only by a
  new correction or a credit note.
```

```question
id: credit-note
prompt: Credit note CN-7101 gives back −£45.00 for the tail lift on ACM-104236. What happens to it and to the tail lift line on INV-7004?
options:
  - Both are removed, because together they come to nothing
  - The credit note is dropped as a copy, because it names the same consignment and charge
  - Both are kept as lines of their own, and the total includes −£45.00
answer: Both are kept as lines of their own, and the total includes −£45.00
explanation: >-
  The credit note has its own key, so it is not a copy. Keeping both rows keeps the evidence of what was billed and
  what was given back.
```

```question
id: hold-not-guess
prompt: In your own words, why is a line held for a person when another file gives it a different amount, instead of taking the newer amount?
answer: >-
  Because the rule only knows how to settle one kind of change: a later version of the same file. Any other
  disagreement could be a correction, a mistake or a different invoice, and picking one row would pay an amount
  nobody agreed. Holding the line keeps it out of the totals until a person decides, so nothing is paid on a guess.
explanation: >-
  A pipeline settles what its written rule covers and sends the rest to a person, with every row as evidence.
```

## Hands-on

`main.py` holds the `Money`, `Row`, `Correction` and `Resolution` models, `to_minor` (as strict as step 2.1's), `load_rows`, `to_frame` and `from_frame`, and the `KEY` and `CONTENT` columns. Write two functions, and read `test_main.py` first:

- `mark_copies(frame)` returns the frame with one more column, `copy`, true for each row whose key and content equal an earlier row's. Use Polars.
- `resolve(rows)` removes the copies, applies corrections by the rule above, holds every other disagreement, keeps credit notes, and adds up the kept lines per currency.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/30   # this step's folder: 30 is step 3.1
python main.py
```

It lists the copies, the correction, what is held, the 13 lines to price, and the totals per currency.

## Recap and next

Every line now appears once: copies are removed by key and content, a later version of the same file corrects a line, every other disagreement waits for a person, and credit notes stay as lines of their own. **Next:** step 3.2 writes each reference, postcode and carrier name one way, beside the way it was written.
