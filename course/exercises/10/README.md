# Land each file once

## Concept

Module 0 leaves two things unsolved at the very start of the pipeline. Step 0.1 writes each source's contract down, and step 0.2 shows two of Acme Haulage's October invoice lines arriving again in a re-sent file, beside a new invoice, and the spreadsheet counting them twice. Nothing in Module 0 records which files arrived, so nothing can say "we already have this one". This step builds the first part of every pipeline in the course: a **landing area**, the one place where every file from a source is kept, once, exactly as it arrived, with a record of it. Lines repeated across files are Module 3's work; this step makes sure each file itself is landed once.

It is the first piece of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor) that the course builds: every later step reads files from the landing area, never from an email attachment or a shared folder.

October at acme-logistics, in the order the files reached the landing area (`arrivals.json`):

| When | File name | What it is |
|---|---|---|
| 2 November, 08:14 | `acme-haulage-2026-10.csv` | October's invoice file |
| 3 November, 09:02 | `acme-haulage-2026-10-resent.csv` | A second file: INV-7002 lines 1 and 2 again, and a new invoice, INV-7005, as step 0.2 shows |
| 5 November, 16:40 | `acme-haulage-2026-10.csv` | A corrected file: one amount changed from £1,204.50 to £1,104.50 |
| 6 November, 07:55 | `acme-haulage-2026-10.csv` | The first file again, from an old draft in the carrier's outbox |

One of the four arrivals is a copy under a name already landed, one is a correction with the same name as the file it corrects, and one is a new file whose name says "resent" though its bytes are new. The names cannot tell them apart. The bytes can.

## Theory

**Know a file by its bytes, not its name.** A carrier chooses its file names, and the same name can hold different contents (the correction) or the same contents again (the old draft), while a name that says "resent" can hold bytes never seen before. A **content hash** is a short fingerprint computed from every byte of a file: the same bytes always give the same hash, and changing a single byte gives a completely different one. [SHA-256](https://docs.python.org/3/library/hashlib.html), from Python's `hashlib`, gives 64 hexadecimal digits (0 to 9 and a to f). We write it as `sha256:` and the digits, so anyone reading the manifest knows which hash it is. Two files with the same SHA-256 hash can be treated as the same file: nobody has ever found two different files that share one.

**Hash the bytes as they arrived, before parsing.** It is tempting to read the CSV first and hash the rows, so that a file saved with Windows line endings (`\r\n` instead of `\n`) counts as the same file. Don't. The landing area keeps exactly what the source sent, so that a dispute months later can be settled with the original file, and the hash is the proof that it is the original. A hash taken after parsing depends on the parser: change the CSV reader and every hash changes, and two files that differ in quoting or in a trailing space look the same. Whether two different files hold the same rows is a question for Module 3, which removes copies of rows by their key.

**A manifest says what landed.** Each landed file gets one line in `manifest.jsonl` (JSON Lines: one JSON object per line), with:

| Field | What it holds |
|---|---|
| `name` | The file's name as the carrier sent it |
| `source` | The id of the contract it falls under, from step 0.1, such as `haulage-invoices` |
| `sha256` | The content hash |
| `size` | The size in bytes |
| `arrived_at` | When it arrived, with its offset from UTC (Coordinated Universal Time) |
| `version` | 1 for the first file with this source and name, 2 for the next one with new bytes, and so on |
| `stored_as` | Where the bytes are kept: `files/` and the 64 digits of the hash |

The bytes are stored under their hash, so the same bytes can only ever be stored once. The manifest lives on disk, not in memory: a pipeline that crashes and starts again reads the manifest it wrote, and still knows every file. The given `append_entry` replaces the manifest in one step: it writes the whole new manifest to a temporary file, makes sure it is on the disk, and renames it onto the old one, so a crash leaves the old manifest or the new one, never half a line. The bytes are stored before their entry is added, so a crash between the two leaves stored bytes with no entry, and landing the file again repairs it.

**Three outcomes for an arrival.**

- **New:** bytes never seen, under a name never seen. Store them, add an entry with version 1. October's file and the re-sent file are both new: the re-sent file repeats two lines of the first, but its bytes are new, and rows are Module 3's work.
- **New version:** bytes never seen, under a name already landed for this source. Store them, add an entry with the next version. The correction of 5 November is version 2.
- **Copy:** bytes already landed, whatever the name or the source. Store nothing and add no entry; return the entry that already holds them. The old draft of 6 November is a copy of version 1 of October's file.

**Which file to read.** For each source and name, read the entry with the highest version. The old draft that arrived last is a copy, so it never becomes the file to read: "the last file to arrive wins" would have read it, and lost the correction.

**Land once, so repeating is safe.** Landing the same bytes twice does nothing the second time. That is what makes the whole step safe to repeat after a crash, the same idea as the idempotency key in [course 1, step 4.5](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/48/README.md). [Course 5, step 1.4](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/16/README.md) hashes a golden set of test cases so that a change to it shows, and Module 4 of [Retrieval in the enterprise](https://github.com/IcodeNet/icode-course-fde-retrieval/blob/main/docs/course-plan.md) (course 4) hashes each paragraph of a document so that only changed paragraphs are processed again: the same tool, for tests and for documents.

**What the step does not do.** It reads no rows. Step 1.2 reads a landed file with an explicit schema, step 1.3 checks its rows against the contract, and step 1.4 notices when a source changes its layout.

## Check questions

```question
id: same-name-new-bytes
prompt: Acme Haulage sends acme-haulage-2026-10.csv on 2 November, then a file with the same name and one amount changed on 5 November. What should the landing area do with the second file?
options:
  - Ignore it, because a file with that name is already landed
  - Replace the first file with it, so that only one file has that name
  - Land it as version 2 of that name, and keep version 1 as it was
answer: Land it as version 2 of that name, and keep version 1 as it was
explanation: >-
  Its bytes are new, so it is new evidence: it is landed, and read instead of version 1. Version 1 stays, because a
  dispute may need to show what the carrier sent first. Knowing a file by its name alone would have ignored the
  correction.
```

```question
id: hash-before-parsing
prompt: Why does the landing area hash a file's bytes before it parses the CSV?
options:
  - Because hashing parsed rows is slower
  - Because the hash proves which exact file arrived, and a hash of parsed rows depends on the parser and hides differences such as line endings and quoting
  - Because a CSV file cannot be parsed before it is landed
answer: Because the hash proves which exact file arrived, and a hash of parsed rows depends on the parser and hides differences such as line endings and quoting
explanation: >-
  The landing area keeps exactly what the source sent. Whether two different files hold the same rows is a separate
  question, about rows, and Module 3 answers it by the rows' key.
```

```question
id: copy-after-correction
prompt: After the correction lands as version 2, the carrier's outbox sends the first file again. Which file should the pipeline read?
options:
  - The first file, because it arrived last
  - Version 2, because the file that arrived last is a copy of version 1 and adds no entry
  - Both, and add up their lines
answer: Version 2, because the file that arrived last is a copy of version 1 and adds no entry
explanation: >-
  Its bytes are already landed, so it is a copy. The file to read is the highest version of each source and name,
  not the latest arrival.
```

```question
id: why-a-manifest-on-disk
prompt: In your own words, why is the manifest a file on disk rather than a list in the program's memory?
answer: >-
  Because a pipeline stops and starts again: after a crash, a deployment or the next night's run. A list in memory is
  gone then, and the next run would land every file again as new. The manifest on disk lets every run know what is
  already landed, so landing a file a second time does nothing.
explanation: >-
  That is what makes landing safe to repeat. The test that lands the same file in two calls checks it: the second
  call reads the manifest the first one wrote.
```

## Hands-on

`main.py` holds the models (`Arrival`, `Entry`, `Landing`), `load_arrivals`, and `read_manifest` and `append_entry`, which read and add to the manifest. `sent-1.csv`, `sent-resent.csv` and `sent-2.csv` hold the bytes that arrived: the first file, the re-sent file and the correction. Write three functions, and read `test_main.py` first:

- `fingerprint(data)` returns `sha256:` and the 64 lowercase hexadecimal digits of SHA-256 over the bytes.
- `land(landing, name, source, data, arrived_at)` lands one file in the folder `landing`, once, and returns what happened: `new`, `new version` or `copy`, with the entry that holds the bytes.
- `files_to_read(entries)` returns the entry with the highest version for each source and name, in the order each first landed.

Press **Run tests**. Red at the start is normal; the two tests that check the given files pass from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/10   # this step's folder: 10 is step 1.1
python main.py
```

It lands the four arrivals into a fresh temporary folder, prints what happened to each, and prints the two files to read.

## Recap and next

Every file now lands once, known by its bytes, with a manifest that says what arrived, when, and which version to read. **Next:** step 1.2 reads a landed file without letting the reader guess what its columns hold.
