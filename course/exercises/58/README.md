# Detention from events, joined to invoices

## Concept

**The goal of this step:** check every detention line on Acme Haulage's October invoices against the delivery events, so that each one is **backed** (the events prove at least the minutes it bills), **not backed**, or **waiting for evidence** while its month is still open, with the reason written out for a person.

Steps 5.1 to 5.4 store every event once, place it in its UK month, close the month when the contract says it is complete, and correct it when a later event arrives. A detention line is the money those events decide. [Step 2.5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/28/README.md) prices "detention per hour" at £60.00 an hour and [Module 3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/30/README.md) joins lines to their shipments, but neither can say whether the driver really waited: only an arrival and a departure can.

| File | What it holds |
|---|---|
| `detention_lines.csv` | October's three detention lines: INV-7002 line 2 from [step 0.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/02/README.md) (£90.00), and two lines of invoice INV-7006 |
| `detention_terms.json` | The terms that go with step 2.5's rate card: the first 60 minutes of each visit are free, then £60.00 an hour, by the minute |
| `events.jsonl` | Step 5.2's 16 events |

All three are invented.

## Theory

**A visit is an arrival and the departure that follows it.** A driver can call at the same address twice in a day: ACM-104238's first attempt at LE11 9ZY on 21 October lasted 20 minutes (nobody was in), and the second, that afternoon, 100. So a departure ends the visit of the arrival just before it, at the same consignment and postcode, not the first arrival of the day. Pairing the first arrival with the last departure makes one visit of 460 minutes, which includes the hours the driver spent elsewhere, and turns 40 chargeable minutes into 400.

**Pairing in Polars.** `visits` keeps the arrivals and departures, and for each one looks at the next event of the same consignment and postcode, by event time. In Polars, [`Expr.shift`](https://docs.polars.io/api/python/stable/reference/expressions/api/polars.Expr.shift.html) moves a column by a number of rows ("With a negative value for `n`, it is similar to `LEAD`", SQL's function for the next row), and [`Expr.over`](https://docs.polars.io/api/python/stable/reference/expressions/api/polars.Expr.over.html) does it within each group, after it puts the rows of each group in the order its `order_by` names ("Order rows within each partition group before evaluating the expression"). So `pl.col("kind").shift(-1).over(["consignment_ref", "postcode"], order_by=["event_time", "event_id"])` is the kind of the next event at the same place. An arrival whose next event is a departure is a finished visit; an arrival whose next event is another arrival, or nothing, has no departure yet. This is [step 4.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/42/README.md)'s window function again: a group, a written order, and a value from a neighbouring row. Because the order is written, the events can be read in any order.

**Free time is per visit.** The terms give 60 free minutes to each visit, so each visit's chargeable minutes are its minutes beyond 60, or 0. ACM-104238's two visits give 0 and 40: 40 chargeable minutes, against a line that bills 60 (£60.00 at £60.00 an hour). Subtracting 60 once from the day's 120 minutes would give 60, and the line would look backed.

**Backed, not backed, or waiting.** The line's billed minutes are its amount times 60, divided by the hourly price, with `Decimal` ([step 2.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/20/README.md)): £90.00 bills 90 minutes, and £70.10 bills exactly 70.1. The order matters: £70.10 divided by £60.00 first is 1.16833… for ever, and `Decimal` must cut it off at 28 digits, so times 60 it gives 70.0999… instead of 70.1. A float is worse: it cannot even hold 70.10 exactly. Then:

| The events show | The line is | October's lines on 2 November |
|---|---|---|
| Every visit has its departure, and the chargeable minutes are at least the billed ones | backed | INV-7002 line 2: 183 minutes, 123 chargeable, billed 90. Its departure is step 0.2's late EV-004 |
| Every visit has its departure, and the chargeable minutes are fewer | not backed | INV-7006 line 2: 40 chargeable, billed 60 |
| A visit has no departure yet, and the line's month is still open (step 5.3) | waiting for evidence | INV-7006 line 4: ACM-104239 arrived at 13:00 on 29 October; its departure has not reached us |
| A visit has no departure, and the month is complete | not backed | |

**"Waiting for evidence" is not "not backed".** On 2 November, October is still open: the contract allows ACM-104239's departure to arrive until 4 November. Calling the line not backed then would dispute a charge that the evidence may still prove. It is a third answer, which tells a person to wait. On 5 November, with October complete and no departure, the line is not backed. On 6 November EV-016 arrives, late; step 5.4 corrects October's report, and here its visit lasts 190 minutes, 130 chargeable, and the £120.00 line is backed. The findings change as the evidence arrives, and each one says why.

**What the step does not do.** It does not price the overcharge of a line that is not backed; Module 8 puts this step and step 2.5's prices together. It checks lines that are already matched to clean references, in pounds, and refuses a line in another currency, as [Module 2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/20/README.md) does. It trusts the events it is given; Module 6 checks each load before any step reads it. It assumes the visits it has are all the visits: a line short of minutes is not backed even while its month is still open, although a visit whose events are still on their way could back it. If that visit's events arrive before the month closes, step 5.3 counts them when it closes; if they arrive after, they are late, and step 5.4 corrects the month. Either way, running the check again with them makes the line backed. It takes a line's visits by consignment only, not by month, so a visit of the same consignment in another month, or one that crosses midnight at the end of a month, would count too; each consignment here is delivered once.

## Check questions

```question
id: two-visits
prompt: ACM-104238 arrived at 08:00, departed at 08:20, arrived again at 14:00 and departed at 15:40, at the same address. Which visits does the check use?
options:
  - One visit, from 08:00 to 15:40
  - Two visits, of 20 and 100 minutes, because each departure ends the arrival just before it
  - Only the longer visit
answer: Two visits, of 20 and 100 minutes, because each departure ends the arrival just before it
explanation: >-
  The driver was not waiting between the visits. Pairing the first arrival with the last departure counts the hours
  in between as detention.
```

```question
id: free-per-visit
prompt: The terms give 60 free minutes a visit. How many minutes are chargeable for visits of 20 and 100 minutes?
options:
  - 60, the 120 minutes less 60
  - 40, because the first visit is within its free time and the second is 40 minutes beyond it
  - 120
answer: 40, because the first visit is within its free time and the second is 40 minutes beyond it
explanation: >-
  Each visit gets its own free time, and a visit within it adds 0, not a negative number.
```

```question
id: waiting-not-not-backed
prompt: On 2 November, ACM-104239's departure has not arrived. Why is its line waiting for evidence and not "not backed"?
options:
  - Because its amount is large
  - Because October is still open until the watermark reaches its end, so the departure may still arrive within the contract's 72 hours
  - Because a line with no departure is always backed
answer: Because October is still open until the watermark reaches its end, so the departure may still arrive within the contract's 72 hours
explanation: >-
  Before the month is complete, a missing event is not yet evidence of anything. After it, the line is not backed,
  until a late event corrects it.
```

```question
id: why-reason
prompt: In your own words, why does each finding carry a reason written out, and not only its status?
answer: >-
  Because a person decides whether to approve or dispute the charge, and the carrier will ask why. The reason gives
  the minutes waited, the visits, the free time and the minutes billed, or the event that is missing and when the
  month is complete, so anyone can check the finding against the events without running the code.
explanation: >-
  A status alone is a claim. With its reason, it is evidence that a person can check and pass on.
```

## Hands-on

`main.py` holds `Terms`, `Finding`, the loaders (the events as a Polars frame with UTC times, the lines and the terms), `received_by`, step 5.2's `bounds`, `as_text` and `LATENESS`, the contract's 72 hours. Write two functions, and read `test_main.py` first:

- `visits(events)` gives one row per arrival, with the departure that ends it and its minutes, or no departure yet.
- `detention(lines, visits, watermark, terms)` gives one finding per line: backed, not backed, or waiting for evidence, with its minutes and reason.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/58   # this step's folder: 58 is step 5.5
python main.py
```

It prints every visit, then October's three findings on 2, 5 and 6 November, as the evidence arrives.

## Recap and next

Every detention line is now checked against the events that prove or disprove it, and a line whose evidence may still come waits instead of being disputed. **Next:** the recap of Module 5.
