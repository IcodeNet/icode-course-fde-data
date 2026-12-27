# Recap: what we learned

Module 0 sets the goal of the course, the first version of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor), and shows the problem it solves: a check can give a confident answer on data that is not ready, because rows arrive twice, references match nothing, currencies are mixed and events arrive late. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 0.1 · Start here: the goal, the terms and the path

- **The problem.** Each source sends data its own way, and nobody has written down what it promises. The terms for what comes next (batch, stream, contract, schema, key, join, event time, late event, lineage, quality check, reconciliation, personal data) are easy to mix up.
- **Our approach.** One table of terms with an example of each, and how they differ: a contract is the promise, a schema its shape, a quality check its test on every load; deduplication works inside one source, a join across two. A contract is ready when it names an owner, a version, a key made of its own fields, a unit for every amount and weight, and a lateness limit. Then the promised key is checked on real rows, compared the way a person reads them.
- **In production?** Yes. The engineer writes each contract with the source's owner before building, keeps it in a file both sides can read, and changes its version when the data changes. The first rows of a new source are checked against the contract on the first day, not after the first month's report.

### 0.2 · An invoice check that is not evidence yet

- **The problem.** A spreadsheet says 14 lines, £5,764.23, every line within the rate card. Two lines came again in a re-sent file, two match no shipment and were never checked, two are in euros and were added as pounds, and three October events reached acme-logistics after the check ran.
- **Our approach.** Read the files behind the claim: find copies by their key, not by the whole row; normalise references on both sides before matching them, and report what still matches nothing; find events that happened before the cutoff and arrived at it or after. Report each finding with the module that fixes it.
- **In production?** Yes, and on every load. Files are landed once and read against their contract (Module 1); amounts keep their currency (Module 2); copies are removed and references joined by tested rules, with near matches sent to a person (Module 3); and late events reopen their period with a correction instead of vanishing (Module 5).

## Check questions

```question
id: recap-ready-contract
prompt: Which contract is ready to check against the data?
options:
  - '"Acme Northern Freight invoices", version v1, keyed by invoice and line, amounts with no currency'
  - '"Acme Haulage invoices", owned by its accounts lead, version v1, keyed by invoice and line, amounts in GBP, weights in kg, rows at most 72 hours late'
  - '"Delivery events", keyed by event_id, with no event_id field'
answer: '"Acme Haulage invoices", owned by its accounts lead, version v1, keyed by invoice and line, amounts in GBP, weights in kg, rows at most 72 hours late'
explanation: >-
  It names every part. The first has no owner and no currency; the third has a key made of a field it does not hold,
  so no copy can ever be found by it.
```

```question
id: recap-unmatched
prompt: After normalising both sides, a line's reference ACM-1O4236 still matches no shipment. What should the pipeline do with it?
options:
  - Drop it, because it cannot be priced
  - Change it to ACM-104236, because that is obviously what the carrier meant
  - Keep it, report it as unmatched with its original reference, and let a person decide whether it is a typing mistake
answer: Keep it, report it as unmatched with its original reference, and let a person decide whether it is a typing mistake
explanation: >-
  Dropping it hides a charge nobody checked. Changing it silently may join the charge to the wrong shipment. Module 3
  scores near matches and sends them to a person, with a money limit above which no match is ever automatic.
```

```question
id: recap-two-clocks
prompt: In your own words, why can a monthly report on delivery events never be final at the moment the month ends?
answer: >-
  Events reach the pipeline after they happen, sometimes days later, so at the end of the month some of its events
  have not arrived yet. A report has to wait for the lateness limit the contract allows, and an event later than that
  has to be added as a correction to the report, not dropped.
explanation: >-
  That is the difference between event time and processing time. Module 5 waits with a watermark, a rule for how long to wait for late events before reporting, and records late
  events as corrections.
```

## Further reading

- [Python: the decimal module](https://docs.python.org/3/library/decimal.html), exact decimal arithmetic for money
- [Python: aware and naive datetime objects](https://docs.python.org/3/library/datetime.html#aware-and-naive-objects), why every time in the course carries its offset
- [Course 5, step 0.2: a score that is not evidence yet](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/02/README.md), the same question asked of an AI system's score

**Next:** Module 1 [lands every file once](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/10/README.md) (step 1.1), [reads it with an explicit schema](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/12/README.md) (step 1.2), [turns each contract into checks](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/14/README.md) with a quarantine for the rows that fail (step 1.3), and [finds a source's layout changing](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/16/README.md) before it is loaded (step 1.4).
