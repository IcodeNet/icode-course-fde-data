"""Tests for step 5.1. They read the invented topic beside main.py through `FakeBroker`, which plays Kafka in memory
and crashes on cue, and keep the SQLite store in a temporary folder."""

import sqlite3
from pathlib import Path

import pytest
from confluent_kafka import KafkaError, Message

from main import (
    CONFIG,
    GROUP,
    TOPIC,
    Crash,
    FakeBroker,
    consume,
    count,
    load_topic,
    open_store,
    read_event,
    store_event,
)

MESSAGES = load_topic().values
EVENT_IDS = sorted({read_event(value).event_id for value in MESSAGES})


def stored_ids(con: sqlite3.Connection) -> list[str]:
    return [row[0] for row in con.execute("SELECT event_id FROM events ORDER BY event_id")]


def restart(path: Path, con: sqlite3.Connection) -> sqlite3.Connection:
    """The program dies and starts again: the old connection goes, with anything it never committed."""
    con.close()
    return open_store(path)


# The given topic and settings


def test_the_topic_holds_17_messages_and_16_events_because_one_handset_sent_ev_003_twice():
    assert len(MESSAGES) == 17
    assert len(EVENT_IDS) == 16
    assert [read_event(value).event_id for value in MESSAGES].count("EV-003") == 2


def test_the_real_consumers_settings_commit_by_hand_and_read_a_new_group_from_the_start():
    assert CONFIG == {"group.id": GROUP, "enable.auto.commit": False, "auto.offset.reset": "earliest"}


# open_store and store_event


def test_the_store_has_its_table_and_starts_empty(tmp_path: Path):
    con = open_store(tmp_path / "events.sqlite")
    assert count(con) == 0
    columns = [row[1] for row in con.execute("PRAGMA table_info(events)")]
    assert columns[:6] == ["event_id", "consignment_ref", "kind", "postcode", "event_time", "received_time"]


def test_opening_the_store_again_keeps_what_it_holds(tmp_path: Path):
    con = open_store(tmp_path / "events.sqlite")
    store_event(con, read_event(MESSAGES[0]), Message(topic=TOPIC, partition=0, offset=0, value=MESSAGES[0]))
    assert count(restart(tmp_path / "events.sqlite", con)) == 1


def test_an_event_is_stored_once_and_a_repeat_keeps_the_first_row(tmp_path: Path):
    con = open_store(tmp_path / "events.sqlite")
    event = read_event(MESSAGES[0])
    assert store_event(con, event, Message(topic=TOPIC, partition=0, offset=0, value=MESSAGES[0])) is True
    assert store_event(con, event, Message(topic=TOPIC, partition=0, offset=9, value=MESSAGES[0])) is False
    assert con.execute("SELECT event_id, message_offset FROM events").fetchall() == [(event.event_id, 0)]


def test_a_stored_row_holds_the_event_as_sent(tmp_path: Path):
    con = open_store(tmp_path / "events.sqlite")
    event = read_event(MESSAGES[0])
    store_event(con, event, Message(topic=TOPIC, partition=0, offset=0, value=MESSAGES[0]))
    assert con.execute("SELECT * FROM events").fetchone() == (
        "EV-009",
        "ACM-104230",
        "arrived",
        "NG7 9ZX",
        "2026-10-01T00:40:00+01:00",
        "2026-10-01T00:40:06+01:00",
        0,
        0,
    )


def test_a_stored_event_survives_a_crash_right_after_it(tmp_path: Path):
    con = open_store(tmp_path / "events.sqlite")
    store_event(con, read_event(MESSAGES[0]), Message(topic=TOPIC, partition=0, offset=0, value=MESSAGES[0]))
    assert stored_ids(restart(tmp_path / "events.sqlite", con)) == ["EV-009"]


# consume


def test_one_run_stores_every_event_once_and_commits_the_whole_topic(tmp_path: Path):
    broker = load_topic()
    con = open_store(tmp_path / "events.sqlite")
    assert consume(broker.consumer(), con) == (16, 1)
    assert stored_ids(con) == EVENT_IDS
    assert broker.committed[GROUP] == 17


def test_a_second_run_reads_nothing_again(tmp_path: Path):
    broker = load_topic()
    con = open_store(tmp_path / "events.sqlite")
    consume(broker.consumer(), con)
    assert consume(broker.consumer(), con) == (0, 0)


@pytest.mark.parametrize("n", [1, 5, 6, 8, 17])
def test_a_crash_before_a_commit_repeats_an_event_and_loses_none(tmp_path: Path, n: int):
    broker = load_topic()
    path = tmp_path / "events.sqlite"
    con = open_store(path)
    with pytest.raises(Crash):
        consume(broker.consumer(crash_before_commit=n), con)
    # The n-th event is stored, and its offset is not committed: the next run reads it again.
    assert broker.committed.get(GROUP, 0) == n - 1
    con = restart(path, con)
    stored, repeated = consume(broker.consumer(), con)
    assert stored_ids(con) == EVENT_IDS
    assert stored + count_before(n) == 16
    assert repeated >= 1


def count_before(n: int) -> int:
    """How many distinct events the first n messages hold."""
    return len({read_event(value).event_id for value in MESSAGES[:n]})


@pytest.mark.parametrize("n", [1, 7, 16])
def test_a_crash_just_after_a_commit_loses_no_event(tmp_path: Path, n: int):
    broker = load_topic()
    path = tmp_path / "events.sqlite"
    con = open_store(path)
    with pytest.raises(Crash):
        consume(broker.consumer(crash_after_commit=n), con)
    assert broker.committed[GROUP] == n
    con = restart(path, con)
    consume(broker.consumer(), con)
    assert stored_ids(con) == EVENT_IDS


def test_crashes_at_every_commit_still_store_every_event_once(tmp_path: Path):
    broker = load_topic()
    path = tmp_path / "events.sqlite"
    con = open_store(path)
    for _ in range(40):
        try:
            consume(broker.consumer(crash_before_commit=2), con)
            break
        except Crash:
            con = restart(path, con)
    assert stored_ids(con) == EVENT_IDS
    assert broker.committed[GROUP] == 17


def test_the_fake_refuses_a_commit_that_does_not_wait():
    consumer = load_topic().consumer()
    message = consumer.poll()
    assert message is not None
    with pytest.raises(ValueError, match="asynchronous=False"):
        consumer.commit(message=message, asynchronous=True)  # type: ignore[arg-type]


class ErrorFirst:
    """A consumer whose first message is an error event, as confluent-kafka delivers one."""

    def __init__(self) -> None:
        self.commits = 0

    def poll(self, timeout: float = -1) -> Message | None:
        return Message(topic=TOPIC, partition=0, offset=4, error=KafkaError(KafkaError._TRANSPORT))

    def commit(self, *, message: Message, asynchronous: bool) -> None:
        self.commits += 1


def test_a_message_with_an_error_stops_the_consumer_and_commits_nothing(tmp_path: Path):
    consumer = ErrorFirst()
    with pytest.raises(RuntimeError, match="Kafka error at offset 4: .*Broker transport failure"):
        consume(consumer, open_store(tmp_path / "events.sqlite"))
    assert consumer.commits == 0


def test_an_empty_topic_stores_nothing(tmp_path: Path):
    assert consume(FakeBroker([]).consumer(), open_store(tmp_path / "events.sqlite")) == (0, 0)
