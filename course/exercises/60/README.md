# Lineage on every number

## Concept

**The goal of this step:** make every priced line carry where it came from (the file, the row in that file, the contract version it was read under, and the version of the rule that priced it), so that "where did this number come from?" has an answer in one call, for any number finance sees.

**The goal of Module 6.** Modules 1 to 5 produce lines that are landed once, typed, priced exactly, matched without multiplying money and backed by events. Two things are still missing before any of it reaches finance or an AI step. Nobody can yet say where a number came from, and nothing stops a bad load. This module adds **lineage** to every number (6.1), runs **quality checks** with a severity and an owner on every load (6.2), watches each source's **freshness and volume** (6.3), and puts a **quality gate** in front of the AI step (6.4). They are the trust part of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor) that Module 8 builds.

[Step 0.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/01/README.md)'s terms table gives the example: "This £90.00 overcharge comes from row 5 of the October file, priced by rate card v3". Here the number is real. Acme Haulage's first October file bills INV-7002 line 1 at £1,204.50, and the rate card's tier for its 2,400 kg is £1,104.50: £100.00 over ([step 0.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/02/README.md)'s story test finds the same difference). Finance will ask which file, which row, which shipment and which prices.

| File | What it holds |
|---|---|
| `acme-haulage-2026-10.csv` | The first October invoice file, as step 0.2 reads it: 11 lines |
| `shipments.csv` | acme-logistics' shipments, one row per consignment, as in step 0.2 |
| `rate_card.json` | [Step 2.5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/28/README.md)'s October rate card; its `version`, `2026-10`, is the pricing rule's version |

All three are invented.

## Theory

**Lineage is added where the row is read, and never later.** A row's place in its file is known only while it is being read: after a filter, a sort or a join, the order is gone. So the given loaders call `with_lineage` first, before anything else, and it adds three columns: the file's name, the row's place among the data rows (1 for the first row after the header; in a spreadsheet, which counts the header as row 1, row 4 is on line 5), and the contract version the file was read under ([step 1.4](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/16/README.md) reads each file with the version in force). Each side's columns carry its name, `line_` or `shipment_`, because a join puts both sides in one row, and two columns called `row` would collide: Polars renames the second to `row_right`, and code that selects `row` silently gets the line's row for both.

**A join must keep both sides' lineage.** A priced line's agreed price comes from the shipment's weight, so the shipment row is part of where the number came from. `priced` joins the delivery lines to the shipments, as [step 3.3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/34/README.md) does, and keeps all six lineage columns. A select that keeps only the columns it needs for the price drops the shipment's lineage, and the number can no longer be explained: the most common way lineage is lost.

**The rule has a version too.** The same line priced by another rate card gives another number. So each priced line carries `rule_version`, the version of the rule that priced it, taken from the rule passed in on this run. A version written into the code, or kept from the first run, says "2026-10" after the card has changed, and the lineage is then wrong in a way nobody can see.

**One call answers the question.** `trace(priced, "INV-7002", 1)` gives the difference, both rows with their files and contract versions, and the rule version, in one record:

> INV-7002 line 1 differs by 10000 pence: row 4 of acme-haulage-2026-10.csv (haulage-invoices v1), row 3 of shipments.csv (shipments v2), priced by rate card 2026-10.

A line that was not priced (a detention line, a line in euros, a line that matches no shipment) cannot be traced here, and `trace` says so instead of returning another line's lineage.

**What the step does not do.** It traces the priced delivery lines only; [Module 3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/30/README.md) keeps the unmatched lines, [Module 2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/20/README.md) converts euros and [Module 5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/50/README.md) checks detention, and each of those would carry the same columns. It keeps lineage as columns beside the value, which is enough for one pipeline. A team with many pipelines also keeps a lineage system, which records which job read and wrote which table; that names the tables a number came from, and columns like these still name the row.

## Check questions

```question
id: where-added
prompt: Why does with_lineage run first, as the file is read, and not after the join?
options:
  - Because Polars cannot add columns after a join
  - Because a row's place in its file is known only while it is read; after a filter, a sort or a join the order is gone
  - Because lineage columns slow the join down
answer: Because a row's place in its file is known only while it is read; after a filter, a sort or a join the order is gone
explanation: >-
  Row 4 of the file is a fact about the file, not about the frame later on. Record it while it is still true.
```

```question
id: join-loses
prompt: priced selects only invoice_no, line_no and the amounts after the join. What is lost?
options:
  - Nothing, because the line's row is enough
  - The shipment's file, row and contract, so the agreed price, which comes from the shipment's weight, can no longer be explained
  - The rule version
answer: The shipment's file, row and contract, so the agreed price, which comes from the shipment's weight, can no longer be explained
explanation: >-
  A number made from two rows needs both rows' lineage. Dropping one side in a join is the most common way lineage is
  lost.
```

```question
id: rule-version
prompt: The rate card changes to version 2026-10-b and the lines are priced again. What should rule_version say on the new rows?
options:
  - 2026-10, the version of the first run
  - 2026-10-b, the version of the rule that priced them on this run
  - Nothing, because the rule is not a file
answer: 2026-10-b, the version of the rule that priced them on this run
explanation: >-
  The rule is part of where the number came from. A version kept from the first run makes the lineage look complete
  and point at the wrong prices.
```

```question
id: why-prefix
prompt: In your own words, why are the lineage columns named line_row and shipment_row instead of row on both sides?
answer: >-
  Because a join puts both sides in one row. Two columns with the same name collide: Polars renames the second one
  with a suffix, and code that reads row gets the line's row for both, so the shipment's lineage is silently wrong or
  lost. Naming each side keeps both.
explanation: >-
  Lineage that survives every step must be designed for the joins it will go through.
```

## Hands-on

`main.py` holds `Tier`, `Rule`, `Lineage`, `normalise_ref` and `to_minor` from Modules 2 and 3, `load_rule`, `tier_price`, the loaders (which call your `with_lineage`) and `LINEAGE_COLUMNS`. Write three functions, and read `test_main.py` first:

- `with_lineage(frame, side, file, contract)` adds the file, the row and the contract version, named for the side.
- `priced(lines, shipments, rule)` prices the delivery lines that match a shipment and keeps both sides' lineage and the rule's version.
- `trace(priced, invoice_no, line_no)` gives one priced line's lineage, or says it was not priced.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/60   # this step's folder: 60 is step 6.1
python main.py
```

It prints the four priced lines with their rows, then the lineage of INV-7002 line 1's £100.00 overcharge in one sentence.

## Recap and next

Every priced line now says which file, row, contract version and rule produced it, and one call traces it back. **Next:** step 6.2 checks each load before anyone uses it: quality checks with a severity and an owner.
