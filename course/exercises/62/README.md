# Quality checks as code

## Concept

**The goal of this step:** run a set of agreed quality checks on every load of Acme Haulage's invoice lines, each with a severity that says what a failure does (warn, or stop the load) and an owner who answers for it, so that a bad load is caught, named and sent to the right person before anyone uses it.

Step 6.1 says where every number came from. It does not say whether the load it came from was fit to use. [Step 1.3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/14/README.md) checks each row against its contract as it is read, and quarantines the rows that fail. Some problems only show on the load as a whole: more lines without a reference than anyone agreed, the same line twice, an amount so far outside the usual that a person should look. [Step 0.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/01/README.md)'s terms table names the first: "Every invoice line has a consignment reference; the load stops if one in a hundred has none".

| File | What it holds |
|---|---|
| `checks.json` | The four checks agreed for Acme Haulage's invoice lines, each with its kind, columns, severity and owner |
| `loads.json` | Four recorded loads: October's first file (11 lines), November's (6), December's (6), and January's, which arrived empty |

All of it is invented.

## Theory

**Four kinds of check.** Each answers one question about the whole load:

| Kind | The question | Here |
|---|---|---|
| Completeness | Is the field filled in on enough rows? | Fewer than one row in a hundred may have no consignment reference |
| Validity | Is each value one that is agreed? | The currency is `GBP` or `EUR`, exactly as written |
| Uniqueness | Does each key appear once? | One row per carrier, invoice and line |
| Range | Is each value within the bounds? | No amount over £10,000.00 either way |

A check is data, in `checks.json`, not code: adding one, or changing a limit, is a reviewed change to a file that its owner can read. A value of only spaces is empty, as in step 1.3. Uniqueness lists every row of a repeated key, the first one too, because a person cannot tell which copy is right. Range counts a value that is not an amount at all, such as `4,35`, as breaking it.

**A completeness limit is a share, and the boundary is part of it.** "The load stops if one in a hundred has none" means a share of 0.01 or more fails: 1 missing in 100 rows stops the load, 1 in 200 does not. Writing the limit as a share, with the side the boundary falls on, is what makes it a rule a test can check.

**Severity: what a failure does.** A **stop** check is one whose failure would mislead finance (a line counted twice, a currency nobody agreed): the load stops and nothing after it reads the load. A **warn** check is one where a person should look, but the load can go on: a £12,500.00 line may be right. The report's outcome is `stop` if any stop check failed, `warn` if only warn checks did, and `pass` otherwise. This is the same choice as dbt's test [severity](https://docs.getdbt.com/reference/resource-configs/severity) in [step 4.4](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/46/README.md), made for a whole load.

**Owner: who answers.** Every check names the person who agreed it and acts on it: the carrier's accounts lead for what the carrier sends, acme-logistics' head of finance for what finance relies on. A failure goes to them with the rows, instead of to whoever happens to read a log.

**An empty load proves nothing.** "No row breaks the rule" is true of a load with no rows, so a check written that way passes January's empty load. Every check here fails on an empty load instead, with that reason. Whether a load should have had rows, and how many, belongs to the source's contract: step 6.3 checks it.

**Tested on recorded loads.** The tests run every check on loads as they were landed, so each failure is a known row in a known file, and the checks themselves are tested, not only the data. When a new kind of problem turns up in production, its load is recorded and added, with the outcome it should have.

**What the step does not do.** It checks one table. It does not stop the load by itself: step 6.4's gate reads the outcome. It names a person, but does not send them anything; a real pipeline sends the report to each owner.

## Check questions

```question
id: empty-load
prompt: January's load has no rows. Why does every check fail on it instead of passing?
options:
  - Because an empty file cannot be read
  - Because "no row breaks the rule" is true of no rows at all, so a passing check on an empty load proves nothing
  - Because an empty load is always late
answer: Because "no row breaks the rule" is true of no rows at all, so a passing check on an empty load proves nothing
explanation: >-
  A check that passes vacuously lets an empty load through as if it were good. Whether rows were due is the source's
  contract, which step 6.3 checks.
```

```question
id: severity
prompt: November's load has one line of £12,500.00 and passes every other check. What is its outcome?
options:
  - stop, because a check failed
  - warn, because only the range check failed and its severity is warn
  - pass, because the amount is valid
answer: warn, because only the range check failed and its severity is warn
explanation: >-
  The severity says what a failure does. A large amount may be right, so a person looks and the load goes on.
```

```question
id: one-in-a-hundred
prompt: The completeness limit is a share of 0.01. A load of 100 lines has one with no reference. Does it pass?
options:
  - Yes, because one is only one percent
  - No, because a share of 0.01 reaches the limit, so the check fails and the load stops
  - It depends on the owner
answer: No, because a share of 0.01 reaches the limit, so the check fails and the load stops
explanation: >-
  "Stops if one in a hundred has none" puts the boundary on the failing side. One in 200 passes.
```

```question
id: why-owner
prompt: In your own words, why does every check name an owner?
answer: >-
  Because a failure needs someone who can fix it or decide about it. The owner agreed the check, knows whether a
  failure is real, and is the one told, with the rows, so the problem goes to the carrier's accounts lead or to
  finance instead of sitting in a log nobody reads.
explanation: >-
  A check without an owner is a message without a reader.
```

## Hands-on

`main.py` holds `Check`, `Result`, `Report`, `load_checks`, `load_recorded` and `to_minor`. Write two functions, and read `test_main.py` first:

- `run_check(check, rows)` runs one check on a whole load and lists the rows that break it.
- `run_checks(load, checks, rows)` runs every check and gives the load's outcome: pass, warn or stop.

Press **Run tests**. Red at the start is normal; the test of the given checks passes from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/62   # this step's folder: 62 is step 6.2
python main.py
```

It prints each recorded load's outcome, and every failed check with its rows and owner.

## Recap and next

Every load is now checked as a whole, and each failure says how serious it is and who answers for it. **Next:** step 6.3 asks the questions these checks cannot: did the source send its load on time, and with as many rows as it should?
