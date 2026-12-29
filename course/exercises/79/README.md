# Recap: what we learned

**The goal of this step:** go back over Module 7, step by step, so that you can say what each step solved, how, and what a team does at work, and can show a finance team that the totals tie out and a data protection lead what the AI step sees and how long each table keeps it.

Module 7 is the part of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor) that finance and the people in the data rely on. Module 6 traces every number and stops a bad load; after this module, every invoice's lines, header and payment are compared and every difference is a sentence, finance has one report per carrier, month and currency that ties to those totals, the AI step sees pseudonyms instead of known names and no driver's phone field, in notes with every UK mobile number removed (a landline or a number in another format can remain), and every table has a written rule for how long it keeps what, with an erasure that leaves the totals alone. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 7.1 · Control totals

- **The problem.** October's pound lines and headers both add up to £3,317.13, and two invoices are still wrong: one header is £10.00 more than its lines and another £10.00 less. A month's total nets them to nothing.
- **Our approach.** One control per carrier, invoice and currency, from all three sources (lines, header, remittance); a missing total is `None`, never 0; two differences, header minus lines and the part of the header neither paid nor deducted; every difference written as a sentence, to the penny; the month ties out only when every control ties.
- **In production?** Yes. Finance teams reconcile invoices against remittances every month, per invoice, and a data team keeps the controls as a table beside the loads, so a difference has a row and an owner.

### 7.2 · The reconciliation report for finance

- **The problem.** Totals that agree say nothing about which lines to pay, dispute or hold.
- **Our approach.** `group_of` puts every line in one of six groups (agreed, overcharged, undercharged, unmatched, waiting for evidence, refused); each line is explained from its lineage; every report shows all six groups, empty ones too; overcharges and undercharges keep their own totals; the report ties only when its groups add up to step 7.1's control total.
- **In production?** Yes. The report is what finance reads at month end. Teams add who approved each dispute and when, and keep each month's report as a version, as step 5.4 keeps reports.

### 7.3 · Personal data in a freight pipeline

- **The problem.** Delivery notes name drivers and recipients and give their phone numbers, and the AI step would read all of it.
- **Our approach.** A pseudonym for each driver from HMAC-SHA256 under a secret key, kept apart from the data; names and UK mobile numbers replaced in the free text, with the pseudonym as a consistent placeholder; only the fields the AI step needs, so the driver's phone field is never sent. Landlines and other number formats in the free text are not replaced.
- **In production?** Yes. The key lives in a secrets store ([Ship it in the customer's environment](https://github.com/IcodeNet/icode-course-fde-ship), course 7, sets one up where the customer runs things), the AI step's output is checked for names as well, and the data protection lead agrees which fields each step may see.

### 7.4 · Keeping and deleting

- **The problem.** Data kept for ever is the default, and a person's request to be erased must not break a report finance has already used.
- **Our approach.** A retention schedule with a rule and a reason for every table; keeping counted in calendar months; rows deleted or anonymised as the schedule says; `erase` finds a person by name or pseudonym, returns new tables and a list of changes, and leaves the invoice lines and the event counts as they were.
- **In production?** Yes. A scheduled job applies the schedule every day, and erasure requests are logged and answered within the time the law sets (one month, which can be extended by two more for complex or numerous requests), with backups expired by the same schedule.

## Check questions

```question
id: recap-netting
prompt: Why are control totals compared per invoice and currency, and never only for the month?
options:
  - Because a month's total takes too long to compute
  - Because differences of opposite signs cancel out in a sum, so an overcharge can hide an undercharge
  - Because finance only reads invoices one at a time
answer: Because differences of opposite signs cancel out in a sum, so an overcharge can hide an undercharge
explanation: >-
  October's pounds net to nothing while two invoices are £10.00 out. Only a control per invoice finds both.
```

```question
id: recap-hmac
prompt: Which of these makes a driver's pseudonym impossible to reverse by hashing a list of names?
options:
  - SHA-256 of the name in capital letters
  - HMAC-SHA256 of the name under a secret key that is kept apart from the data
  - The first 12 characters of the name, reversed
answer: HMAC-SHA256 of the name under a secret key that is kept apart from the data
explanation: >-
  Without the key, nobody can compute the pseudonyms of likely names. The key is the additional information the ICO
  says to keep separate.
```

```question
id: recap-erase
prompt: In your own words, how does erasing a driver's data leave every total finance has seen unchanged?
answer: >-
  The totals come from tables that hold no person (the invoice lines) or from rows that are kept with their personal
  field emptied rather than deleted (the events, which lose the driver's pseudonym, and are kept as evidence for a
  dispute even if the carrier's rota could still say who drove). Only rows that are about people and back no total,
  such as delivery notes and the AI step's inputs, are deleted, so the pence per currency and the events per kind
  are the same before and after.
explanation: >-
  Erasure removes the person, not the business's record of what happened.
```

## Further reading

- [The ICO's guide to the data protection principles](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/), including data minimisation and storage limitation
- [The ICO on pseudonymisation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/pseudonymisation/) and [anonymisation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/)
- [The ICO on the right to erasure](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights/individual-rights/right-to-erasure)
- [Python's `hmac` module](https://docs.python.org/3/library/hmac.html)
- [Course 5's step 1.3](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/14/README.md), redaction with consistent placeholders

**Next:** [Module 8, the capstone](https://github.com/IcodeNet/icode-course-fde-data/blob/main/docs/course-plan.md#module-8--capstone-advanced-the-freight-invoice-and-rate-card-auditor), puts every module together as the first version of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor): three carriers, the event stream, one model step, every difference to the penny, gated by course 5.
