# A quality gate before any AI step

## Concept

**The goal of this step:** put a gate between the loads and the AI step, so that a load that failed a stop check is never read, and the AI step reads the newest load that **passed**, named by its version, whatever else has landed since.

Step 6.2 decides each load's outcome and step 6.3 watches each source. Neither stops anything: the next step still reads "the latest load". Now that is January's load, which arrived empty; before it, December's first file, with a line sent twice, a reference missing and a currency nobody agreed. An AI step that reads either answers as confidently as on a good load, which is the problem this course starts from ([step 0.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/02/README.md)).

`loads.json` holds Acme Haulage's loads as they landed, with when each landed: step 6.2's four recorded loads, and version 2 of December's file, which the carrier sent on 6 January after version 1 was stopped. `checks.json` is step 6.2's. Both are invented.

## Theory

**The gate runs on every load, as it lands, and keeps a record.** `admit` runs step 6.2's checks on a load and records the result: the load's name and version, when it landed, its outcome, whether it passed, and one reason per failed check. A load passes unless a stop check failed; a load that only warns passes, and its warnings go with it, so a person can still see why November's £12,500.00 line was let through. The record is kept for every load, passed or not, so the question "why did the AI step not read December's first file?" has an answer.

**The AI step reads by name, never "the latest".** `ai_input` gives the name of the load the AI step reads: the newest load, by when it landed, among those that **passed**. On these loads that is `acme-haulage-2026-12 v2`. "The newest load" would be January's, which stopped. Before the carrier sent December's version 2, it would have been November's, which only warned. Because the AI step is given a name and a version, every answer it gives can say which load it read, and step 6.1's lineage starts from there.

**When nothing has passed, the AI step gets nothing.** If no load has passed, `ai_input` refuses instead of handing over a stopped load, or an empty answer that looks like "no overcharges". A missing input is a failure to report, not a reason to read what is there.

**The same idea as a gate in CI, applied to data.** [Course 5's step 3.4](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/36/README.md) gates a change to the AI system on its evals, before it is merged. This gate checks the data the system reads, before the model sees it. A team needs both: a good model on a bad load is still wrong, and so is a bad model on a good load.

**What the step does not do.** It gates one table, by the outcome of step 6.2's checks; a real gate also waits for step 6.3's freshness, and may require every table a run reads to have passed together. It records its decisions in memory; a real pipeline writes them to a table, with the time, beside the loads. It does not let a person override a stop, and neither does course 5: in [its step 3.4](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/36/README.md) a gate-policy owner may accept an inconclusive result, with a recorded reason, and "An override never lets a block through". When two passed loads landed at the same moment, `ai_input` takes either; a real gate breaks the tie by a written rule, such as the higher version.

## Check questions

```question
id: newest-passed
prompt: The newest load is January's, which arrived empty and stopped. Which load does the AI step read?
options:
  - January's, because it is the newest
  - acme-haulage-2026-12 v2, the newest load that passed the gate
  - None, because the newest load stopped
answer: acme-haulage-2026-12 v2, the newest load that passed the gate
explanation: >-
  The gate does not stop the AI step; it stops a bad load from reaching it. The newest load that passed is still a
  good input.
```

```question
id: warn-passes
prompt: November's load failed only a warn check. Does it pass the gate?
options:
  - No, because a check failed
  - Yes, because only a failed stop check stops a load, and its warning is kept among the reasons
  - Only if a person approves it first
answer: Yes, because only a failed stop check stops a load, and its warning is kept among the reasons
explanation: >-
  The severity agreed in step 6.2 decides. A warning goes with the load so that a person can still see it.
```

```question
id: nothing-passed
prompt: No load has passed the gate. Why does ai_input refuse instead of returning the newest load?
options:
  - Because the AI step would crash on a stopped load
  - Because a stopped load or an empty answer looks like a real input, so the AI step would report on bad data, or report "no overcharges", as if it were true
  - Because LookupError is faster
answer: Because a stopped load or an empty answer looks like a real input, so the AI step would report on bad data, or report "no overcharges", as if it were true
explanation: >-
  A missing input must be visible. Refusing makes the failure reach a person instead of hiding it in the AI step's
  answer.
```

```question
id: why-by-name
prompt: In your own words, why is the AI step given a load's name and version instead of being told to read "the latest"?
answer: >-
  Because "the latest" changes whenever a load lands, whether it passed or not, so the AI step could read a stopped
  load. A name and version is the load the gate passed, and it is recorded, so every answer the AI step gives can say
  exactly which load it read, and that load's lineage and checks can be looked up.
explanation: >-
  Naming the input is what ties the AI step's answers to evidence about the data under them.
```

## Hands-on

`main.py` holds step 6.2's `Check`, `Result`, `Report`, `load_checks`, `to_minor`, `run_check` and `run_checks`, with `Landed`, `Admission` and `load_landed`. Write two functions, and read `test_main.py` first:

- `admit(landed, checks)` runs the checks on one load and records whether it passed the gate, and why.
- `ai_input(admissions)` gives the name of the newest load that passed, or refuses if none has.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/66   # this step's folder: 66 is step 6.4
python main.py
```

It prints each load's outcome with its reasons, then the load the AI step reads: `acme-haulage-2026-12 v2`.

## Recap and next

A load that fails a stop check never reaches the AI step, and the AI step reads a named load that passed. **Next:** the recap of Module 6.
