# An invoice check that is not evidence yet

## Concept

Step 0.1 writes down what each source promises, and finds that a draft of Acme Haulage's October file already breaks the key it promised. This step shows what happens when nobody checks: a sensible-looking check gives a confident answer on data that is not ready. acme-logistics' finance team checked Acme Haulage's October invoices in a spreadsheet, and reports: **14 lines, £5,764.23, every line is within the rate card**. The Finance Director asks the question a customer always asks: "So we can pay it?"

The honest answer is "not yet", and this step finds out why from the files behind the spreadsheet. None of them is wrong on its own. Each shows a different way in which data that looks complete stops being evidence:

| File | What it holds | What can go wrong |
|---|---|---|
| `check.json` | The finance team's result: the carrier, the month, when the check ran, the line count, the total and the verdict | The verdict was reached on data that was not ready |
| `invoices.csv` | Every invoice line the carrier sent, with the file it came in | A file sent twice puts the same lines in twice |
| `shipments.csv` | acme-logistics' own record of each shipment, by consignment reference | The carrier types references its own way, so some lines match nothing |
| `events.jsonl` | Delivery events from drivers' handsets, one JSON object per line, each with the time it happened and the time it reached us | Some events reached us after the check ran |

Every file is invented and recorded, so the same files give the same findings every time.

## Theory

**A check is evidence about one set of rows.** It says what was true of the rows it read, when it read them. The four findings below each break one part of that sentence.

**1. Rows read twice.** Carriers send files again: a corrected invoice, a re-sent file after an email bounced, a month's file with last month's late lines in it. Acme Haulage's re-sent file holds two lines of invoice INV-7002 again, beside a new invoice. A copy rarely looks identical: it comes from another file, and here its amount is written `1204.50` instead of `1,204.50`. So copies are found by the **key**, the fields that identify one line (step 0.1): the carrier, the invoice number and the line number. Two carriers may both have an invoice INV-7002, so the carrier is part of the key. The first line with a key is the original; every later one is a copy. Module 3 builds deduplication properly, with corrections and credit notes, which this step leaves aside.

**2. Rows that match nothing.** To check a price, each invoice line must be matched to its shipment, by the consignment reference. Carriers type acme-logistics' references in their own ways: `ACM-104232`, `acm 104232` and `104232` are one shipment. `normalise_ref` in `main.py` writes each reference one way: letters and digits only, in capitals, with `ACM` in front of a reference of digits only. Apply it to **both** sides, the carrier's references and acme-logistics' own, because either can be written oddly. What still matches nothing after that is a real finding: `ACM-104299` is not a shipment at all, and `ACM-1O4236` has the letter O where a zero belongs. A spreadsheet lookup that finds no match does not fail loudly; the row is simply not checked, and "every line is within the rate card" stays true of the lines that were. Module 3 joins on messy keys, with near matches sent to a person.

**3. Amounts in two currencies.** Two lines are in euros. The spreadsheet added €697.60 to the pounds as if it were £697.60. Nothing crashes when that happens; the total is simply wrong. The lines also break the promise in Acme Haulage's contract from step 0.1, which says its amounts are in GBP: a contract checked on every load would have stopped them at the door. The given `audit` reports it. Module 2 keeps every amount with its currency, and converts at the right date's rate.

**4. Events that arrived after the check.** Each delivery event has two times: when it happened (**event time**) and when it reached acme-logistics (**received time**). A driver's handset with no signal sends its events later, sometimes days later. The check ran at midnight on 1 November, and read every event received before then. An event that **happened** before the cutoff and was **received** at the cutoff or later belongs to October, and the check never saw it. One of those is the departure that proves a detention charge (a fee for a driver kept waiting). An event that happened at the cutoff or after belongs to November, and is not late for October. Times in the files carry their offset from UTC (Coordinated Universal Time, the world's reference clock), such as `Z` or `+01:00`, so Python compares them as moments, whatever the clock showed where they were written. Module 5 builds a stream pipeline with watermarks (a rule for how long to wait for late events before reporting a period) and corrections for events later than that.

**What the step does not do.** It does not reprice a single line, and it does not say Acme Haulage overcharged: the invoices may well be right. It says that the check does not yet show it. Each finding names the module that fixes it, and the course builds those fixes one by one.

## Check questions

```question
id: copy-by-key
prompt: The re-sent file holds INV-7002 line 1 again, with the amount written 1204.50 instead of 1,204.50. Why find copies by the key rather than by comparing whole rows?
options:
  - Because comparing whole rows is slower
  - Because a copy often differs in ways that do not matter, such as its file or how an amount is written, so whole rows look different while the line is the same
  - Because whole rows cannot be compared in Python
answer: Because a copy often differs in ways that do not matter, such as its file or how an amount is written, so whole rows look different while the line is the same
explanation: >-
  The key is what identifies a line. Two rows with the same key are the same line, however each is written, and
  comparing whole rows lets the copy through and counts its money twice.
```

```question
id: normalise-both-sides
prompt: The carrier writes "acm 104232"; acme-logistics' own export writes "ACM-104232". Which references must you normalise before comparing them?
options:
  - Only the carrier's, because acme-logistics' own references are correct
  - Both, because either side can write a reference in another way, and only the same rule on both sides makes them comparable
  - Neither, because the two strings are different shipments
answer: Both, because either side can write a reference in another way, and only the same rule on both sides makes them comparable
explanation: >-
  Normalising one side compares a cleaned value with a raw one, and every reference from the other side looks
  unmatched. Module 3 keeps the normalised key beside the original, never instead of it.
```

```question
id: late-or-next-month
prompt: The check ran at 2026-11-01T00:00:00Z. Which event is late for October?
options:
  - One that happened at 2026-11-01T00:00:00Z and reached us four seconds later
  - One that happened at 2026-10-31T22:10:00Z and reached us at exactly 2026-11-01T00:00:00Z
  - One that happened at 2026-10-30T15:20:00Z and reached us a minute later
answer: One that happened at 2026-10-31T22:10:00Z and reached us at exactly 2026-11-01T00:00:00Z
explanation: >-
  It belongs to October, and the check read only events received before midnight, so it never saw it. The first
  belongs to November; the third reached us in time.
```

```question
id: why-not-evidence
prompt: In your own words, why is "every line is within the rate card" not evidence, even if every line the spreadsheet checked really is?
answer: >-
  It describes only the lines it read, the way it read them. Two lines were read twice, two matched no shipment and
  were never checked, two were in euros and added as pounds, and three events from October arrived after it ran. A
  statement that is true of the rows checked says nothing about the rows that were missed or counted twice.
explanation: >-
  A check is evidence about one set of rows. The course makes that set complete, exact and traceable before anyone
  relies on it, and before any AI step reads it.
```

## Hands-on

`main.py` holds the Pydantic models of the files (`Line`, `Shipment`, `Event`, `Check`), a loader for each, `pence` (an amount read exactly with `Decimal`, in whole pence), `money`, `normalise_ref`, and `audit`, which puts your functions together into the findings. The first test passes from the start: it shows how the spreadsheet reached £5,764.23. Write three functions, and read `test_main.py` first:

- `repeated_lines(lines)` returns the lines that repeat an earlier line's carrier, invoice number and line number, in the order of the file.
- `unmatched_lines(lines, shipments)` returns the lines whose reference matches no shipment, after `normalise_ref` on both sides.
- `late_events(events, cutoff)` returns the events that happened before the cutoff and were received at it or after it.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/02   # this step's folder: 02 is step 0.2
python main.py
```

It prints the spreadsheet's claim, then four findings, each with the module that fixes it.

## Recap and next

You have seen a confident check fall short of evidence in four ways that nobody sees in a spreadsheet: rows read twice, rows that matched nothing, amounts in two currencies, and events that arrived after it ran. **Next:** the recap of Module 0. Then Module 1 lands every file once and reads it against its contract.
