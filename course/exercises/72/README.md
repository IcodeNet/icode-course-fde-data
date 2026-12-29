# The reconciliation report for finance

## Concept

**The goal of this step:** give finance one report per carrier, month and currency that puts every invoice line in exactly one group (agreed, overcharged, undercharged, unmatched, waiting for evidence, or refused), explains each line from its lineage, and adds up to step 7.1's control total to the penny.

Step 7.1 says whether the totals agree. It does not say what to do about each line. Finance needs to know which lines to pay, which to dispute and by how much, and which are still waiting for something. Modules 2 to 5 have already found that for each line: [step 2.5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/28/README.md) priced it, [step 3.3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/34/README.md) and [step 3.4](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/36/README.md) matched it or did not, [step 5.5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/58/README.md) backed its detention with events or is still waiting, and [step 6.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/60/README.md) gave it its lineage. This step turns those findings into the report.

| File | What it holds |
|---|---|
| `checked_lines.csv` | October's 11 lines as Modules 2 to 6 leave them: what was found (`priced`, `unmatched`, `waiting for evidence` or `refused`), the agreed amount of a priced line, the reason a line was not priced, and its lineage (file, row and the rule's version) |
| `controls.json` | Step 7.1's lines added up per carrier, month and currency: step 7.1 keeps a control per invoice, and these are its lines' totals for the whole month, the number the report must reach |

Both are invented.

## Theory

**Six groups, and every line in exactly one.** A finance team acts differently on each group:

| Group | When | What finance does |
|---|---|---|
| agreed | Priced, and billed exactly the agreed amount | Pays it |
| overcharged | Priced, and billed more than agreed | Disputes the difference with the carrier |
| undercharged | Priced, and billed less than agreed | Expects the carrier to bill the rest; often pays as billed |
| unmatched | No shipment matches it yet | Holds it until a person matches it |
| waiting for evidence | Its month is still open, and the events that would back it may still arrive | Holds it until the month closes |
| refused | It breaks the carrier's contract, so no rate card can price it: INV-7003's two lines are billed in euros, and Acme Haulage's contract allows only pounds ([step 0.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/02/README.md); [step 2.5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/28/README.md) refuses to price them) | Holds it, and asks the carrier to invoice again in pounds |

`group_of` gives each line one group, by one set of rules. A line counted in two groups is paid and disputed at once, or adds its amount to the report twice; a line in no group disappears. The tests check that the lines in the groups are exactly the lines in the file, each once.

**The report ties to the control total.** The sum of what the lines in the six groups billed must equal step 7.1's sum of the lines, for the same carrier, month and currency. This is the report's own control total: if the two differ, a line was lost, counted twice, or put in the wrong report, and finance must not use the report. Two totals that agree are a weaker proof than they look: leave out the £90.00 detention line and count the £45.00 tail lift three times, and the pounds still add up to £3,317.13. A tie only says the billed amounts agree; the tests' check that the lines in the groups are exactly the lines in the file, each once, is what proves every line is there once. October's pound report adds up to £3,317.13 and its euro report to €697.60, as step 7.1 found; every euro line is in the refused group, which is why step 7.1's remittance holds the whole €697.60. A report with no control total from step 7.1 does not tie either: nothing has checked it.

**Overcharged and undercharged are separate groups, with their own totals.** The overcharged group's difference is +£100.00, which is the amount finance disputes. If an undercharge of £6.40 were in the same group, the group would say £93.60, and the dispute would ask for the wrong amount. This is step 7.1's rule about netting, applied to groups.

**Every group is shown, even an empty one.** October has no undercharged line and nothing waiting for evidence. The report still shows both groups with 0 lines and £0.00, so a reader can see they were checked and found empty, rather than wonder whether they were left out.

**Every line explained from its lineage.** Each line's explanation starts with where it came from (row 4 of `acme-haulage-2026-10.csv`), then what it billed, what was agreed and by which version of the rule, and the difference with its direction. A line that was not priced gives the reason instead ("ACM-104299 matches no shipment"). A person can open the file, find the row and check the number without running any code.

**What the step does not do.** It reports; it does not pay, dispute or send anything. Module 8's capstone drafts the dispute for a person to approve.

## Check questions

```question
id: one-group
prompt: A planted mistake adds every line that was not priced to "unmatched" as well as to its own group. Which check catches it?
options:
  - None, because the groups' names are still right
  - The tie to step 7.1's control total, and the check that every line is in exactly one group, because each line that was not priced is now counted twice
  - The check that every group is shown
answer: The tie to step 7.1's control total, and the check that every line is in exactly one group, because each line that was not priced is now counted twice
explanation: >-
  A line in two groups adds its amount twice, so the groups no longer add up to the sum of the lines in the file.
```

```question
id: ties
prompt: The pound report's groups add up to £3,317.13, and step 7.1's control total is £3,317.13. What does that prove?
options:
  - That every line is billed correctly
  - That the billed amounts in the report add up to the same as the lines in the file; it does not prove that each line is there exactly once, or in the right group
  - That the carrier's headers are right
answer: That the billed amounts in the report add up to the same as the lines in the file; it does not prove that each line is there exactly once, or in the right group
explanation: >-
  Different lines can add up to the same total: one £90.00 line missing and two extra £45.00 lines tie just as
  well. Checking that the report's lines are exactly the file's lines, each once, proves membership, and group_of's
  tests check the groups.
```

```question
id: apart
prompt: Why does the report keep overcharged and undercharged lines in separate groups?
options:
  - Because they have different colours in the report
  - Because one group with both would net them, and the total disputed would be wrong
  - Because undercharged lines are never paid
answer: Because one group with both would net them, and the total disputed would be wrong
explanation: >-
  Finance disputes the overcharges, to the penny. An undercharge in the same total would make the dispute smaller
  than the money billed above the rate card.
```

```question
id: empty-group
prompt: In your own words, why does the report show the undercharged group when it holds no line?
answer: >-
  So that a reader can see the group was checked and is empty. A report that leaves out empty groups looks the same
  as one that never checked them, and finance cannot tell "none found" from "not looked for".
explanation: >-
  £0.00 in a group is a finding; a missing group is a question.
```

## Hands-on

`main.py` holds `CheckedLine`, `Control`, `ReportLine`, `Group` and `Report`, the loaders, `GROUPS`, `to_minor` from step 2.1 and `money` from step 7.1. Write three functions, and read `test_main.py` first:

- `group_of(line)` gives a line its one group.
- `explain(line)` writes one sentence from the line's lineage, to the penny.
- `build_report(lines, controls)` builds one report per carrier, month and currency, with all six groups, and checks that it ties to step 7.1's control total.

Press **Run tests**. Red at the start is normal; the test of the given files passes from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/72   # this step's folder: 72 is step 7.2
python main.py
```

It prints the euro and pound reports, each group with its lines and their explanations, and whether each report ties.

## Recap and next

Finance now has one report per carrier, month and currency, with every line in one group, explained from its lineage, and tied to the control total. **Next:** step 7.3 keeps the drivers' and recipients' names and phone numbers in the delivery notes away from the AI step.
