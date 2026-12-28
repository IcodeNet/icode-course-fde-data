# Event time and processing time

## Concept

**The goal of this step:** place each of acme-logistics' delivery events in the month it **happened**, in UK time, so that a departure on 14 October counts for October however late it reaches us, and a delivery just after midnight on 1 October is not filed under September.

Step 5.1 stores every event once, whatever order and however late it arrives. Each event carries two times, as [step 0.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/02/README.md) showed: when it happened (**event time**, `event_time`) and when it reached acme-logistics (`received_time`). The second is the pipeline's clock, its **processing time**: when the pipeline could first do something with the event. acme-logistics reports detention month by month, so each event must go in a month. Which clock decides, and in which time zone, changes the answer.

This step reads `events.jsonl`: the 16 delivery events step 5.1 stores, one JSON object per line, in the order of their ids. Eight are step 0.2's events; the others are new October visits. All are invented.

## Theory

**A month by event time, never by processing time.** A month's detention is about the waits that happened in it. EV-004, the departure that ends a wait at LE11 9ZY on 14 October, reached acme-logistics on 2 November from a handset with no signal. Grouped by received time it would be November's, and October's detention line would look unproven while November held a departure with no arrival. Four of October's events reached us in November (EV-004, EV-005, EV-006 and EV-016). So `by_period` groups by `event_time`, and `received_time` is used only to decide when a month is complete, which step 5.3 does.

**The month is the UK's, not UTC's.** acme-logistics, its customers and its carriers count months by UK clocks. UTC (Coordinated Universal Time, the world's reference clock) is the UK's time in winter (GMT). In summer the UK is one hour ahead, in British Summer Time (BST). [GOV.UK](https://www.gov.uk/when-do-the-clocks-change) gives the rule: "In the UK the clocks go forward 1 hour at 1am on the last Sunday in March, and back 1 hour at 2am on the last Sunday in October." So in 2026:

| UK month | Starts (UTC) | Ends (UTC) | Why |
|---|---|---|---|
| September | 2026-08-31 23:00 | 2026-09-30 23:00 | Both midnights are in BST |
| October | 2026-09-30 23:00 | 2026-11-01 00:00 | It starts in BST; the clocks go back on Sunday 25 October, so it ends in GMT |
| November | 2026-11-01 00:00 | 2026-12-01 00:00 | Both midnights are in GMT |

October is 31 days and one hour long. EV-009, an arrival at 23:40 UTC on 30 September (00:40 on 1 October in the UK, written `2026-10-01T00:40:00+01:00` in the file), is October's. A month cut at midnight UTC puts it in September. `bounds` gives a month's start, which belongs to it, and the start of the next month, which does not.

**Python does the time zone work.** `ZoneInfo("Europe/London")` is the UK's entry in the IANA time zone database (the shared list of every region's clock changes), and `moment.astimezone(UK)` turns a moment into UK time, BST or GMT as the date needs. A `datetime` built with `tzinfo=UK`, such as midnight on 1 October, is that midnight in the UK, and `.astimezone(UTC)` gives it in UTC. The [`zoneinfo` documentation](https://docs.python.org/3/library/zoneinfo.html) notes that "Some systems, including notably Windows systems, do not have an IANA database available", and recommends the `tzdata` package; the course pins it, so `npm run setup` installs it. `tests/test_library_behaviour.py` in the course repository checks that the pinned database moves the UK's clocks at 01:00 UTC on 25 October 2026.

**A time with no offset is not a moment.** Every time in the file carries its offset from UTC (`Z`, `+00:00` or `+01:00`), so it names one moment. A time with no offset, a **naive** `datetime`, does not: `14:00` is a different moment in Leicester and in Lisbon in summer. Python's [`astimezone`](https://docs.python.org/3/library/datetime.html) does not refuse it: "If *self* is naive, it is presumed to represent time in the system time zone", so the answer would depend on the computer that runs the pipeline. `period` refuses it instead. This is the rule of [course 1's step 6.7](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/66/README.md), a day in the hotel's time zone, applied to months; course 1 teaches it and this step does not teach it again.

**What the step does not do.** It does not decide when October has all its events; step 5.3 does. It works in calendar months, because acme-logistics reports by month; a week or a day works the same way, with its own bounds.

## Check questions

```question
id: late-departure-month
prompt: EV-004, a departure on 14 October, reached acme-logistics on 2 November. Which month does it count for?
options:
  - November, the month it reached us
  - October, the month it happened
  - Neither, because it is late
answer: October, the month it happened
explanation: >-
  A month's detention is about the waits that happened in it, so events are grouped by event time. The received time
  decides when the month is complete, not which month an event belongs to.
```

```question
id: bst-boundary
prompt: An arrival happens at 2026-09-30T23:40:00Z. In which UK month is it?
options:
  - September, because it is 30 September in UTC
  - October, because the UK is in British Summer Time, one hour ahead, so it is 00:40 on 1 October
  - It depends on the computer
answer: October, because the UK is in British Summer Time, one hour ahead, so it is 00:40 on 1 October
explanation: >-
  October 2026 starts at 23:00 UTC on 30 September. A month cut at midnight UTC files this arrival under September.
```

```question
id: october-length
prompt: How long is October 2026 in UK time?
options:
  - Exactly 31 days
  - 31 days and one hour, because the clocks go back on 25 October
  - 30 days and 23 hours
answer: 31 days and one hour, because the clocks go back on 25 October
explanation: >-
  It starts at 23:00 UTC on 30 September (BST) and ends at midnight UTC on 1 November (GMT). The night the clocks go
  back has an hour twice.
```

```question
id: naive-refused
prompt: In your own words, why does period refuse a datetime with no offset from UTC instead of reading it as UTC?
answer: >-
  Because a time with no offset does not say which moment it is, and Python's astimezone would read it in the time
  zone of the computer that runs the code, so the same event could fall in different months on different computers.
  Guessing UTC is just another guess; refusing makes the source fix it.
explanation: >-
  The contract promises times with their offset. A time without one breaks the contract, and the pipeline says so
  instead of choosing a meaning.
```

## Hands-on

`main.py` holds `Event`, `load_events` and `UK`, the UK's time zone. Write three functions, and read `test_main.py` first:

- `period(moment)` gives a moment's UK month, as `"2026-10"`, and refuses a moment with no offset.
- `bounds(month)` gives the UTC start of a UK month and the UTC start of the next.
- `by_period(events)` gives the ids of the events per month of their event time, in the order they happened.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/52   # this step's folder: 52 is step 5.2
python main.py
```

It prints October's bounds in UTC, the events of each month, and October's events that grouping by received time would file under November.

## Recap and next

Each event now counts for the UK month it happened in, whenever it reached us. **Next:** step 5.3 decides when a month has all its events, so that it can be reported: a watermark from the contract's lateness limit.
