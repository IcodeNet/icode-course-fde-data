"""Step 5.3: report a month only when no more of its events are expected, with a watermark from the contract.

Events reach acme-logistics late and out of order. The delivery-events contract (version 2) promises that an event
arrives within 72 hours of happening. So at any moment `now`, every event that happened before `now` minus 72 hours
has arrived: that moment is the watermark, and a month whose end is at or before it is complete and can be reported.
This step works out the watermark and the state of each month at `now`: closed (reported) or still open, and the
events that came after their month closed. Every event is invented. Run it with `python main.py`.
"""

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, BaseModel, Field

HERE = Path(__file__).parent
UK = ZoneInfo("Europe/London")
# The kinds of delivery event, in the order a report lists them.
KINDS = ("arrived", "departed", "signed")


class Event(BaseModel):
    """One delivery event, as the driver's handset sends it. Every time carries its offset from UTC. Given."""

    event_id: str
    consignment_ref: str
    kind: Literal["arrived", "departed", "signed"]
    postcode: str
    event_time: AwareDatetime
    received_time: AwareDatetime


class EventsContract(BaseModel):
    """What the delivery events promise, as step 0.1 writes a contract. Given."""

    id: str
    version: str
    owner: str
    key: list[str]
    fields: list[str]
    # The latest an event may arrive, in hours after it happened.
    max_delay_hours: int = Field(ge=1)


class Month(BaseModel):
    """What a month holds: how many events of each kind (every kind in `KINDS`, 0 if none), and their ids, sorted."""

    counts: dict[str, int]
    event_ids: list[str]


class Status(BaseModel):
    """Each month's state at a moment: closed (complete, so reported) or open, and the late events."""

    watermark: datetime
    # Each closed month as it was when it closed: only the events received by then.
    closed: dict[str, Month]
    # Each open month, with every event received so far.
    open: dict[str, Month]
    # Events received after their month closed, by the time they were received, then by id.
    late: list[str]


def load_events(path: Path = HERE / "events.jsonl") -> list[Event]:
    """The stored events, one JSON object per line, in the order of their ids. Given."""
    return [Event.model_validate(json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines() if line]


def load_contract(path: Path = HERE / "contract.json") -> EventsContract:
    """Version 2 of the delivery-events contract. Given."""
    return EventsContract.model_validate_json(path.read_text(encoding="utf-8"))


def period(moment: datetime) -> str:
    """The month `moment` falls in, in UK time, "YYYY-MM", as step 5.2 writes it. Given."""
    if moment.utcoffset() is None:
        raise ValueError(f"{moment.isoformat()} has no offset from UTC, so it is not a moment")
    return moment.astimezone(UK).strftime("%Y-%m")


def bounds(month: str) -> tuple[datetime, datetime]:
    """The UTC start of a UK month and the UTC start of the next, as step 5.2 writes them. Given."""
    start = date.fromisoformat(f"{month}-01")
    after = date(start.year + start.month // 12, start.month % 12 + 1, 1)
    return (
        datetime(start.year, start.month, 1, tzinfo=UK).astimezone(UTC),
        datetime(after.year, after.month, 1, tzinfo=UK).astimezone(UTC),
    )


def month_of(events: list[Event]) -> Month:
    """The counts and ids of `events`. Given."""
    return Month(
        counts={kind: sum(event.kind == kind for event in events) for kind in KINDS},
        event_ids=sorted(event.event_id for event in events),
    )


def watermark(now: datetime, contract: EventsContract) -> datetime:
    """The moment up to which every event has arrived, at `now`: `now` minus the contract's lateness limit."""
    return now - timedelta(hours=contract.max_delay_hours)


def status(events: list[Event], now: datetime, contract: EventsContract) -> Status:
    """Each month's state at `now`, whatever order `events` are in.

    - Only events received at or before `now` count: the others have not reached us yet.
    - A month is closed when its end (`bounds`) is at or before the watermark. It closed at its end plus the lateness
      limit, and holds the events of the month received at or before that moment.
    - An event of a closed month received after the month closed is late: it is in `late`, not in the month, and a
      month with only late events is closed and empty.
    - Every other month with an event is open, and holds every event of the month received so far.
    - Months are in order, each built with `month_of`.
    """
    mark = watermark(now, contract)
    limit = timedelta(hours=contract.max_delay_hours)
    on_time: dict[str, list[Event]] = {}
    so_far: dict[str, list[Event]] = {}
    late: list[Event] = []
    for event in events:
        if event.received_time > now:
            continue
        month = period(event.event_time)
        end = bounds(month)[1]
        if end > mark:
            so_far.setdefault(month, []).append(event)
            continue
        closed = on_time.setdefault(month, [])
        if event.received_time <= end + limit:
            closed.append(event)
        else:
            late.append(event)
    return Status(
        watermark=mark,
        closed={month: month_of(found) for month, found in sorted(on_time.items())},
        open={month: month_of(found) for month, found in sorted(so_far.items())},
        late=[event.event_id for event in sorted(late, key=lambda event: (event.received_time, event.event_id))],
    )


if __name__ == "__main__":
    events, contract = load_events(), load_contract()
    for text in ("2026-11-02T08:00:00+00:00", "2026-11-04T00:00:00+00:00", "2026-11-06T12:00:00+00:00"):
        now = datetime.fromisoformat(text)
        state = status(events, now, contract)
        print(f"At {now.isoformat()}, the watermark is {state.watermark.isoformat()}.")
        for month, held in state.closed.items():
            print(f"    {month} closed: {held.counts}")
        for month, held in state.open.items():
            print(f"    {month} open so far: {held.counts}")
        if state.late:
            print(f"    Late, for step 5.4: {', '.join(state.late)}")
