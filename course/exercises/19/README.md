# Recap: what we learned

Module 1 builds the front door of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor): every file from a carrier lands once, is read without guessing, is checked row by row against its contract, and is refused when its layout changes without an agreement. Module 0 shows a check resting on a file read twice and rows nobody checked; after this module, neither can happen without a record. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 1.1 · Land each file once

- **The problem.** Carriers send the same file again, and a corrected file under the same name. (Files under new names that repeat lines already landed are Module 3's work, which removes copies of lines by their key.) File names cannot tell a copy from a correction, so a pipeline that knows files by name either counts a copy twice or ignores a correction.
- **Our approach.** Know a file by the SHA-256 hash of its bytes, taken before any parsing. Store the bytes once, under their hash, and record each landed file in a manifest on disk, replaced in one step so a crash never leaves half a line: name, source, hash, size, arrival time and version. The same bytes again are a copy; new bytes under a known name are the next version; the file to read is the highest version of each name.
- **In production?** Yes. The landing area is usually object storage, such as a cloud bucket, with the manifest in a table, and nothing may write to the landing area except the landing job. Files are kept for as long as the customer's retention rules say (Module 7), because a dispute needs the original.

### 1.2 · Read with an explicit schema

- **The problem.** Polars and pandas guess each column's type. They turn invoice number 0007012 into 7012 and accept 1.5e3 as a weight, and pandas reads the service code NA as a missing value, all without a warning.
- **Our approach.** Read every column as text (`infer_schema=False` and `null_values=[""]` in Polars; `dtype=str`, `keep_default_na=False`, `na_values=[""]` and `skip_blank_lines=False` in pandas), so that an empty field, quoted or not, is missing in both and both count the same rows. Then cast each value by the contract's kind with a strict parser. A value that does not fit, or is too large for its column, becomes empty in the row and a failure with its row, column, value and reason; an empty value stays missing and is not a failure.
- **In production?** Yes, and the casting rules live with the contract. Teams also write the cast as a typed schema for the whole table in their tool of choice (Polars, a dbt model contract in Module 4, or a warehouse table), and still keep the failures.

### 1.3 · The contract as code

- **The problem.** The contract says which fields are required, which codes are agreed and which fields form the key, and nothing checks it. A pipeline either drops a bad row with no record or loads it.
- **Our approach.** Turn each promise into a rule: required, kind, allowed and key. Check every row, report each field's first broken rule, compare keys the way a person reads them (spaces at each end removed, line 01 as line 1), and send every row that breaks a rule to a quarantine table with the file, row, rule, column, value and message. Count rows, not problems, so that rows read is always rows accepted plus rows quarantined.
- **In production?** Yes. The quarantine goes back to the source's owner with the messages, a corrected file is landed as a new version, and the load runs again. Module 6 adds severities, owners and a gate that stops a load when too much of it is quarantined.

### 1.4 · Schema drift

- **The problem.** A carrier renames a column and adds another. A strict reader stops with a confusing error; a lenient one reads the renamed column as empty, and every line matches nothing.
- **Our approach.** Compare the header with each version of the contract before reading a row: columns added, columns missing, and a rename as one of each, for the owner to confirm. Agree a new version that maps the new layout to the same fields, with the dates it is in force, and read each file with the version in force when it landed whose columns match exactly. Refuse any other file, saying what changed.
- **In production?** Yes. The versions live in a file or a schema registry (a shared service that stores each version of a data layout) that both sides can read, a change to it is reviewed like code, and the refusal opens a ticket for the source's owner. Every loaded row carries its contract version, for lineage in Module 6.

## Check questions

```question
id: recap-copy-or-version
prompt: Two files arrive under the name acme-haulage-2026-11.csv, a day apart, and their SHA-256 hashes differ. What are they?
options:
  - A copy, because they have the same name
  - Version 1 and version 2 of that name, and version 2 is the one to read
  - The same file, because they come from the same carrier
answer: Version 1 and version 2 of that name, and version 2 is the one to read
explanation: >-
  Different hashes mean different bytes. The same name with new bytes is a new version; both are kept, and the
  highest version is read.
```

```question
id: recap-guess-or-contract
prompt: Which reading of a carrier's file can a finance team trust?
options:
  - One where the library guesses each column's type, because it is faster
  - One where every column is read as text, then cast by the contract, with every value that does not fit kept as a failure with its reason
  - One where values that do not fit are left empty, so the load never fails
answer: One where every column is read as text, then cast by the contract, with every value that does not fit kept as a failure with its reason
explanation: >-
  The contract, not the library, knows that an invoice number is text. A failure kept with its reason can be fixed at
  the source; an empty value hides it.
```

```question
id: recap-refuse-or-load
prompt: A file lands in a layout that no version of its contract describes. What does the pipeline do?
options:
  - Loads the columns that match and leaves the others empty
  - Refuses the file, says what was added and what is missing against each version in force, and waits for a new version agreed with the source's owner
  - Changes the contract to match the file
answer: Refuses the file, says what was added and what is missing against each version in force, and waits for a new version agreed with the source's owner
explanation: >-
  Only the owner can say what a renamed or new column holds. The contract changes by agreement, with a date, never
  by the reader.
```

```question
id: recap-counts
prompt: In your own words, why must rows read always equal rows accepted plus rows quarantined?
answer: >-
  Because every row the carrier sent must end up somewhere that someone can see: loaded, or in quarantine with a
  reason. If the counts do not add up, rows were lost or counted twice, and no total built on the load can be trusted.
explanation: >-
  It is the smallest control total. Module 7 builds the same idea for money, at every stage of the pipeline.
```

## Further reading

- [Python: hashlib](https://docs.python.org/3/library/hashlib.html), SHA-256 and the other secure hashes in the standard library
- [Polars: read_csv](https://docs.polars.io/api/python/stable/reference/api/polars.read_csv.html), including `infer_schema` and `schema_overrides`
- [pandas: read_csv](https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html), including `dtype`, `na_values` and `keep_default_na`
- [Course 1, step 4.5: safe to repeat with an idempotency key](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/48/README.md), the idea behind landing a file once
- [Course 5, step 1.4: a versioned set, checked against every prompt](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/16/README.md), a content hash and versions for a golden set

**Next:** Module 2 makes every amount and weight exact: [money in whole pence with its currency](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/20/README.md) (step 2.1), [exchange rates on the right date](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/22/README.md) (step 2.2), [chargeable weight](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/24/README.md) (step 2.3), [the rate card as data](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/26/README.md) (step 2.4), and [the agreed price of each line](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/28/README.md) (step 2.5).
