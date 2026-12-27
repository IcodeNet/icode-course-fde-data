# Schema drift

## Concept

Step 1.3 checks every row against the contract, assuming one thing it never checks: that the file has the columns the contract names. In December, Acme Northern Freight's new invoicing system renames `consignment_ref` to `shipment_ref` and adds a column, `co2_kg`, each line's carbon dioxide emissions in kilograms. Nobody at acme-logistics changed anything, and the pipeline breaks in one of two ways. A strict reader stops with a confusing error about a missing column. A lenient one is worse: it reads `consignment_ref` as a column that is simply empty on every row, so every line matches no shipment, and nothing says why.

A change to a source's layout that nobody announced is **schema drift**. This step finds it before the load, from the file's header alone, and reads each file with the version of the contract that describes it.

## Theory

**Drift, from the header.** Compare the file's header with the columns one version of the contract names:

- **Added:** a column in the file that the version does not have, such as `co2_kg`.
- **Missing:** a column of the version that the file does not have.
- **Renamed:** shows as one missing and one added: `consignment_ref` missing, `shipment_ref` added. A program cannot know that it is a rename: the new column might hold something else. Only the source's owner can say.

Names are compared exactly as written, because `Amount` and `amount` are different headers to every reader. The order of the columns is not drift: every column is read by its name. A header that names one column twice is drift too: Polars renames the second `amount` to `amount_duplicated_0`, so the refusal names a column the carrier never wrote, and that name is the sign to look for.

**A new version, agreed with the owner.** Drift is not fixed by changing the reader. It is fixed by agreeing a new **version** of the contract with the source's owner, here the carrier's accounts lead, and writing it down in `contract.json`:

| Version | In force for files landed | Columns |
|---|---|---|
| v1 | from 1 January 2026, until 15 December 2026 | `invoice_no`, `line_no`, `consignment_ref`, `weight_kg`, `amount` |
| v2 | from 1 December 2026, with no end yet | `invoice_no`, `line_no`, `shipment_ref` (the field `consignment_ref`), `weight_kg`, `amount`, `co2_kg` |

Each version maps a column of the file to a field of the contract, so `shipment_ref` in a v2 file is read as the field `consignment_ref`, and every later step sees one name. The two versions overlap for two weeks, because a carrier does not move every system on the same day. Times are in UTC; a version applies from its first moment (`valid_from`) and no longer applies at `valid_to`.

**Which version reads a file.** The version that was in force when the file **landed**, from step 1.1's manifest, and whose columns match the file's header exactly. When two fit, the one that started later. When none fits, the file is **refused**: nothing is loaded, and the refusal says what changed against each version in force, so the conversation with the owner can start at once:

```text
no version of northern-invoices describes this layout for a file landed 20 November 2026 09:00 UTC
(against v1: missing consignment_ref; new shipment_ref, co2_kg). Agree a new version with
Accounts lead, Acme Northern Freight before loading it.
```

That file has v2's layout, and it landed before v2 was in force. Reading it with v2 anyway would apply an agreement to a file sent before anyone agreed it, and the dates in the contract would mean nothing. A file in v1's layout landed on 4 January is refused too: v1 ended on 15 December.

**Every row says which version read it.** The prepared table has the contract's field names, in the version's order, and a last column, `contract_version`. Module 6 records that as part of each number's lineage, the answer to "which file, row, contract version and rule produced this number?".

**Never an empty column.** Renaming by the version selects each column by name. A column the file does not have is an error (Polars' `ColumnNotFoundError`), never a column of nulls. The lenient reader in the Concept is exactly the column of nulls.

## Check questions

```question
id: rename-or-two-changes
prompt: A file's header has shipment_ref where the contract has consignment_ref. What can the pipeline say on its own?
options:
  - That consignment_ref was renamed to shipment_ref, so it can read it as consignment_ref
  - That consignment_ref is missing and shipment_ref is new, which may be a rename that only the source's owner can confirm
  - Nothing, because the order of the columns changed
answer: That consignment_ref is missing and shipment_ref is new, which may be a rename that only the source's owner can confirm
explanation: >-
  A new column with a similar name might hold something else. The owner confirms it, and the new version of the
  contract maps shipment_ref to the field consignment_ref.
```

```question
id: version-by-landing-time
prompt: A file in v2's layout landed on 20 November. v2 is in force from 1 December. What happens?
options:
  - It is read with v2, because its columns match v2
  - It is refused, because no version in force when it landed describes its layout
  - It is read with v1, with the missing column left empty
answer: It is refused, because no version in force when it landed describes its layout
explanation: >-
  A version applies to files landed while it is in force. Reading the file with v2 applies an agreement to a file sent
  before it was agreed; reading it with v1 loses every consignment reference.
```

```question
id: overlap
prompt: On 5 December, one file arrives in v1's layout and one in v2's. Which versions read them?
options:
  - v2 reads both, because it is the newer version
  - v1 reads the v1 file and v2 the v2 file, because both versions are in force and each matches its own layout
  - Both are refused while the versions overlap
answer: v1 reads the v1 file and v2 the v2 file, because both versions are in force and each matches its own layout
explanation: >-
  The overlap gives the carrier time to move over. A version is chosen by its layout and the landing time together.
```

```question
id: why-refuse
prompt: In your own words, why is refusing a whole file better than loading the columns that do match?
answer: >-
  A layout nobody agreed means nobody knows what its columns hold: a renamed column may be missing from every row, a
  new column may change the meaning of another. Loading part of it puts rows in front of finance that look complete
  and are not. Refusing it says exactly what changed, and nothing wrong is loaded while the owner and the engineer
  agree a new version.
explanation: >-
  Drift found at the door costs one conversation. Drift found in a report costs a month of wrong numbers.
```

## Hands-on

`main.py` holds the `Version`, `Contract`, `Drift` and `Refused` models, `load_contract` (the versions in `contract.json`), `read_text`, `in_force`, which says whether a version applies to a file landed at a given time, `describe`, and `prepare`, which puts your functions together. `northern-2026-11.csv` is in v1's layout, `northern-2026-12.csv` in v2's, and `northern-2026-12-draft.csv` in a layout nobody agreed. Write three functions, and read `test_main.py` first:

- `drift(header, version)` returns the columns the header adds, in the header's order, and the ones it is missing, in the version's order.
- `version_for(header, landed_at, versions)` returns the version in force when the file landed whose columns match the header exactly, the latest if more than one, or `None`.
- `apply_version(frame, version)` renames each column to its field, in the version's order, and adds `contract_version`.

Press **Run tests**. Red at the start is normal; the test of the given versions passes from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/16   # this step's folder: 16 is step 1.4
python main.py
```

It prepares four arrivals: a v1 file during the overlap, a v2 file that landed too early, the same v2 file in January, and the draft nobody agreed.

## Recap and next

A changed layout is now found from the header before any row is read, every file is read with the version of the contract that was agreed for it, and a layout nobody agreed is refused with what changed. **Next:** the recap of Module 1.
