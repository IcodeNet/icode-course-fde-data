# Lineage, the quality gate and the report

## Concept

Step 8.5 gives every one of November's 26 lines a finding. Finance does not read 26 findings; it reads one report per month, and acts on it: it pays what was agreed, disputes what was overcharged, and chases what is missing. Two things must be true before it can. A load that fails its quality checks must never reach the report, as step 6.4 keeps a bad load from the AI step. And the report must tie out: every accepted line is in exactly one group of the report, so the groups add up to the control total, to the penny, as Module 7 reconciles a month, and every row the contract set aside is listed beside them, so that no pound billed is missing from what finance reads.

This step is the second gate of zero in the brief, `unexplained_pence`: pence of the accepted lines that no line of the report explains.

## Theory

**A gate on every load (steps 6.2 and 6.4).** `checks.json` holds three checks agreed for every carrier's load, each with a severity and an owner: the load has at least one accepted line (stop); at most a quarter of its rows are quarantined (stop); no row is quarantined (warn). `admit` runs them in order and records each failure as "<severity>: <check>: <message>". A load passes unless a stop check failed, so November's two loads with one quarantined row each pass with a warning. A load with no rows at all fails every share check, because an empty load proves nothing (step 6.2). Exactly a quarter quarantined is within "at most a quarter".

**A load that fails is held, and says so.** `report` reports only the findings of loads that passed the gate. Each load that did not pass is in the report's `held` list with its reasons, so finance sees that Acme Northern Freight's second file is missing and why, instead of a month that looks smaller than it is. A load that has no record from the gate at all is refused: nothing is reported from a load that was never checked. A load is known here by its file's name, so two loads, or two gate records, with the same name are refused before anything is counted: a corrected file that kept its name would otherwise put both versions' lines into the totals and hide the held one.

**The control total comes from the loads, not the findings (step 7.1).** A control total is a number worked out a second way, from a different stage of the pipeline, so that the two can be compared. `control_totals` adds up what the accepted lines of every load that passed the gate bill, per carrier, month and currency, straight from the loads. The report's groups are added up from the findings. If a finding's billed amount is not its line's, the two disagree, and the difference is the section's `unexplained` amount. A line that is missing or counted twice never gets that far: the line check below refuses it with an error first. Worked out from the findings alone, the control total would always agree with the groups, and could never find anything.

**Every line there exactly once, by its identity.** A control total catches amounts, not lines: November's NF-3342 line 1 and NF-3301 line 3 both bill £365.00, so leaving the first out and counting the second twice would still tie. So `report` first checks every line by its identity, its file and row: each accepted line of a load that passed has exactly one finding, every finding is an accepted line, and none comes from a file in no load. A failure names the file and row, and nothing is added up. Step 7.2 makes the same point: a tie says only that the amounts agree.

**What the contract set aside is listed too.** A quarantined row (step 1.3) is never priced and is not in any group or control total: November's two, Acme Northern Freight's row 5 in a currency nobody agreed and Acme Haulage's row 12 that repeats row 11, would otherwise vanish from finance's view. The report lists every quarantined row of the loads that passed, with its rule, and every warning those loads raised.

**Every line in exactly one group (step 7.2).** Each section has step 7.2's six groups in the same order: agreed, overcharged, undercharged, unmatched, waiting for evidence, refused. A finding goes into the group of its status and no other; a group's agreed and difference totals add up only the lines that have them, because a line waiting for evidence, unmatched or refused has no agreed price. Money is added per currency: Acme Euro Transport has its own section in euros, and no total anywhere adds euros to pounds.

**Lineage on every line (step 6.1).** Each line of the report says where it came from: "acme-haulage-2026-11.csv row 9, acme-haulage-invoices v1, card AH-2026-11". Finance can open the file at that row, read the contract version that read it and the card that priced it, and check the finding's evidence step by step. A line that matches no shipment says "no card".

## Check questions

```question
id: control-from-loads
prompt: Why does control_totals add up the loads and not the findings?
options:
  - So that amounts that disagree between the loads and the findings show as unexplained pence
  - Because the findings have no amounts
answer: So that amounts that disagree between the loads and the findings show as unexplained pence
explanation: >-
  A control total is worth having only if it is worked out another way. From the findings it would always equal the
  groups, whatever went wrong. It catches amounts; the line check, by file and row, catches a line that is missing
  or counted twice.
```

```question
id: held
prompt: Acme Northern Freight's second file has four of its six rows quarantined. What does finance see?
options:
  - None of its lines, and the file in the held list with the reason it stopped at the gate
  - Its two accepted lines, in the overcharged and agreed groups
answer: None of its lines, and the file in the held list with the reason it stopped at the gate
explanation: >-
  A load that fails a stop check is never reported, in part or in whole. The held list makes the gap visible.
```

```question
id: one-group
prompt: A line is overcharged. Which groups is it in?
options:
  - Only overcharged
  - Overcharged, and agreed for the part that was agreed
answer: Only overcharged
explanation: >-
  Each line is in exactly one group, so the groups add up to the control total. Its agreed price is in the overcharged
  group's agreed total.
```

## Hands-on

`main.py` holds `Check`, `Admission`, `Group`, `Section`, `ReportLine`, `FinanceReport`, `load_checks`, `month`, `passed_files` and `november_loads`. The earlier steps' code is in its own files beside it. Write three functions, and read `test_main.py` first:

- `admit(load, checks)` runs the checks on one load and records whether it passed, and why.
- `control_totals(loads, admissions)` adds up what the loads that passed the gate bill.
- `report(findings, loads, admissions)` builds the month's report for finance.

Press **Run tests**. Red at the start is normal.

**Then run it.** In a second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/85   # this step's folder: 85 is step 8.6
python main.py
```

It prints each load's gate record, then one section per carrier: its control total, its unexplained amount (none, in November) and its groups.

## Recap and next

No line from a load that failed its gate, every line in exactly one group with its lineage, and every section tied to a control total read from the loads. **Next:** step 8.7 drafts the dispute for each carrier, with personal data kept out of the model.
