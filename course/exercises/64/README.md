# Freshness and volume per source

## Concept

**The goal of this step:** know, at any moment, whether each source has sent what its contract promises (a load recent enough, with enough rows), and tell the person who answers for it when it has not, including when it has sent nothing at all.

Step 6.2 checks each load that arrives. It cannot see a load that never came, and a load of two rows where seven were due passes every one of its checks. These are the two questions every source's contract also answers ([step 0.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/01/README.md) writes "how late a row may arrive" into each contract): **freshness**, how long ago the newest load landed, and **volume**, how many rows it holds.

| File | What it holds |
|---|---|
| `sources.json` | Four sources, each with its owner, how recently its newest load must have landed (`fresh_within_hours`) and how many rows it must hold (`min_rows`) |
| `arrivals.json` | The landing log: every load that has landed so far, with its time and rows, in the order the log wrote them |

The step looks at the sources at 09:00 UTC on 3 November. Everything is invented.

## Theory

**Judge the newest load, found by its time.** Freshness and volume are about what the pipeline would read now: the newest load of each source. The newest is the one that **landed** last, not the last line of the log: a load re-logged after a retry, like `shipments-2026-11-01` here, is written last and is two days old. Taking the last entry would judge a load that landed 54.8 hours ago, against a limit of 26: the shipments would show as late but full, and nobody would see that the newest load holds two rows.

**Late, thin, missing.** For each source, at `now`:

| Alert | When | On 3 November |
|---|---|---|
| late | The newest load landed more than `fresh_within_hours` ago | delivery-events: 10.3 hours ago, against 6 |
| thin | The newest load holds fewer than `min_rows` rows | shipments: 2 rows, against 5 (a nightly export that stopped half-way) |
| missing | The source has never sent a load | northern-invoices: Acme Northern Freight has sent nothing |

A load exactly at the limit is on time, and a load with exactly `min_rows` rows is not thin; each limit says on which side its boundary falls, as step 6.2's do. A load dated after `now` (a clock set wrong at the source) has a negative age and is never late; this step does not check for one.

**Silence must raise an alert.** The easy code loops over the loads that arrived, and so says nothing about a source with none. That is the worst case: a carrier whose invoices never reach the pipeline is never checked, and every report looks complete. So `alerts` loops over the **sources** in their contracts, and a source with no load is an alert of its own. [Course 4's step 4.5](https://github.com/IcodeNet/icode-course-fde-retrieval/blob/main/course/exercises/48/README.md) makes the same point for documents: "a source that has never synced has no lag at all", and it must still alert. This step adds volume to course 4's freshness, because a file can arrive on time and still be wrong.

**The limits belong to the contracts.** `fresh_within_hours` and `min_rows` are agreed with each source's owner, like [step 5.3](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/54/README.md)'s lateness limit, so each alert names the owner to tell. A nightly export is due within 26 hours, a day and two hours of slack; a carrier's monthly invoices within 768 hours, 32 days.

**What the step does not do.** It does not stop a load; step 6.4's gate does, from step 6.2's checks. It checks a fixed minimum of rows; a team that sees volumes change with the season compares each load with the same day of recent weeks instead. It does not send the alerts anywhere.

## Check questions

```question
id: missing-source
prompt: Acme Northern Freight has never sent a load. What does a loop over the loads that arrived say about it?
options:
  - That it is late
  - Nothing at all, because it has no load to loop over, which is why alerts loops over the sources instead
  - That it is thin
answer: Nothing at all, because it has no load to loop over, which is why alerts loops over the sources instead
explanation: >-
  Silence is the failure that hides best. Every source in a contract is judged, and one with no load is an alert of
  its own.
```

```question
id: newest-by-time
prompt: The landing log writes shipments-2026-11-01 last, after shipments-2026-11-03. Which is the newest load?
options:
  - shipments-2026-11-01, because it is the last entry
  - shipments-2026-11-03, because it landed last
  - Both, because they are the same source
answer: shipments-2026-11-03, because it landed last
explanation: >-
  The log's order is the order of writing, not of landing. Taking the last entry would judge a two-day-old load full
  and miss the two-row load the pipeline would read.
```

```question
id: thin-passes-checks
prompt: The newest shipments load holds 2 rows, each complete, valid and unique. Why is that still an alert?
options:
  - Because 2 rows always fail step 6.2's checks
  - Because the contract promises at least 5 rows, and a load can pass every check on its rows and still be missing most of them
  - Because shipments must arrive in pairs
answer: Because the contract promises at least 5 rows, and a load can pass every check on its rows and still be missing most of them
explanation: >-
  Checks look at the rows that came. Volume compares them with the rows that should have come.
```

```question
id: why-owner-alert
prompt: In your own words, why does each alert carry the source's owner?
answer: >-
  Because only the source can send the missing load or explain the short one: the carrier's accounts lead for its
  invoices, the head of operations for the nightly export. Telling them, with the load and the limit, gets it fixed;
  a message to the pipeline's own team only reports it.
explanation: >-
  Freshness and volume are promises the source made, so the alert goes to the person who made them.
```

## Hands-on

`main.py` holds `Source`, `Arrival`, `Alert`, `load_sources` and `load_arrivals`. Write two functions, and read `test_main.py` first:

- `newest(source, arrivals)` gives the source's load that landed last, or None.
- `alerts(sources, arrivals, now)` gives every late, thin and missing alert at `now`.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/64   # this step's folder: 64 is step 6.3
python main.py
```

It prints the three alerts at 09:00 on 3 November, each with the person to tell.

## Recap and next

Every source is now judged on time and size against its contract, and a source that sends nothing is never silent. **Next:** step 6.4 puts a gate before the AI step, so that only a load that passed its checks is ever read.
