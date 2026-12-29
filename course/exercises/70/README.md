# Control totals

## Concept

**The goal of this step:** compare the three totals finance relies on for every invoice (the sum of its lines, the total on its header, and what was paid or deducted), invoice by invoice and currency by currency, and say in words, to the penny, where they differ.

**The goal of Module 7.** Module 6 traces every number to its source and stops a bad load before anyone reads it. Two things are still missing before the numbers reach finance and the AI step. Nobody has yet shown that the totals agree, and drivers' names and phone numbers still sit in the delivery notes. This module checks the **control totals** (7.1), builds **the reconciliation report** finance acts on (7.2), keeps **personal data** out of the AI step (7.3), and decides **how long each table keeps what**, with a deletion that leaves the totals alone (7.4). They are the last part of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor) before the capstone, Module 8, puts it all together.

A **control total** is a total worked out in two independent ways, so that a disagreement shows a mistake on one side. A carrier's invoice has three: the lines it lists, the total its header states, and, once finance has acted, the payment and any deduction on the **remittance** (the note finance sends with a payment, saying what it paid against each invoice and what it held back, and why). **Reconciliation** is comparing them and explaining every difference. [Step 0.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/01/README.md)'s terms table puts it as one question: do the totals agree at every stage, and where exactly do two sources disagree?

| File | What it holds |
|---|---|
| `acme-haulage-2026-10.csv` | Acme Haulage's first October invoice file, as [step 6.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/60/README.md) reads it: 11 lines on four invoices |
| `headers.csv` | The total on each invoice's header, one row per invoice and currency. INV-7003 bills in euros and in pounds, so it has two |
| `remittance.csv` | What acme-logistics' finance team paid against each invoice, and what it deducted, each deduction with its reason |

All three are invented.

## Theory

**Compare at every stage, and at the level of the invoice.** Each stage can go wrong on its own. The lines and the header disagree when the carrier adds up its own invoice wrongly, or leaves a line out of the file. The header and the remittance disagree when finance pays the wrong amount, or holds money back without writing down why. So each invoice in each currency gets one control, with two differences:

| Difference | Worked out as | What a difference means |
|---|---|---|
| `header_minus_lines` | header total − the sum of the lines | The carrier's invoice does not add up |
| `unexplained_minor` | header total − paid − every deduction | Part of the bill is neither paid nor explained |

A control **ties** when both are exactly 0. A deduction with its reason is not a difference: finance held back £515.00 on INV-7003 because its line matches no shipment ([step 3.3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/34/README.md)). Finance also holds the whole euro part of INV-7003, €697.60, because Acme Haulage's contract allows only pounds ([step 0.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/02/README.md)), and holds £330.00 of INV-7004 for the near match ACM-1O4236 (written with a letter O in place of a zero) until a person decides it ([step 3.4](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/36/README.md)). In each case the reason accounts for every penny. Money held back with no written reason is not explained: a deduction whose reason is empty or only spaces stops the control from tying, and `explain` says "deducted with no reason".

**Netting hides mistakes.** October's pounds add up to £3,317.13 on the lines and £3,317.13 on the headers: the month looks right. It is not. INV-7002's header is £10.00 more than its lines, and INV-7004's is £10.00 less: two mistakes that cancel out in a total. **Netting** is adding differences of opposite signs together, so that an overcharge hides an undercharge. That is why the controls are kept per invoice and currency, and why `ties_out` asks whether *every* control ties, never whether the differences add up to zero. Finance may pay the net amount at the end, but only after each difference has been found, because next month the two may not cancel.

**Never add pounds to euros, or one carrier's invoice to another's.** The key of a control is the carrier, the invoice number and the currency. [Step 2.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/20/README.md) refuses to add pounds to euros, and [step 0.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/02/README.md) puts the carrier in every key, because two carriers can both send an INV-7001.

**Missing is not zero.** An invoice can have a header but no lines in the file (the file was cut short), lines but no header (the header has not been loaded yet), or a payment and nothing else, which `explain` names as "a payment or deduction for an invoice with no header and no lines". Each is a control of its own, so the keys come from all three sources together. A missing total is `None`, not 0: lines of £100.00 with no header are not "£100.00 more than the header", they are lines nobody has confirmed, and they never tie.

**Every difference in words, to the penny.** A finance team does not read `-1000`. `explain` writes each difference as a sentence, with the amount in pounds and pence and its direction in words ("the header is £10.00 less than its lines"), and lists every deduction with its reason, so a person can check the whole invoice without running any code. INV-7002's three sentences tell the full story: the carrier's header is £10.00 more than its lines, finance disputed £100.00 (the overcharge step 6.1 traces), and paid the rest by the lines, so £10.00 of the header is neither paid nor explained.

**What the step does not do.** It compares totals; it does not say which lines are right. It also adds together two header rows for the same invoice and currency without saying so; a real pipeline checks the headers' key first, as [step 6.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/62/README.md)'s uniqueness check does for lines. Step 7.2 sorts every line into what finance agrees, disputes or still waits for, and ties that report back to these totals.

## Check questions

```question
id: netting
prompt: October's pound lines and pound headers both add up to £3,317.13. Why does October still not tie out?
options:
  - Because the euro lines are left out of the total
  - Because INV-7002's header is £10.00 more than its lines and INV-7004's is £10.00 less, and the two cancel out only in the sum
  - Because a total of the headers is never compared with a total of the lines
answer: Because INV-7002's header is £10.00 more than its lines and INV-7004's is £10.00 less, and the two cancel out only in the sum
explanation: >-
  Netting adds differences of opposite signs together, so two mistakes look like none. Each invoice and currency is
  compared on its own, and the month ties out only when every control does.
```

```question
id: deduction
prompt: >-
  Finance paid nothing against INV-7003's pound line of £515.00 and deducted all of it, with the reason "held:
  ACM-104299 matches no shipment". Does that control tie?
options:
  - No, because nothing was paid
  - Yes, because the header equals what was paid plus what was deducted, and the deduction says why
  - Only after the line is matched
answer: Yes, because the header equals what was paid plus what was deducted, and the deduction says why
explanation: >-
  Reconciliation asks that every penny be accounted for, not that every penny be paid. A deduction with its reason
  accounts for it.
```

```question
id: missing-header
prompt: An invoice's lines add up to £100.00 and its header has not been loaded. Why is its header_minor None and not 0?
options:
  - Because None takes less memory
  - Because a missing header is not a header of £0.00; comparing with 0 would report a £100.00 difference that nobody made, and the control must not tie
  - Because the lines are wrong
answer: Because a missing header is not a header of £0.00; comparing with 0 would report a £100.00 difference that nobody made, and the control must not tie
explanation: >-
  "No header for these lines" is the true finding. A zero would turn a missing record into a made-up amount.
```

```question
id: why-words
prompt: In your own words, why does explain write each difference as a sentence, with its amount and direction?
answer: >-
  Because the people who act on a difference work in finance, not in code. A sentence such as "the header is £10.00
  less than its lines" says how much, in which currency and which way, so a person can check it against the invoice
  and decide what to do without reading a number such as -1000 or knowing which way it was subtracted.
explanation: >-
  A difference nobody can read is a difference nobody acts on.
```

## Hands-on

`main.py` holds `Line`, `Header`, `Remittance`, `Deduction` and `Control`, the loaders, `to_minor` from step 2.1 and `money`, which writes pence for a person. Write three functions, and read `test_main.py` first:

- `control_totals(lines, headers, remittance)` makes one control per carrier, invoice and currency found in any of the three files, with both differences.
- `explain(control)` writes every difference and deduction as a sentence, to the penny.
- `ties_out(controls)` says whether the month ties out: every control, never the sum.

Press **Run tests**. Red at the start is normal; the tests of the given files pass from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/70   # this step's folder: 70 is step 7.1
python main.py
```

It prints each invoice and currency with whether it ties, every sentence that explains it, and whether the month ties out.

## Recap and next

Every invoice's lines, header and payment are now compared in each currency, every difference is a sentence with its amount, and no difference can hide behind another. **Next:** step 7.2 sorts every line into the report finance acts on, and ties that report back to these totals.
