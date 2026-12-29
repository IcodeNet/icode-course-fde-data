# The brief, the contracts and the success criteria

## Concept

Modules 1 to 7 each solved one part of checking a carrier's invoice: landing files once, exact money, joins that do not multiply money, late events, lineage and quality checks, and reconciliation. None of them did what a customer asks for first: agree in writing, before the build, what "good enough to hand over" means. Without that agreement, the end of a project is an argument. The team shows how many overcharges it found, finance asks about the one it missed, and nobody remembers agreeing what a wrong dispute costs.

This module is the capstone. It builds the first version of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor) for acme-logistics, an invented freight company, and three of its carriers: the brief and its criteria (this step), three carriers' files and the event stream (step 8.2), invoices that arrive as text (step 8.3), prices and matches (step 8.4), every difference to the penny (step 8.5), the quality gate and the report for finance (step 8.6), a dispute for a person to approve (step 8.7), and the evidence pack that says whether it is ready (step 8.8). The same project, as a standalone repository a team can run, is [icode-logistics-invoice-auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor).

The capstone is marked advanced because each step joins the work of several modules. Its lessons point back to the step that taught each part instead of teaching it again.

## Theory

**The brief.** acme-logistics pays three carriers each month: Acme Haulage and Acme Northern Freight send invoice files, each in its own layout, and Acme Euro Transport sends each invoice as text, in euros. The transport team's system sends a stream of delivery events: when a driver arrived at a customer's address, and when they left. Finance wants every invoice line checked against the carrier's rate card and the delivery records, every overcharge disputed for the exact amount, and every pound of the month explained. The carriers' account teams want disputes they can trust, and acme-logistics' data protection lead wants drivers' names and phone numbers kept away from any model.

**The contracts.** Each source has a written contract (step 0.1): its fields, its key, its versions and who answers for it. `contracts.json` holds them, and step 8.2 reads every file by them. It also names the delivery events' lateness limit: an event may reach acme-logistics up to 96 hours after it happened (step 5.3).

**Success criteria, as numbers.** `criteria.json` holds what the customer and the team agreed, one number per line, each with its owner and its reason in the customer's words. Course 5 writes an eval specification the same way, as numbers with a bar, before the system is built: see [Eval gates and production monitoring](https://github.com/IcodeNet/icode-course-fde-evals). `METRICS` in `main.py` lists the six numbers the auditor measures and how each is compared:

| Number | Kind | Agreed | What it means |
|---|---|---|---|
| `overcharges_found` | share | at least 1 | Of the lines in a test set that hide an overcharge, the share the auditor disputes. 1 means every one |
| `found_to_the_penny` | share | at least 1 | Of those it disputes, the share whose amount is exactly right |
| `false_disputes` | share | at most 0.02 | Of the lines billed at the agreed price, the share it disputes all the same: at most 2 in every 100 |
| `out_of_contract_approved` | gate | at most 0 | Lines with a fee that is not on the rate card that it approves |
| `unexplained_pence` | gate | at most 0 | Pence of the accepted lines' billed total that no line of the report explains (step 8.6). Quarantined rows are listed beside the report, never priced |
| `personal_data_to_model` | gate | at most 0 | Mentions of people in the register, and numbers of ten digits or more (every UK phone number has ten or eleven), in anything sent to a model (steps 8.3 and 8.7). Someone not in the register cannot be found by name |

A **share** is a fraction of a set of lines, written as a number from 0 to 1, so 0.95 means 95 in every 100. A **gate** is a count that must stay at zero: one fee nobody agreed, approved and paid, is one too many, so it is never traded against a better score elsewhere.

**What makes a criterion fit to sign against.** Writing numbers down is not enough. `criteria_problems` refuses these:

- **No owner.** A number that nobody answers for is a number nobody acts on when it is missed. Every criterion names the person at acme-logistics who decides what happens then.
- **A gate that is not zero.** "At most 1 out-of-contract fee approved" lets a carrier's fee through each month.
- **A share that cannot be reached, or means nothing.** "At least 95" was meant as 95 in every 100, and can never be met. A share to reach of 0 is always met, and a share to stay under of 1 always is too.
- **A number agreed twice, not agreed, or not measured at all.** Two targets for one number leave the sign-off to whoever reads first; a number missing from the criteria is one nobody agreed; a number the auditor does not measure cannot be signed against.

**Not measured is not met.** `verdicts` gives three answers, not two: met, missed, or not measured. A number that was not measured is never met, because a sign-off that skips what it could not measure tells the customer something nobody knows.

**One line that decides.** `sign_off` turns the verdicts into what finance reads first: "Ready to hand over" only when the criteria have no problems and every number is met, and otherwise "Not ready to hand over", with one line for each problem and for each number that stops it, with its owner. Numbers that meet unfit criteria prove nothing, so the sign-off checks the criteria before it believes the numbers.

## Check questions

```question
id: gate-not-one
prompt: The carrier manager suggests "at most 1 out-of-contract fee approved a month, to be realistic". What does criteria_problems say?
options:
  - That a gate is at most 0, so the criterion cannot be signed as written
  - Nothing, because 1 is a small number
answer: That a gate is at most 0, so the criterion cannot be signed as written
explanation: >-
  A fee that is not on the rate card was never agreed, so paying it is never right. A gate of 1 lets one through every
  month, and the sign-off would still pass.
```

```question
id: not-measured
prompt: Step 8.7, which drafts the disputes, is not built yet, so personal_data_to_model is not measured. Every other number is met. What does sign_off say?
options:
  - Not ready to hand over, with a line saying personal_data_to_model is not measured and who answers for it
  - Ready to hand over, because nothing was missed
answer: Not ready to hand over, with a line saying personal_data_to_model is not measured and who answers for it
explanation: >-
  A number nobody measured is not met. The data protection lead signs only what was shown to them.
```

```question
id: owner
prompt: Why does every criterion name an owner?
options:
  - So that when the number is missed, one named person decides what happens next
  - So that the owner can change the target after the results are in
answer: So that when the number is missed, one named person decides what happens next
explanation: >-
  A missed number with no owner is reported and then ignored. The owner is who the evidence pack (step 8.8) is for.
```

```question
id: share-95
prompt: A criterion says overcharges_found is at least 95. What is wrong with it?
options:
  - A share is a fraction from 0 to 1, so 95 can never be reached; 0.95 was meant
  - Nothing, because 95 per cent is a fair bar
answer: A share is a fraction from 0 to 1, so 95 can never be reached; 0.95 was meant
explanation: >-
  The auditor measures shares as fractions. Read as written, the bar is 95 times every overcharge, which no system
  meets, so the sign-off would never pass and nobody would trust it.
```

## Hands-on

`main.py` holds `METRICS`, the shapes `Criterion`, `Criteria` and `Verdict`, and `load_criteria`. Write three functions, and read `test_main.py` first:

- `criteria_problems(criteria)` lists what makes the criteria unfit to sign against.
- `verdicts(criteria, measured)` compares each criterion with what was measured.
- `sign_off(criteria, measured)` writes the lines that decide.

Press **Run tests**. Red at the start is normal.

**Then run it.** In a second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/80   # this step's folder: 80 is step 8.1
python main.py
```

It checks acme-logistics' criteria and shows the sign-off for a first measurement: not ready, because one overcharge in ten was missed, one fee nobody agreed was approved, and nothing measures yet what reaches a model.

## Recap and next

The brief as numbers: two shares to reach, one share to stay under, three gates of zero, an owner for each, and a sign-off that never counts what was not measured. **Next:** step 8.2 lands the three carriers' files and the event stream.
