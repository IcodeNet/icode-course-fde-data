# A consumer you can restart

## Concept

**The goal of this step:** read acme-logistics' delivery events from Kafka into a store, so that the program can stop at any moment, start again, and still hold every event exactly once. Detention charges are checked against these events in step 5.5, so an event lost or counted twice changes money.

**The goal of Module 5.** [Modules 1 to 4](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/10/README.md) make the batch files trustworthy: landed once, read against their contracts, priced exactly and joined without multiplying money. [Step 0.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/02/README.md)'s last finding is still open: delivery events that reached acme-logistics after the October check ran. Detention charges (a fee for a driver kept waiting) can only be checked against those events: an arrival and a departure prove how long a driver waited. Events do not come as a monthly file. They come one by one, as a **stream**, from drivers' handsets. This module reads that stream without losing an event (5.1), places each event in the month it happened, in UK time (5.2), decides when a month has all its events (5.3), corrects a month that an even later event changes (5.4), and checks each detention line against the events (5.5). It is the stream part of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor) that Module 8 builds.

**Kafka, in plain words.** [Kafka](https://kafka.apache.org/documentation/) is a system that carries streams of events between programs. Programs that send events are **producers**; programs that read them are **consumers**. Events are kept in a **topic** (here `delivery-events`), in order, and each event's place in the topic is its **offset**: 0, 1, 2 and so on. A topic is split into **partitions**, each with its own offsets; this step's topic has one, which is enough to show the idea. Kafka does not delete an event when it is read. Instead, each **consumer group** (the programs that share one job, here `detention-check`) tells Kafka the offset of the next event it wants: this is a **commit**. When a consumer starts again, Kafka hands it events from its group's committed offset.

`topic.jsonl` holds the topic: 17 messages, one per line, each the JSON text of one event, in the order acme-logistics received them. They hold 16 events, because one handset sent EV-003 twice. Every event is invented.

## Theory

**The order of "store" and "commit" decides what a crash does.** A consumer does two things with each event: it stores it, and it commits its offset. A program can stop between the two at any moment (a crash, a deployment, a power cut). [Kafka's design documentation](https://kafka.apache.org/42/design/design/) describes both orders. If the consumer commits first and then stores, "there is a possibility that the consumer process crashes after saving its position but before saving the output of its message processing": the event is never stored, and the next run starts after it. That is **at-most-once** delivery: "Messages may be lost but are never redelivered." If it stores first and then commits, it "crashes after processing messages but before saving its position", and "the first few messages it receives will already have been processed". That is **at-least-once** delivery: "Messages are never lost but may be redelivered." Losing a departure means a detention charge looks unproven; storing it twice is harmless if the store keeps each event once. So `consume` stores, then commits.

**A store that keeps each event once.** At-least-once means repeats, and repeats also come from the source: a handset with a weak signal sends an event again when it gets no answer, which is why EV-003 is in the topic twice. So the store refuses a second copy by itself. Each event has a key, its `event_id` ([step 0.1](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/01/README.md)'s contract names it), and the `events` table makes it the **primary key**, so the database refuses a second row with the same id. `INSERT ... ON CONFLICT (event_id) DO NOTHING` (SQLite's [upsert](https://www.sqlite.org/lang_upsert.html)) then keeps the first row and does nothing else, and the cursor's `rowcount` says whether a row was added. This is the idea of an **idempotency key** from [course 1's step 4.5](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/48/README.md): doing the same thing twice has the same effect as doing it once. Kafka's documentation says the same: "In many cases messages have a primary key and so the updates are idempotent". [Course 4's step 4.3](https://github.com/IcodeNet/icode-course-fde-retrieval/blob/main/course/exercises/44/README.md) builds a queue of jobs in PostgreSQL, where a job can also run twice, after its worker's lease runs out, so each job is written to be safe to run again. Do not use `INSERT OR REPLACE`: it also stores the event once, but replaces the first row with the copy, so the row no longer says which message first brought it.

**Commit the store before Kafka.** SQLite, like most databases, keeps a change in a **transaction** until `con.commit()` makes it permanent; if the program stops before that, the change is gone. So `store_event` commits its row before it returns, and only then does `consume` commit the offset to Kafka. The tests "kill" the program by closing its connection without committing, then open the store again.

**What the client does by default, and why this step changes it.** The consumer here uses [confluent-kafka](https://docs.confluent.io/platform/current/clients/confluent-kafka-python/html/index.html), the Python client built on librdkafka. Two of librdkafka's [defaults](https://github.com/confluentinc/librdkafka/blob/v2.16.0/CONFIGURATION.md) work against this step, so `CONFIG` in `main.py` changes them:

| Setting | Default | What the default does | This step |
|---|---|---|---|
| `enable.auto.commit` | `true` | "Automatically and periodically commit offsets in the background", every 5,000 milliseconds (`auto.commit.interval.ms`), whether or not the events are stored yet | `false`: commit by hand, after the store |
| `auto.offset.reset` | `largest` | A group with no committed offset starts at the end of the topic, after every event already sent | `earliest`: a new group reads the topic from its start |

`commit(message=...)` commits "the message's offset+1", because, as the client's own documentation says, "committed offsets reflect the next message to be consumed, **not** the last message consumed". `asynchronous=False` makes the call wait until Kafka has recorded the commit. `poll` gives one message, or None when none arrives in time. Its documentation adds: "The application must check the returned Message object's Message.error() method". A message can be an error, with no event in it. `consume` stops with that error instead of reading on.

**The fake broker.** The tests play Kafka with `FakeBroker` in `main.py`. It holds the topic's messages and each group's committed offset, and outlives its consumers, as Kafka outlives a program that crashes. `broker.consumer()` gives a `FakeConsumer` with the two calls `consume` uses, `poll` and `commit`, returning confluent-kafka's own `Message`. `crash_before_commit=n` stops the program at its n-th commit, before the offset is recorded; `crash_after_commit=n` just after. The same `consume` runs against a real broker, because it uses only what both have (the `Consumer` protocol in `main.py`). `tests/test_library_behaviour.py` in the course repository checks that confluent-kafka's `Consumer` and `Message` have the methods the fake plays.

**What the step does not do.** It reads one partition; a real topic has many, and a consumer commits each one's offset. It does not cover a group whose partitions move between consumers (a **rebalance**), Kafka's transactions (one way to get "exactly once"), or a message that cannot be read as an event, which a real pipeline puts aside for a person instead of stopping. A real consumer also keeps polling for ever; this one stops at the first empty poll, so that its tests and `python main.py` end.

## Check questions

```question
id: commit-order
prompt: A consumer commits each event's offset and then stores the event. It crashes between the two. What happens to that event?
options:
  - It is stored twice when the consumer starts again
  - It is lost, because the next run starts after the committed offset
  - Nothing, because Kafka sends it again anyway
answer: It is lost, because the next run starts after the committed offset
explanation: >-
  Commit-then-store is at-most-once: Kafka hands the next run the events after the committed offset, and the one in
  between is never stored. Store-then-commit repeats it instead, and a store keyed by event_id makes the repeat
  harmless.
```

```question
id: repeats-from-source
prompt: The consumer never crashes. Can the store still be offered the same event twice?
options:
  - No, Kafka removes copies
  - Yes, because a handset sends an event again when it gets no answer, so the topic can hold it twice
  - Only if auto-commit is on
answer: Yes, because a handset sends an event again when it gets no answer, so the topic can hold it twice
explanation: >-
  EV-003 is in the topic twice. Repeats come from crashes and from the source, so the store refuses a second copy by
  its primary key, whatever caused it.
```

```question
id: auto-commit
prompt: Why does CONFIG set enable.auto.commit to false?
options:
  - Because automatic commits are slower
  - Because the default commits offsets in the background every few seconds, which can be before an event is stored, so a crash can lose it
  - Because Redpanda does not support automatic commits
answer: Because the default commits offsets in the background every few seconds, which can be before an event is stored, so a crash can lose it
explanation: >-
  librdkafka's default commits periodically in the background, whether or not the program has stored the events.
  Committing by hand after the store keeps the order that makes a crash repeat events instead of losing them.
```

```question
id: why-commit-database
prompt: In your own words, why must store_event commit its row to SQLite before consume commits the offset to Kafka?
answer: >-
  Because a row that is not committed is lost if the program stops, while the Kafka commit says the event is done.
  If Kafka's commit came first, or the row were never committed, a crash after the Kafka commit would leave the event
  neither stored nor read again.
explanation: >-
  Both the store and Kafka keep their own record, and each must be permanent in the right order: first the event,
  then the position that says it is safe.
```

## Hands-on

`main.py` holds `Event` (one delivery event, with times that carry their offset from UTC), `read_event`, `CONFIG`, the `Consumer` protocol, `FakeBroker` and `FakeConsumer`, `load_topic`, `count` and `run_on_redpanda`. Write three functions, and read `test_main.py` first:

- `open_store(path)` opens the SQLite store and creates its `events` table, keyed by `event_id`.
- `store_event(con, event, message)` stores an event once, commits it, and says whether it was new.
- `consume(consumer, con)` reads until an empty poll, stores each event, then commits its message.

Press **Run tests**. Red at the start is normal; the tests of the given topic and `CONFIG` pass from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/50   # this step's folder: 50 is step 5.1
python main.py
```

It crashes the first run at its eighth commit, starts again from the committed offset, and ends with 16 events, each once.

**Optional: a real broker on your computer.** No test needs it, and no account is needed. With [Docker](https://docs.docker.com/get-started/get-docker/) on your computer, start one Redpanda broker (a Kafka-compatible broker that runs in one container) from [Redpanda's single-broker set-up](https://docs.redpanda.com/labs/docker-compose/single-broker/): download its `docker-compose.yml` from that page into a folder of its own, and run `docker compose up -d` in that folder. Its broker answers at `localhost:19092`. Then run `python main.py --broker localhost:19092`: it sends the topic's 17 messages and consumes them with `CONFIG`. Each run keeps its store in a new temporary folder, so a second run sends the 17 messages again, the group reads only the new copies (from its committed offset, 17), and the new store keeps the 16 events once more. `docker compose down -v` in the same folder deletes the containers and their data.

## Recap and next

The consumer now stores every event before its offset is committed, and the store keeps each event once, so a crash repeats events and never loses one. **Next:** step 5.2 places each stored event in the month it happened, in UK time, not the month it reached us.
