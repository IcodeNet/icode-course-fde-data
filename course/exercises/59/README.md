# Recap: what we learned

**The goal of this step:** go back over Module 5, step by step, so that you can say what each step solved, how, and what a team does at work, and can explain to a customer why a detention line can be "waiting for evidence" and how a late event changes a report without hiding the change.

Module 5 reads the stream of delivery events that proves detention charges, for the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor). [Step 0.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/02/README.md) shows that events reach acme-logistics late, after the October check ran. After this module, every event is stored once however often it is delivered, counted in the UK month it happened, reported when the contract says the month is complete, added as a correction when it is later than that, and used to back or dispute each detention line. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 5.1 · A consumer you can restart

- **The problem.** A consumer can stop between storing an event and committing its offset. Committing first loses the event (at-most-once); storing first repeats it (at-least-once). Handsets also send events twice, and the Kafka client commits in the background by default.
- **Our approach.** Store, commit the database, then commit the offset with `commit(message=..., asynchronous=False)`, with `enable.auto.commit` off and `auto.offset.reset` at `earliest`. The store's primary key, `event_id`, keeps each event once, with `ON CONFLICT DO NOTHING`. A fake broker plays Kafka and crashes before and after commits, and the tests expect every event once.
- **In production?** Yes. Teams pair at-least-once delivery with an idempotent store, commit per partition, handle rebalances, and put a message they cannot read aside for a person. Kafka's transactions are another way to get exactly-once, inside Kafka.

### 5.2 · Event time and processing time

- **The problem.** An event grouped by the time it reached us lands in the wrong month, and a month cut at midnight UTC is an hour off in British Summer Time.
- **Our approach.** Each event goes in the UK month of its event time, with `ZoneInfo("Europe/London")`; `bounds` gives a month's UTC start and end (October 2026 runs from 23:00 UTC on 30 September to midnight UTC on 1 November); a time with no offset is refused.
- **In production?** Yes. Pipelines store times in UTC with their offset, report in the business's time zone, and keep the time zone database up to date, which is why the course pins `tzdata`.

### 5.3 · Out of order: watermarks

- **The problem.** Events arrive out of order, so a newer event says nothing about an older one still on its way, and waiting for "everything" never ends.
- **Our approach.** The contract's lateness limit (72 hours, version 2) gives the watermark: `now` minus 72 hours. A month closes when its end is at or before the watermark, holds the events received by then, and keeps later ones apart, as late. The tests shuffle the events and expect the same answer.
- **In production?** Yes. Stream engines such as Apache Flink and Spark's structured streaming close windows with watermarks, and teams agree the lateness limit with each source's owner, as part of its contract.

### 5.4 · Late events: corrections, not silence

- **The problem.** A late event dropped hides a wait; a report changed in place changes a number finance has seen, with no record.
- **Our approach.** Every version of a month's report is kept, frozen. A late event adds the next version, with its counts, what changed and why; an event already in the latest version, or a second copy, adds nothing; an event for a month never reported is refused.
- **In production?** Yes. Finance reports are versioned or restated with a reason, and the people who use them are told when a new version exists.

### 5.5 · Detention from events, joined to invoices

- **The problem.** A detention line bills for a wait that only the events prove. Pairing the first arrival with the last departure counts hours spent elsewhere, and a line whose departure has not arrived is not yet disproved.
- **Our approach.** `visits` pairs each arrival with the next departure at the same consignment and postcode, with Polars' `shift` over a written order. Free time is subtracted per visit, and each line is backed, not backed, or waiting for evidence while its month is open, with its reason.
- **In production?** Yes. The findings go to a person who approves or disputes the charge, and they are recomputed as late events arrive, so the decision is made on the evidence available, with the date it was available.

## Check questions

```question
id: recap-store-then-commit
prompt: Which order makes a crash repeat an event instead of losing it, and what makes the repeat harmless?
options:
  - Commit the offset, then store; Kafka removes the repeat
  - Store the event and commit the database, then commit the offset; the store's primary key on event_id keeps one copy
  - Store and commit at the same time; repeats cannot happen
answer: Store the event and commit the database, then commit the offset; the store's primary key on event_id keeps one copy
explanation: >-
  At-least-once delivery plus an idempotent store gives each event once in the store, which is what the detention
  check reads.
```

```question
id: recap-watermark
prompt: Why does October 2026 close at 00:00 UTC on 4 November, and not at midnight on 31 October?
options:
  - Because finance closes the books three days late
  - Because the contract lets an event arrive up to 72 hours after it happens, so October is complete only 72 hours after its end, at midnight UTC on 1 November
  - Because the watermark is the newest event time plus three days
answer: Because the contract lets an event arrive up to 72 hours after it happens, so October is complete only 72 hours after its end, at midnight UTC on 1 November
explanation: >-
  The watermark is now minus the lateness limit. In UK time, October ends at midnight UTC on 1 November: the clocks
  went back on 25 October, so the UK is on GMT again.
```

```question
id: recap-three-answers
prompt: In your own words, what are the three answers a detention line can get, and why is the third one needed?
answer: >-
  Backed, when every visit has its departure and the chargeable minutes are at least the billed ones; not backed,
  when they are fewer, or when the month is complete and a departure is still missing; and waiting for evidence,
  when a departure is missing but the month is still open. The third is needed because a missing event is not proof
  of anything until the contract's lateness limit has passed, so disputing the charge then would be wrong.
explanation: >-
  The findings follow the evidence as it arrives, and each one says why, so a person can wait, approve or dispute
  with the reason in hand.
```

## Further reading

- [Kafka's design: message delivery semantics](https://kafka.apache.org/42/design/design/), at-most-once, at-least-once and exactly-once
- [confluent-kafka for Python](https://docs.confluent.io/platform/current/clients/confluent-kafka-python/html/index.html), and [librdkafka's configuration](https://github.com/confluentinc/librdkafka/blob/v2.16.0/CONFIGURATION.md), with `enable.auto.commit` and `auto.offset.reset`
- [Redpanda's single-broker set-up](https://docs.redpanda.com/labs/docker-compose/single-broker/), for a real broker on your computer
- [SQLite's upsert](https://www.sqlite.org/lang_upsert.html), `ON CONFLICT DO NOTHING`
- [Python's `zoneinfo`](https://docs.python.org/3/library/zoneinfo.html), and [GOV.UK on when the clocks change](https://www.gov.uk/when-do-the-clocks-change)
- [Apache Flink on event time and watermarks](https://github.com/apache/flink/blob/release-2.2/docs/content/docs/concepts/time.md)
- [Polars' `Expr.over`](https://docs.polars.io/api/python/stable/reference/expressions/api/polars.Expr.over.html), window expressions over groups

**Next:** Module 6, lineage and data quality, starts with [step 6.1, lineage on every number](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/60/README.md).
