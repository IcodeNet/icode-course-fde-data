# Out of order: watermarks

## Concept

**The goal of this step:** decide, from the contract's lateness limit, the moment when October has all its events, so that October's detention is reported once, complete, and not while a departure is still on its way.

Step 5.2 puts each event in the UK month it happened. It does not say when a month is finished. Events reach acme-logistics late and out of order: on 2 November at 08:00, a November arrival (EV-007) has already reached us, but EV-016, a departure on 29 October, is still on a handset with no signal. A report that closes October as soon as a November event appears misses it, and a report that waits "until everything has arrived" never goes out, because nobody can know that everything has.

[Step 0.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/01/README.md)'s contract for the delivery events had no lateness limit. Its owner, the fleet systems lead, has agreed one: version 2, in `contract.json`, promises that an event arrives within **72 hours** of happening. `events.jsonl` holds step 5.2's 16 events. Both files are invented.

## Theory

**A watermark turns a promise into a moment.** If every event arrives within 72 hours of happening, then at any moment `now`, every event that happened before `now` minus 72 hours has already arrived. That moment is the **watermark**: the event time up to which the data is complete. A month is **closed**, and can be reported, once its end is at or before the watermark. Apache Flink, a stream engine, defines its watermarks the same way ([Flink's documentation on time](https://github.com/apache/flink/blob/release-2.2/docs/content/docs/concepts/time.md)): "A Watermark(t) declares that event time has reached time t in that stream, meaning that there should be no more elements from the stream with a timestamp t' <= t".

October 2026 ends at midnight UTC on 1 November (step 5.2), so with a 72-hour limit it closes at 00:00 UTC on 4 November:

| `now` (UTC) | Watermark | October | Why |
|---|---|---|---|
| 2 November, 08:00 | 30 October, 08:00 | open | An October event may still arrive; EV-016 has not |
| 4 November, 00:00 | 1 November, 00:00 | closed | Every October event that keeps the contract has arrived; EV-004, received on 2 November, is in it |
| 6 November, 12:00 | 3 November, 12:00 | closed, with one late event | EV-016 arrived on 6 November, 7 days and 17 hours after it happened |

**Never the newest event's time.** A tempting watermark is the time of the newest event seen: "an event from 1 November has arrived, so October is over". It is wrong here, because events do not arrive in order: a November arrival says nothing about an October departure still on a handset. Stream engines that build their watermark from the newest event time subtract a bound from it, for this reason. This step's contract makes its promise about the clock instead ("within 72 hours of happening"), so the watermark comes from `now`, and October closes on time even if the stream goes quiet.

**Events in any order give the same answer.** `status` reads the events in whatever order they are given and decides everything from each event's two times and `now`: an event counts only if it was received by `now`; it belongs to the month of its event time; a closed month holds the events received by the moment it closed (its end plus the limit), so the report does not change after it has gone out. An event of a closed month that arrives after that moment is **late**: it broke the contract, and `status` lists it apart, for step 5.4 to deal with, instead of quietly changing a month that finance has already seen. The tests shuffle the events and expect the same answer.

**The limit belongs to the contract, not to the code.** `watermark` reads `max_delay_hours` from the contract. When the owner agrees a different limit, the contract gets a new version, and the same code closes months at the new moment. A shorter limit closes October sooner and makes more events late: with 24 hours, October closes at midnight on 2 November, and EV-004, received at 07:31, is late.

**What the step does not do.** It does not change a closed month when a late event arrives; step 5.4 does, with a correction. It treats `now` as the moment the store is up to date: a pipeline that is behind in reading the topic must use the time it has read up to, not the wall clock.

## Check questions

```question
id: watermark-moment
prompt: The contract promises events within 72 hours. At 2026-11-04T00:00:00Z, what is the watermark, and is October (which ends at 2026-11-01T00:00:00Z) closed?
options:
  - The watermark is 2026-11-04T00:00:00Z, and October is closed
  - The watermark is 2026-11-01T00:00:00Z, and October is closed, because its end is at the watermark
  - The watermark is 2026-11-01T00:00:00Z, and October is still open until the watermark passes its end
answer: The watermark is 2026-11-01T00:00:00Z, and October is closed, because its end is at the watermark
explanation: >-
  The watermark is now minus the limit. Every event that happened before it has arrived, and October's last moment is
  just before its end, so October is complete.
```

```question
id: newest-event
prompt: On 2 November at 08:00, an arrival from 1 November has reached us. Why must October stay open?
options:
  - Because November has started, so October can close
  - Because events arrive out of order, and an October event may still arrive until 72 hours after October ends
  - Because the watermark only moves when an October event arrives
answer: Because events arrive out of order, and an October event may still arrive until 72 hours after October ends
explanation: >-
  The newest event time says nothing about events still on their way. EV-016, an October departure, arrives on
  6 November.
```

```question
id: late-not-in-month
prompt: EV-016 arrives after October closed. Why does status list it as late instead of adding it to October?
options:
  - Because late events are wrong and should be dropped
  - Because October has already been reported, so changing it quietly would make the report finance saw differ from the data, with no record of why
  - Because a closed month cannot hold departures
answer: Because October has already been reported, so changing it quietly would make the report finance saw differ from the data, with no record of why
explanation: >-
  A closed month stays as it was reported. The late event is kept, apart, and step 5.4 turns it into a correction
  that says what changed and why.
```

```question
id: shorter-limit
prompt: In your own words, what changes if the owner agrees a lateness limit of 24 hours instead of 72?
answer: >-
  The contract gets a new version with max_delay_hours 24. October closes 48 hours sooner, at midnight on
  2 November, so it is reported sooner, and more events are late: EV-004, received on 2 November at 07:31, becomes a
  late event instead of part of October.
explanation: >-
  The limit trades speed against completeness. It is agreed with the source's owner, written in the contract and
  read by the code, so changing it changes no code.
```

## Hands-on

`main.py` holds `Event`, `EventsContract`, `load_events`, `load_contract`, step 5.2's `period` and `bounds`, `KINDS`, `Month`, `Status` and `month_of`. Write two functions, and read `test_main.py` first:

- `watermark(now, contract)` gives `now` minus the contract's lateness limit.
- `status(events, now, contract)` gives each month's state at `now`: closed or open, and the late events.

Press **Run tests**. Red at the start is normal; the test of the given contract passes from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/54   # this step's folder: 54 is step 5.3
python main.py
```

It prints the watermark and each month's state on 2, 4 and 6 November, and EV-016 as late on 6 November.

## Recap and next

October is now reported once, when the contract says it is complete, whatever order its events arrive in. **Next:** step 5.4 deals with the event that arrives after that: it reopens October with a correction that says what changed and why.
