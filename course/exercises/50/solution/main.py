"""Step 5.1: a consumer of delivery events that can stop at any moment and start again, losing no event and storing
none twice.

acme-logistics' telematics sends each delivery event (an arrival, a departure, a signature) to a Kafka topic, and this
consumer reads them into a store, one table in SQLite. Kafka remembers, for each consumer group, the offset (the
position in the topic) of the next message to read: the consumer commits it. This step commits an offset only after
its event is stored, so a crash repeats events instead of losing them, and the store keeps each event id once, so a
repeat changes nothing. The tests play Kafka with `FakeBroker`, which delivers `topic.jsonl` and crashes on cue.
Every event is invented. Run it with `python main.py`, or `python main.py --broker localhost:19092` against Redpanda.
"""

import sqlite3
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, NamedTuple, Protocol

from confluent_kafka import Message
from pydantic import AwareDatetime, BaseModel

HERE = Path(__file__).parent
TOPIC = "delivery-events"
GROUP = "detention-check"
# The settings of a real consumer, from librdkafka's configuration (the library under confluent-kafka). Each one is
# what this step does by hand: commit only after the event is stored, and read a new group's topic from its start.
CONFIG: dict[str, str | bool] = {
    "group.id": GROUP,
    # Its default, true, commits "automatically and periodically ... in the background", whatever is stored.
    "enable.auto.commit": False,
    # Its default, "largest", starts a group with no committed offset at the end, after every event already sent.
    "auto.offset.reset": "earliest",
}


class Event(BaseModel):
    """One delivery event, as the driver's handset sends it. Every time carries its offset from UTC. Given."""

    event_id: str
    consignment_ref: str
    kind: Literal["arrived", "departed", "signed"]
    postcode: str
    event_time: AwareDatetime
    received_time: AwareDatetime


def read_event(value: bytes) -> Event:
    """A message's value, JSON text, read as an `Event`. Given."""
    return Event.model_validate_json(value)


class Consumer(Protocol):
    """What this step uses of a Kafka consumer: confluent-kafka's `Consumer` and `FakeConsumer` both have it. Given."""

    def poll(self, timeout: float = -1) -> Message | None: ...

    def commit(self, *, message: Message, asynchronous: Literal[False]) -> Any: ...


class Crash(Exception):
    """The program stops here, as when the computer loses power. Given."""


@dataclass
class FakeBroker:
    """A Kafka topic with one partition, in memory, and the offset each consumer group has committed. Given.

    A real topic has many partitions, each with its own offsets; one is enough to show the order of store and commit.
    The broker outlives its consumers, as Kafka outlives a program that crashes.
    """

    values: list[bytes]
    committed: dict[str, int] = field(default_factory=dict)

    def consumer(
        self, group: str = GROUP, *, crash_before_commit: int | None = None, crash_after_commit: int | None = None
    ) -> "FakeConsumer":
        """A consumer in `group` that starts at the group's committed offset, or at 0, as `auto.offset.reset`
        "earliest" does. It raises `Crash` at its n-th commit: before the offset is recorded, or just after."""
        return FakeConsumer(self, group, crash_before_commit, crash_after_commit)


@dataclass
class FakeConsumer:
    """Plays confluent-kafka's `Consumer`: `poll` gives the next message, or None when there is none yet, and
    `commit(message=..., asynchronous=False)` records the message's offset plus 1, "the next message to be
    consumed", and refuses an asynchronous commit, which this step never makes. Given."""

    broker: FakeBroker
    group: str
    crash_before_commit: int | None = None
    crash_after_commit: int | None = None
    commits: int = 0
    position: int = field(init=False)

    def __post_init__(self) -> None:
        self.position = self.broker.committed.get(self.group, 0)

    def poll(self, timeout: float = -1) -> Message | None:
        if self.position >= len(self.broker.values):
            return None
        message = Message(topic=TOPIC, partition=0, offset=self.position, value=self.broker.values[self.position])
        self.position += 1
        return message

    def commit(self, *, message: Message, asynchronous: Literal[False]) -> Any:
        if asynchronous is not False:
            raise ValueError("commit with asynchronous=False, so that the call waits until Kafka has recorded it")
        self.commits += 1
        if self.commits == self.crash_before_commit:
            raise Crash(f"the computer stopped before commit {self.commits}")
        offset = message.offset()
        assert offset is not None
        self.broker.committed[self.group] = offset + 1
        if self.commits == self.crash_after_commit:
            raise Crash(f"the computer stopped after commit {self.commits}")
        return []


def load_topic(path: Path = HERE / "topic.jsonl") -> FakeBroker:
    """The topic as Kafka holds it: one message per line of `topic.jsonl`, in offset order. Given."""
    return FakeBroker([line.encode() for line in path.read_text(encoding="utf-8").splitlines() if line])


class Consumed(NamedTuple):
    """What one run of `consume` did: events stored for the first time, and repeats of events already stored."""

    stored: int
    repeated: int


def open_store(path: Path) -> sqlite3.Connection:
    """The SQLite store at `path`, with its table `events` created if it is not there yet.

    One row per event: the fields of `Event` in their order, each as text, with `event_id` as the primary key, so the
    database itself refuses a second row with the same id; then `partition` and `message_offset`, whole numbers, from
    the message that brought it.
    """
    con = sqlite3.connect(path)
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS events (
            event_id TEXT PRIMARY KEY,
            consignment_ref TEXT NOT NULL,
            kind TEXT NOT NULL,
            postcode TEXT NOT NULL,
            event_time TEXT NOT NULL,
            received_time TEXT NOT NULL,
            partition INTEGER NOT NULL,
            message_offset INTEGER NOT NULL
        )
        """
    )
    con.commit()
    return con


def store_event(con: sqlite3.Connection, event: Event, message: Message) -> bool:
    """Store `event`, brought by `message`, once: True if it is new, False if its `event_id` is already stored.

    A repeat keeps the first row as it is. The row is committed to the database before this returns, so it survives
    a crash that comes after. Times are written with `isoformat()`.
    """
    cursor = con.execute(
        """
        INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (event_id) DO NOTHING
        """,
        (
            event.event_id,
            event.consignment_ref,
            event.kind,
            event.postcode,
            event.event_time.isoformat(),
            event.received_time.isoformat(),
            message.partition(),
            message.offset(),
        ),
    )
    con.commit()
    return cursor.rowcount == 1


def consume(consumer: Consumer, con: sqlite3.Connection, timeout: float = 1.0) -> Consumed:
    """Read messages until `poll(timeout)` gives None, storing each event before its offset is committed.

    - A message whose `error()` is not None raises RuntimeError: "Kafka error at offset <offset>: <error>", and
      nothing after it is read.
    - Each event is stored with `store_event`, then its message committed with `commit(message=...,
      asynchronous=False)`, so the commit waits until Kafka has recorded it.
    - A real consumer keeps polling; this one stops at the first empty poll, so the tests and `python main.py` end.
    """
    stored = repeated = 0
    while (message := consumer.poll(timeout)) is not None:
        if message.error() is not None:
            raise RuntimeError(f"Kafka error at offset {message.offset()}: {message.error()}")
        value = message.value()
        assert value is not None
        if store_event(con, read_event(value), message):
            stored += 1
        else:
            repeated += 1
        consumer.commit(message=message, asynchronous=False)
    return Consumed(stored, repeated)


def count(con: sqlite3.Connection) -> int:
    """How many events the store holds. Given."""
    (rows,) = con.execute("SELECT count(*) FROM events").fetchone()
    return int(rows)


def run_on_redpanda(broker: str) -> None:
    """Optional: send `topic.jsonl` to a real broker, such as Redpanda on this computer, and consume it with this
    step's `consume` and `CONFIG`. No test runs it. Given."""
    from confluent_kafka import Consumer as KafkaConsumer
    from confluent_kafka import Producer

    # Redpanda's dev-container mode, which its single-broker set-up uses, creates a topic the first time one is sent.
    producer = Producer({"bootstrap.servers": broker})
    for value in load_topic().values:
        producer.produce(TOPIC, value)
    producer.flush(10)
    consumer = KafkaConsumer({**CONFIG, "bootstrap.servers": broker})
    consumer.subscribe([TOPIC])
    with tempfile.TemporaryDirectory() as folder:
        con = open_store(Path(folder) / "events.sqlite")
        try:
            print(f"From {broker}: {consume(consumer, con, timeout=10.0)}; the store holds {count(con)} events.")
        finally:
            consumer.close()
            con.close()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--broker"]:
        run_on_redpanda(sys.argv[2])
        sys.exit()
    broker = load_topic()
    print(f"The topic holds {len(broker.values)} messages.")
    with tempfile.TemporaryDirectory() as folder:
        con = open_store(Path(folder) / "events.sqlite")
        try:
            consume(broker.consumer(crash_before_commit=8), con)
        except Crash as crash:
            print(f"First run: {crash}. Stored: {count(con)}; committed offset: {broker.committed[GROUP]}.")
        con.close()
        con = open_store(Path(folder) / "events.sqlite")
        print(f"Second run, from offset {broker.committed[GROUP]}: {consume(broker.consumer(), con)}.")
        print(f"The store holds {count(con)} events, each once.")
        con.close()
