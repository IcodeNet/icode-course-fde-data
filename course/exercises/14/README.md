# The contract as code

## Concept

Step 1.2 reads every value as written and casts it by its kind, keeping every failure. Two questions are still open. Most of the contract is not checked yet: a field the contract requires can be empty, a service code can be one nobody agreed, and a row can repeat a key that an earlier row already has, the problem step 0.1 finds in a draft of Acme Haulage's file. And nothing decides what happens to a row that breaks a rule. A pipeline that drops it loses a charge without a record; a pipeline that loads it anyway puts a bad row in front of finance and, later, the model.

Acme Northern Freight's November file, `northern-2026-11.csv`, has 10 rows. Six of them break a rule of its contract, `northern-invoices` version v1, agreed with the carrier's accounts lead. This step turns that contract into code, checks every row against it, and splits the file in two: the rows that keep every rule, cast to their kinds, and a **quarantine table** that holds every rule every other row breaks.

## Theory

**A contract as code.** Step 0.1 writes the contract as a promise; here each part of the promise becomes a rule a test can run:

| Rule | The contract says | A row breaks it when |
|---|---|---|
| `required` | This field always has a value | The field is empty |
| `kind` | This field holds a count, money, a weight, a date | Its text does not fit, by step 1.2's `parse` |
| `allowed` | This field holds one of an agreed list, such as the service codes NA, ND and ST | Its value, as written, is not in the list |
| `key` | No two rows share these fields: the invoice number and the line number | An earlier row in the file has the same values |

Each field is checked in the order of the contract, and only its first broken rule is reported: an empty service code breaks `required`, and checking it against the list as well would only repeat the same news. The key rule comes last, because it compares the row with the ones before it. A row with an empty key field is not checked for its key: it already breaks `required`, and its key is unknown. The first row with a key keeps it, even if it breaks another rule, so a copy of a bad row is reported as a copy. Keys are compared the way a person reads them, as in step 0.1: the spaces at each end are removed, so ` 0007101` is invoice 0007101, and a value of a kind is compared as what it means, so line `01` is line 1. Leading zeros of a text field stay, because 0007101 and 7101 are different invoice numbers, and so does the case of letters. The given `key_value` does this for one value.

**Quarantine, never drop.** A row that breaks a rule is not deleted and not loaded. It goes to the quarantine table, one line per broken rule, with the file, the row number, the rule, the column, the value exactly as written and a message the source's owner can act on:

| row | rule | column | value | message |
|---|---|---|---|---|
| 3 | allowed | service | XD | XD is not one of NA, ND, ST |
| 6 | key | invoice_no, line_no | 0007101, 1 | the key is already on row 1 |
| 7 | required | account_no | | account_no is empty, and the contract requires it |
| 7 | kind | weight_kg | 1.5e3 | not a weight written in digits |

The quarantine is evidence of what the carrier sent and why it was not used. Someone fixes it at the source, the carrier sends a corrected file, step 1.1 lands it as a new version, and the load runs again. The messages are safe to show: they hold the value and the rule, never a stack trace, the idea of a safe error in [course 1, step 2.2](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/22/README.md), and every row, finding and contract is a Pydantic model as [course 1, step 2.1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/20/README.md) teaches.

**The counts must add up.** The load reports three numbers: rows read, rows accepted and rows quarantined. A row that breaks two rules has two lines in the quarantine table and counts **once** as quarantined, so that rows read is always rows accepted plus rows quarantined: 10 = 4 + 6. A load whose counts do not add up has lost or invented rows somewhere, and that is the first thing finance asks about. Module 7 builds control totals on the same idea, for money.

**Where this sits in production.** The rules come from the contract file, so changing the contract changes the checks without touching the code. Module 6 adds a severity and an owner to each check, and a gate that stops a whole load when too much of it is quarantined.

## Check questions

```question
id: drop-or-quarantine
prompt: Row 5 has the amount 12O.00. What does the load do with the row?
options:
  - Drops it, because it cannot be priced
  - Loads it with the amount empty
  - Sends it to the quarantine table with the rule, the column, the value as written and the file, and loads the other rows
answer: Sends it to the quarantine table with the rule, the column, the value as written and the file, and loads the other rows
explanation: >-
  Dropping it hides a charge without a record; loading it puts a line with no amount in front of finance. In
  quarantine it is evidence that the carrier can act on, and nothing is lost.
```

```question
id: counts-add-up
prompt: A file has 10 rows. One row breaks two rules and five rows break one each. What should the load report?
options:
  - 10 read, 4 accepted, 7 quarantined
  - 10 read, 4 accepted, 6 quarantined, with 7 lines in the quarantine table
  - 10 read, 3 accepted, 7 quarantined
answer: 10 read, 4 accepted, 6 quarantined, with 7 lines in the quarantine table
explanation: >-
  Rows are counted once, problems once each. Rows read is always rows accepted plus rows quarantined; a load whose
  counts do not add up has lost or invented a row.
```

```question
id: first-row-keeps-the-key
prompt: In another file, row 1 has the key (0007101, 1) and a service code nobody agreed. Row 6 has the same key and keeps every other rule. What happens to row 6?
options:
  - It is accepted, because row 1 is in quarantine
  - It is quarantined for the key rule, naming row 1, because the first row with a key keeps it whatever else it breaks
  - It replaces row 1
answer: It is quarantined for the key rule, naming row 1, because the first row with a key keeps it whatever else it breaks
explanation: >-
  Two rows claim to be the same invoice line, and only a person, with the carrier, can say which is right. Module 3
  handles corrections that replace a line by a written rule.
```

```question
id: why-one-rule-per-field
prompt: In your own words, why does an empty service code break only the required rule, and not the allowed rule as well?
answer: >-
  Because both lines would report the same fact: there is no service code. One clear reason per field tells the
  carrier exactly what to fix, and a second line about the same empty field would only make the quarantine longer and
  harder to read.
explanation: >-
  Each field reports its first broken rule. Different fields of the same row are all reported, so the carrier fixes
  the row in one go.
```

## Hands-on

`main.py` holds the `Field`, `Contract`, `Problem` and `Load` models, the contract `NORTHERN`, step 1.2's `parse`, `read_text`, `cast_value`, which casts one value of an accepted row, and `quarantine_table`, which turns the quarantine into a Polars table. Write two functions, and read `test_main.py` first:

- `row_problems(file, number, row, contract)` returns the rules that one row, read as text, breaks: each field's first broken rule, in the order of the contract's fields.
- `load(file, frame, contract)` checks every row, adds the key rule, and returns the accepted rows, cast, the quarantine and the three counts.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/14   # this step's folder: 14 is step 1.3
python main.py
```

It prints the counts and the quarantine table for November's file.

## Recap and next

Every row is now checked against its contract, and a row that breaks a rule is quarantined with its reasons, never dropped, with counts that add up. **Next:** step 1.4 checks the file's layout before any row is read, because in December Acme Northern Freight renames a column.
