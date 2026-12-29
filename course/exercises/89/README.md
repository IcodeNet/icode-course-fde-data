# Recap: what we learned

**The goal of this step:** go back over the capstone, step by step, so that you can say what each step solved, how, and what a team does at work, and can show an employer or a customer a working auditor and the evidence that it meets the brief.

Module 8 builds the first version of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor) for acme-logistics: three carriers' invoices, from files and from text, and a stream of delivery events, checked line by line against the rate cards, with every difference explained to the penny, a report that ties out, disputes that name nobody and wait for a person, and a handover note backed by a golden set. Every step joins the work of earlier modules; this recap says which, and what changes at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 8.1 · The brief, the contracts and the success criteria

- **The problem.** Without numbers agreed before the build, the end of a project is an argument about what "good enough" meant.
- **Our approach.** Six numbers with an owner and a reason each: two shares to reach, one share to stay under, and three gates of zero; `criteria_problems` refuses criteria that cannot be signed against; a number not measured is never met; `sign_off` decides in one line.
- **In production?** Yes. The criteria are agreed in the statement of work, and the same file drives the gate in CI.

### 8.2 · Three carriers and the event stream

- **The problem.** A file sent twice, a layout changed mid-month, rows that break the contract, and events that repeat or arrive days late.
- **Our approach.** Each file landed once by its hash (step 1.1); read by the contract version in force when it landed, and refused if its header does not match (step 1.4); every row accepted or quarantined with its rule (step 1.3); every event stored before its offset is committed, and kept once by its id (step 5.1).
- **In production?** Yes. The landing area is object storage, the manifest a table, and the consumer a service with a real broker; the rules are the same.

### 8.3 · Invoices that arrive as text

- **The problem.** One carrier's invoices are pages for a person to read, and a model that reads them can return a line that is not there.
- **Our approach.** One structured-output call (course 2); every line found on the text and the lines added up against the total; one invented line sends the whole invoice to a person; every line held to the same contract as a file.
- **In production?** Yes, with a real model, and the same checks. A text invoice that a person reads instead is a cost to count, and the reasons show which checks fire most.

### 8.4 · Prices and matches

- **The problem.** The transport system sends a consignment more than once, and a join to every update counts its lines twice without any error.
- **Our approach.** The latest update per consignment, by moment and with no ties (step 4.2); the shipments counted per key before the join; unmatched lines kept; rows and pence checked after (step 3.3).
- **In production?** Yes. With more volume, the same job moves to SQL or dbt models (steps 4.3 and 4.4) with the same counts as tests.

### 8.5 · Every difference, to the penny

- **The problem.** Overcharges hide in tiers, surcharges, rounding rules, detention and fees nobody agreed, and some were paid before.
- **Our approach.** Each card's own rules: chargeable weight, tier, surcharge of the agreed price by date, rounding half up or half even, detention for proven minutes only and waiting while the month is open; a fee not on the card is agreed at nothing, and a past payment is evidence, never approval.
- **In production?** Yes. Rate cards change, so each card is versioned and every finding names the version that priced it.

### 8.6 · Lineage, the quality gate and the report

- **The problem.** A bad load can reach finance, and a report whose total is worked out from itself can never find a missing line.
- **Our approach.** A gate on every load, with severities and owners; a held list for what stopped; a control total read from the loads, not the findings; every line in one group with its lineage.
- **In production?** Yes. The report is a table finance reads in its own tools, and the held list goes to each carrier's owner.

### 8.7 · A dispute for a person to approve

- **The problem.** The dispute leaves the company, and the notes it is written from name drivers and give their numbers.
- **Our approach.** Only the lines and their evidence sent to the model; names replaced by keyed pseudonyms and numbers removed (step 7.3); the draft checked for names, numbers, every line and the total; sent only with a named approval of its exact text.
- **In production?** Yes. The key lives in a secret store, the register is kept by the data protection lead, and every approval is kept in an audit log (course 7).

### 8.8 · Gated, and handed over

- **The problem.** Passing tests for each part do not show that the whole meets the brief, and answers copied from the code prove nothing.
- **Our approach.** A golden set with answers worked out by hand; the six numbers measured from the evidence, with unexplained pence added as distances; a handover note that names every miss and what the evidence does not show; the same measure as a gate on every change (course 5).
- **In production?** Yes. The golden set grows with each new kind of mistake finance finds, and the gate blocks any change that misses one.

## Check questions

```question
id: recap-why-before
prompt: Which step's work does every other step of the capstone answer to, and why does it come first?
options:
  - Step 8.1's criteria, because the evidence pack measures exactly those numbers, agreed before the build
  - Step 8.6's report, because finance reads it first
answer: Step 8.1's criteria, because the evidence pack measures exactly those numbers, agreed before the build
explanation: >-
  The handover note starts with step 8.1's sign-off. Numbers agreed after the build tend to be the ones it meets.
```

```question
id: recap-one-contract
prompt: A line can arrive in a CSV file or be read from text by a model. Where do the two meet?
options:
  - In the same contract check, check_rows, so both are quarantined for the same reasons
  - In the report, where the model's lines are marked as less reliable
answer: In the same contract check, check_rows, so both are quarantined for the same reasons
explanation: >-
  The model's output is one more source. Holding it to the same contract keeps everything after it the same.
```

```question
id: recap-paid-before
prompt: In your own words, why is a fee that acme-logistics paid last month still disputed this month?
answer: >-
  A fee that is not on the rate card was never agreed. Paying it once was a mistake the auditor did not exist to
  catch; approving it now because it was paid would make every past mistake permanent.
explanation: >-
  The payment belongs in the evidence, so a person can look at October too. It never changes what was agreed.
```

```question
id: recap-two-defences
prompt: Name the two places where step 8.7 keeps a driver's name out of the email, and why both.
answer: >-
  In what is sent to the model, by minimisation and keyed pseudonyms, and in the draft, by checking it for names and
  numbers before anyone can approve it. Either one alone can fail: a model can produce a name it was not sent, and a
  person can type one in.
explanation: >-
  Keeping data out of the input and checking the output are two separate defences, and the email leaves the company.
```

## Further reading

- [Course 2, Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models), Module 2, structured output, as step 8.3 uses it
- [Course 5, Eval gates and production monitoring](https://github.com/IcodeNet/icode-course-fde-evals), the quality gate that step 8.8 applies to the auditor
- [The ICO's guide to data minimisation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/data-minimisation/), the principle behind step 8.7's model input
- [Python's `hmac`](https://docs.python.org/3/library/hmac.html), the keyed hash behind step 8.7's pseudonyms
- [The auditor as a standalone project](https://github.com/IcodeNet/icode-logistics-invoice-auditor), with its own tests and CI

**Next:** [course 7, Ship it in the customer's environment](https://github.com/IcodeNet/icode-course-fde-ship), runs the auditor where acme-logistics runs things: containers, scheduled jobs, secrets for the broker and the key, and data kept in the UK.
