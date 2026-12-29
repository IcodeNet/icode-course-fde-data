# Gated, and handed over

## Concept

Steps 8.2 to 8.7 build the auditor, and each step's tests show that its part works. None of them answers the question step 8.1 agreed to answer: does the whole auditor meet the brief? November's invoices are one month, and the team built the auditor while looking at them, so finding every overcharge in November proves less than it seems. A fair test uses lines the auditor was not built around, with answers that a person worked out, not the auditor.

This step is the evidence pack: a golden set of lines, the six numbers of the brief measured from the evidence, and the handover note acme-logistics reads before it takes the auditor over.

## Theory

**A golden set, written by hand.** `golden.json` holds 15 invoice lines across the three carriers, each with the consignment it bills and, for detention, how long the driver waited. Seven hide an overcharge: a tier too high, a fuel surcharge at the old rate, a penny lost to the wrong rounding, detention for more minutes than the wait, two fees nobody agreed. Six are right, including one on a tier's upper bound and one priced by its volume, because an auditor that disputes right lines costs the carriers' trust. One is undercharged, and one, billed in euros on a card in pounds, is refused. Each case has the status and the difference a person worked out from the rate card, and why, in finance's words.

**The answers never come from the code under test.** `run_golden` judges each case with the auditor's own `audit` and records the auditor's answer beside the case's. If the expected answer were the auditor's own, the golden set would agree with any mistake: the test asks the code whether the code agrees with itself. The tests show this: with a card whose fuel surcharge never drops to 9.0%, G04 is recorded as "expected overcharged by 228 pence, found agreed by 0 pence", and the measure falls below the bar.

**The six numbers, from the evidence alone.** `measure` works out each number of step 8.1 from the records, from November's report (step 8.6) and from the text of every request that steps 8.3 and 8.7 send to a model, a dispute drafted for each of the three carriers that overcharged:

- `overcharges_found`: of the lines expected overcharged, the share found overcharged. A line waiting for evidence is not found.
- `found_to_the_penny`: of those found, the share whose difference is exactly the expected one.
- `false_disputes`: of the lines expected agreed, the share found overcharged.
- `out_of_contract_approved`: the fees nobody agreed that the auditor approved, as a count.
- `unexplained_pence`: the report's unexplained pence, added as distances from zero, so £45.00 over in one section and £45.00 under in another add up to £90.00, not nothing. Netting them would hide two mistakes behind each other, the mistake step 7.1 warns about.
- `personal_data_to_model`: every mention of a person in the register, and every number of ten digits or more, found in what was sent to a model. The numbers are found by `LONG_NUMBER`, not by step 7.3's `PHONE`, so a mobile number that `redact` misses, or a landline, is still counted: a check made with the redaction's own pattern could only agree with it. Its limits: a person who is not in the register cannot be found by name, and a date followed by a time, such as "2026-11-20 09:15", is ten digits too, so it is counted as a possible number. That can only give a false "Not ready", never a missed phone number; the person reading the note checks what was counted. Each request is read as the model reads it: its JSON decoded, any JSON inside a message decoded too, and a number sent as a JSON number read as its digits (`request_texts`), because in the raw body a tab between the digits of a phone number is written `\t` and the number would be missed. Zero is the only right answer.

A number with nothing to measure it from is None, and step 8.1's `verdicts` counts None as not measured, never met.

**The handover note.** `handover_note` starts with step 8.1's sign-off, so the first line is "Ready to hand over" only when every criterion is met, and also only when every golden case is judged as a person judged it: an undercharge or a refused line judged wrong counts in none of the six numbers, and still makes the auditor not ready. It then says what was measured, names every golden case the auditor got wrong with both answers, and says what the evidence does not show: the auditor has not run on acme-logistics' own computers, which course 7, [Ship it in the customer's environment](https://github.com/IcodeNet/icode-course-fde-ship), does next, and lines unlike any in the golden set can still surprise it. A note that claims more than its evidence is a note nobody can rely on.

**A gate on every change.** The tests of this step run on every change to the course, in CI. A change to the pricing that misses one golden overcharge makes the measure miss its bar, and its CI run fails. That is the quality gate of course 5, [Eval gates and production monitoring](https://github.com/IcodeNet/icode-course-fde-evals), applied to the auditor: numbers agreed first, measured on a golden set on every change, and a failure that stops the merge. The golden set grows as the auditor meets new mistakes: each new kind of overcharge that finance finds becomes a new case, with its answer worked out by hand.

## Check questions

```question
id: expected-from-code
prompt: A team fills in each golden case's expected difference by running the auditor and copying its answer. What is wrong?
options:
  - The golden set then agrees with every mistake the auditor makes, so it can never fail
  - Nothing, as long as the auditor was right when the answers were copied
answer: The golden set then agrees with every mistake the auditor makes, so it can never fail
explanation: >-
  A golden answer is evidence only when it comes from somewhere else: here, a person working from the rate card. And
  "right when copied" is exactly what nobody knows.
```

```question
id: netting
prompt: One section of the report is £45.00 over and another £45.00 under. What is unexplained_pence?
options:
  - 9000, because the two are added as distances from zero
  - 0, because they cancel
answer: 9000, because the two are added as distances from zero
explanation: >-
  Two mistakes that cancel are still two mistakes. Netting an overcharge against an undercharge is how a reconciliation
  hides a problem.
```

```question
id: right-lines
prompt: Why does the golden set hold lines with nothing wrong with them?
options:
  - To measure false disputes, because an auditor that disputes right lines loses the carriers' trust
  - To make the shares easier to reach
answer: To measure false disputes, because an auditor that disputes right lines loses the carriers' trust
explanation: >-
  An auditor that disputes every line finds every overcharge. Only right lines show what it costs.
```

```question
id: not-shown
prompt: Every number is met. Why does the handover note still say what it does not show?
options:
  - So that acme-logistics knows what the evidence covers and what still needs checking where it runs
  - Because the note must be at least four lines long
answer: So that acme-logistics knows what the evidence covers and what still needs checking where it runs
explanation: >-
  "Ready to hand over" is a claim about the evidence. Naming its limits is what lets the customer rely on the rest.
```

## Hands-on

`main.py` holds `Case`, `Record`, `load_cases`, `as_match`, which turns a case into the auditor's own line, shipment and events, `request_texts`, `share`, and `evidence`, which runs the whole pack for November. Every earlier step's code is in its own file beside it. Write three functions, and read `test_main.py` first:

- `run_golden(cases, cards, history)` judges each golden case with the auditor and records both answers.
- `measure(records, report, sent, people)` works out the brief's six numbers from the evidence.
- `handover_note(criteria, measured, records)` writes the note acme-logistics reads.

Press **Run tests**. Red at the start is normal.

**Then run it.** In a second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/87   # this step's folder: 87 is step 8.8
python main.py
```

It prints the six numbers, every one at its bar, and the handover note: ready to hand over, what was measured, and what it does not show.

## Recap and next

Golden answers worked out by hand, six numbers measured from the evidence alone, a note that claims no more than it shows, and a gate that runs on every change. **Next:** the recap of Module 8, and the auditor as a standalone project, [icode-logistics-invoice-auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor).
