# Late events: corrections, not silence

## Concept

**The goal of this step:** when an event arrives after its month has been reported, add a new version of the month's report that says what changed and why, so that the report finance has already seen stays exactly as it was, and the new numbers carry their reason.

Step 5.3 reports October once the watermark reaches its end, at 00:00 UTC on 4 November, and keeps every event that arrives after that apart, as **late**. One does: EV-016, the departure that ends a wait at DE21 9ZQ on 29 October, reaches acme-logistics on 6 November, after a week on a handset with no signal. It breaks the contract's promise of 72 hours, but it is real, and step 5.5 needs it to check a detention line. There are two quiet ways to handle it, and both are wrong.

`reported.json` holds what acme-logistics has sent finance so far: version 1 of October's report, with its counts and the ids of its 14 events. `events.jsonl` holds step 5.2's 16 events. Both are invented.

## Theory

**Dropping a late event hides money.** If a late event is thrown away, October's report says four departures forever, and the wait that EV-016 ends is never proven. A detention line for it looks unproven, and a carrier's fair charge is disputed, or a fee is approved without evidence.

**Changing the report in place hides the change.** If October's report is simply recomputed with EV-016, its departures go from 4 to 5 with no record. Finance has already used the first numbers. A person who compares the two sees a different number for the same month and no reason, and nobody can say which version a decision was based on. This is the same rule as a credit note in [step 3.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/30/README.md): a correction is a new record, never an edit of an old one.

**A correction is a new version.** So each month's report is kept as a list of **versions**. A sent version never changes: `Report` in `main.py` is frozen: Pydantic's [`frozen`](https://pydantic.dev/docs/validation/latest/api/pydantic/config/#pydantic.config.ConfigDict.frozen) setting makes a model "faux-immutable", refusing a new value for any field once the report is made, and its ids and changes are tuples, which cannot change either. Its `counts` is a dictionary, which a frozen model does not protect: `report.counts["departed"] = 99` still works, so code that reads a report must not write to it. A real pipeline stores each version in a table that is only ever added to. A late event adds the next version, which records:

| Field | Version 2 of October |
|---|---|
| `version`, `corrects` | 2, correcting 1 |
| `reported_at` | when the correction was made: 6 November, 12:00 UTC |
| `counts` | arrived 7, departed 5, signed 3 |
| `changes` | `departed: 4 to 5` |
| `reason` | which events, of what kind, for which consignment, when they happened and arrived, and when the month was reported |

`latest` gives the version to use now, the highest of each month, whatever order the versions are stored in. Every earlier version is still there, so "what did finance see on 5 November?" has an answer.

**A correction must be safe to repeat.** The late event can come again: step 5.1's consumer stores at-least-once, and a correction job can run twice. So `correct` compares the late events with the ids the latest version already holds: an event already there changes nothing, two copies of one event count once, and a month with nothing new gets no new version. Running `correct` twice gives the same reports as running it once.

**Only a reported month can be corrected.** An event whose month has not been reported yet is not late. It is counted when the month closes, as step 5.3 does, so `correct` refuses it instead of making a version 2 of a report that never had a version 1.

**What the step does not do.** It does not decide which late events are worth a correction; every one is, because each one is evidence. It does not tell finance; a real pipeline sends the new version, or a notice that one exists, to the people who use the report. Module 6 records the lineage of every number, so a version can also say which file and rule produced it.

## Check questions

```question
id: why-not-drop
prompt: EV-016 arrives after October was reported. What goes wrong if it is dropped?
options:
  - Nothing, because it broke the contract's 72-hour promise
  - The wait it ends is never proven, so a detention line that it backs looks unproven
  - October's report is sent twice
answer: The wait it ends is never proven, so a detention line that it backs looks unproven
explanation: >-
  A late event breaks the promise but is still evidence. Step 5.5 checks detention lines against departures, and a
  dropped departure turns a fair charge into a dispute.
```

```question
id: why-not-in-place
prompt: Why is October's report not simply recomputed with EV-016?
options:
  - Because recomputing is slow
  - Because finance has already used version 1, and a number that changes with no record leaves nobody able to say what changed, when or why
  - Because the counts would be wrong
answer: Because finance has already used version 1, and a number that changes with no record leaves nobody able to say what changed, when or why
explanation: >-
  The new counts are right; the problem is the missing record. A new version keeps the old one and says what changed
  and why.
```

```question
id: repeat-correction
prompt: correct runs twice with EV-016, once on 6 November and again on 9 November. How many versions of October are there afterwards?
options:
  - Three, one per run plus the first
  - Two, because on the second run version 2 already holds EV-016, so nothing is new
  - One, because the second run undoes the first
answer: Two, because on the second run version 2 already holds EV-016, so nothing is new
explanation: >-
  Events are compared by id with the latest version. A correction that is safe to repeat matters because the stream
  delivers at-least-once.
```

```question
id: not-reported-not-late
prompt: In your own words, why does correct refuse a late event for a month that has no report yet?
answer: >-
  Because an event is late only for a month that has already been reported. For a month that is still open, the
  event simply counts when the month closes, so a correction would be a second version of a report that was never
  sent, and would hide a mistake in whatever called correct.
explanation: >-
  Refusing keeps the two paths apart: on-time events go into the first report, late events into corrections.
```

## Hands-on

`main.py` holds `Event`, `Report` (frozen), `load_events`, `load_reported`, `KINDS` and step 5.2's `period`. Write two functions, and read `test_main.py` first:

- `latest(reports)` gives the highest version of each month's report.
- `correct(reports, late, now)` returns every report unchanged, then one new version for each month whose late events are new to it.

Press **Run tests**. Red at the start is normal; the test of the given reports passes from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/56   # this step's folder: 56 is step 5.4
python main.py
```

It prints version 1 of October as finance saw it, then version 2, with `departed: 4 to 5` and the reason.

## Recap and next

A late event now adds a correction, with what changed and why, and every version finance has seen is kept. **Next:** step 5.5 builds each visit from its arrival and departure, and checks every detention line against them.
