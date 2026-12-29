# Three carriers and the event stream

## Concept

Step 8.1 agreed what the auditor must show. Before it can price anything, it has to read what arrives, and November brings the problems Modules 1 and 5 taught one at a time, all at once. Acme Haulage sends its file twice under two names. Acme Northern Freight changes its layout in the middle of the month: from 16 November its amount column is called `Net amount`, and a `Notes` column appears. One of its rows is in a currency nobody agreed, and one of Acme Haulage's rows is a copy of the row before it. Meanwhile, the transport team's stream of delivery events sends one event twice, and one departure arrives nearly five days after it happened, from a handset with no signal.

This step is the auditor's way in. Every file lands once, is read by the contract version in force when it landed, and every row is accepted or quarantined, never dropped. Every event is stored once, and a crash at any moment loses none.

## Theory

**Land each file once (step 1.1).** A file is known by the [SHA-256](https://docs.python.org/3/library/hashlib.html) hash of its bytes, not by its name: `acme-haulage-2026-11-resent.csv` has the same bytes as `acme-haulage-2026-11.csv`, so it is the same file, and `land` returns None. The same name with new bytes is a corrected file, a new version. The landing manifest (`Landing.entries`) records each file's name, hash, size, source, when it landed and its version.

**The contract version in force (steps 1.3 and 1.4).** `contracts.json` holds Acme Northern Freight's two layouts. Version 1 is agreed from March; version 2 from 16 November. `contract_for` picks the version with the latest `agreed_from` at or before the moment the file landed, and then checks the header against it. It never looks for a version whose columns happen to match: a file in the new layout that lands on 15 November is refused, with what changed, because nobody agreed to read that layout yet. Reading it under version 2 would be guessing that the carrier meant the change a day early; reading it under version 1 would lose the amounts. A refusal goes back to the carrier's billing manager, who is named in the contract. A header that names a column twice, such as two `Net` columns, is refused before any of this, because a reader keeps only one of the two and nobody can say which amount it lost.

**Rows in the auditor's names.** Each version maps the carrier's columns to the auditor's own field names, and the carrier's names for charges to the auditor's: Acme Northern Freight's "Haulage" is a `delivery`, and "Waiting time" is `detention`. A charge not in the list, such as "Pallet exchange", keeps its own name in lower case. It is not refused here: a fee nobody agreed is exactly what the auditor must find and dispute, in step 8.5.

**A rule on every row (step 1.3).** `row_problem` returns the first rule a row breaks, in a fixed order: the record has as many cells as the header (a cell too many or too few is quarantined with its width, such as "9 of 8", never read by guessing which cell is which); each required field present; the invoice date a date; the line number and quantity whole numbers from 1; the amount an amount, as step 2.1 reads one; the currency exactly one of the two agreed, so `GBP ` with a space and `gbp` are both refused (step 6.2 explains why stripping or folding the case hides a broken export); and the key, invoice and line number, not the key of a row already accepted. `check_rows` keeps every row that breaks a rule in the quarantine, with its row, column, value and rule. A quarantined row does not take a key, so a corrected copy after it is accepted. Every accepted line carries its lineage (step 6.1): file, row and contract version.

**Store, then commit (step 5.1).** Kafka remembers how far a consumer has read by its committed offset. `consume` stores each event, keyed by its `event_id`, and only then commits the offset after it. If the process dies between the two, it restarts from the last commit and reads the event again; the store keeps it once. Committing first would lose the event: the commit says "done", the store never happened, and the restart starts after it. `FakeConsumer` plays Kafka in memory and crashes on cue, after the commit of the offset you name, so the tests can kill it at every offset.

## Check questions

```question
id: new-layout-early
prompt: Acme Northern Freight's file in the new layout lands on 15 November at 23:59. Version 2 is agreed from 16 November. What does contract_for do?
options:
  - It refuses the file, saying the header does not match version 1 and what is missing and new
  - It reads the file by version 2, because its columns match
answer: It refuses the file, saying the header does not match version 1 and what is missing and new
explanation: >-
  The version in force is chosen by when the file landed, never by which columns match. Reading by version 2 early
  would accept a layout before anyone agreed to it.
```

```question
id: resent
prompt: Acme Haulage sends the same file again under another name. Why is it not read twice?
options:
  - Because its bytes have the same SHA-256 hash, so it is the same file
  - Because the second name ends in "-resent"
answer: Because its bytes have the same SHA-256 hash, so it is the same file
explanation: >-
  A name says nothing about the content. The same bytes under any name are one file; new bytes under the same name are
  a new version.
```

```question
id: pallet-exchange
prompt: The charge "Pallet exchange" is not in Acme Northern Freight's list of charges. What happens to the line?
options:
  - It is accepted as the charge "pallet exchange", so step 8.5 can find that nobody agreed it
  - It is quarantined, because the charge is not in the contract
answer: It is accepted as the charge "pallet exchange", so step 8.5 can find that nobody agreed it
explanation: >-
  The contract checks that a row can be read. Whether a fee was agreed is the rate card's question, and the answer is
  a dispute, not a quarantine.
```

```question
id: commit-first
prompt: A consumer commits each offset before it stores the event, and crashes between the two. What happens on the restart?
options:
  - The event is lost, because the restart starts after the committed offset
  - The event is read again and stored once
answer: The event is lost, because the restart starts after the committed offset
explanation: >-
  Store first, then commit: a crash then repeats an event, and a store keyed by event_id keeps it once.
```

## Hands-on

`main.py` holds the contracts' shapes and `load_contracts`, `Landing` and its `Entry`, `check_rows` and `read_invoice`, which use your functions, and `FakeConsumer` and `EventStore`. `common.py` holds what every capstone step shares: exact money, the invoice line, the quarantined row and the event. Write four functions, and read `test_main.py` first:

- `land(landing, path, source, landed_at)` lands a file once, by its hash.
- `contract_for(contract, header, landed_at)` picks the version in force and checks the header against it.
- `row_problem(row, accepted)` returns the first rule a row breaks.
- `consume(consumer, store)` stores each event, then commits its offset.

Press **Run tests**. Red at the start is normal.

**Then run it.** In a second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/81   # this step's folder: 81 is step 8.2
python main.py
```

It lands November's four arrivals as three files, shows each one's contract version and quarantine, and consumes the events through a crash: nine events kept, each once.

## Recap and next

Every file once, read by the version agreed when it landed, every row accepted or quarantined with its reason, and every event stored once through any crash. **Next:** step 8.3 reads Acme Euro Transport's invoices, which arrive as text, with one model step.
