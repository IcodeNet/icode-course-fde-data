# Recap: what we learned

**The goal of this step:** go back over Module 6, step by step, so that you can say what each step solved, how, and what a team does at work, and can show a finance team where any number came from and why the AI step read the load it read.

Module 6 is the trust part of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor). Modules 1 to 5 make each line right; after this module, every priced line says which file, row, contract and rule produced it, every load is checked as a whole with a severity and an owner, every source is judged on time and size against its contract, and the AI step reads only a named load that passed. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 6.1 · Lineage on every number

- **The problem.** Finance sees a £100.00 overcharge and asks where it came from. A row's place in its file is lost after the first filter or join, and a select that keeps only the amounts drops the shipment's side.
- **Our approach.** Lineage columns (file, row, contract version) are added as each file is read, named for their side so that a join keeps both; each priced line carries the version of the rule that priced it on that run; `trace` gives one line's lineage in one call, or says it was not priced.
- **In production?** Yes. Teams keep lineage columns beside the values that finance sees, and a lineage system that records which job read and wrote which table.

### 6.2 · Quality checks as code

- **The problem.** A load can be wrong as a whole while every row looks fine on its own, and a check that says "no row breaks the rule" passes a load with no rows.
- **Our approach.** Completeness, validity, uniqueness and range checks as data, each with a severity (warn or stop) and an owner; every check fails on an empty load; the outcome is stop, warn or pass; the tests run the checks on recorded loads.
- **In production?** Yes. Checks run on every load, their limits and severities are agreed with their owners, and each new kind of bad load is recorded and added to the tests.

### 6.3 · Freshness and volume per source

- **The problem.** Checks see only the loads that came. A source that is late, sends a fraction of its rows, or sends nothing at all is invisible to them.
- **Our approach.** The newest load of each source, found by when it landed, is compared with its contract's `fresh_within_hours` and `min_rows`; the loop is over the sources, so one that sent nothing is an alert; each alert names the owner to tell.
- **In production?** Yes. Freshness and volume alerts per source are among the first things a data team sets up, often with volumes compared with recent weeks instead of a fixed minimum.

### 6.4 · A quality gate before any AI step

- **The problem.** Without a gate, the next step reads "the latest load", which may be one that stopped.
- **Our approach.** `admit` records every load's outcome and reasons; a load passes unless a stop check failed; `ai_input` gives the AI step the name of the newest load that passed, and refuses when none has.
- **In production?** Yes. The gate's records are kept in a table beside the loads, every AI answer names the load it read, and a person may override a stop only where the team's policy allows it, with a recorded reason.

## Check questions

```question
id: recap-lineage-join
prompt: Why do the lineage columns carry the side's name, such as line_row and shipment_row?
options:
  - Because Polars needs unique names to read a file
  - Because a join puts both sides in one row, and two columns called row would collide, losing or mixing up one side's lineage
  - Because finance prefers long names
answer: Because a join puts both sides in one row, and two columns called row would collide, losing or mixing up one side's lineage
explanation: >-
  A priced line's number comes from two rows. Lineage designed for the join keeps both through it.
```

```question
id: recap-gate-input
prompt: January's empty load is the newest, and it stopped. December's version 2 passed. Which does the AI step read, and how does it know?
options:
  - January's, because it is the newest
  - December's version 2, because ai_input gives the name of the newest load that passed the gate
  - Whichever the AI step finds first
answer: December's version 2, because ai_input gives the name of the newest load that passed the gate
explanation: >-
  The AI step is given a name, not "the latest", so it never reads a stopped load and can always say which load it
  read.
```

```question
id: recap-silence
prompt: In your own words, which two failures do the checks of step 6.2 miss and step 6.3 catches, and why?
answer: >-
  A source that sends nothing, and a load that arrives with too few rows. Step 6.2's checks read only the rows that
  came, so they cannot see a load that never arrived, and a short load can pass every check. Step 6.3 compares each
  source's newest load with what its contract promises, and loops over the sources, so silence is an alert too.
explanation: >-
  Checks judge what arrived; freshness and volume judge what should have arrived.
```

## Further reading

- [Course 4's step 4.5, freshness you can show](https://github.com/IcodeNet/icode-course-fde-retrieval/blob/main/course/exercises/48/README.md), the same idea for documents
- [Course 5's step 3.4, the gate in GitHub Actions](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/36/README.md), a gate on the AI system before it is merged
- [dbt's test severity](https://docs.getdbt.com/reference/resource-configs/severity), warn or error, as [step 4.4](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/46/README.md) uses it
- [Polars' `join`](https://docs.polars.io/api/python/stable/reference/dataframe/api/polars.DataFrame.join.html), with its `suffix` for columns that share a name

**Next:** [Module 7, reconciliation and personal data](https://github.com/IcodeNet/icode-course-fde-data/blob/main/docs/course-plan.md#module-7--reconciliation-and-personal-data): control totals, the report for finance, and personal data kept out of the AI step.
