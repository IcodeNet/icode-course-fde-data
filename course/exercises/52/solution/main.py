"""Step 5.2: place each delivery event in the month it happened, in UK time, not the month it reached us.

Each event has two times: when it happened (event time) and when it reached acme-logistics (received time, which is
processing time from the pipeline's side). acme-logistics reports by calendar month in UK time, as its customers and
carriers count them, and the UK's clocks are one hour ahead of UTC in British Summer Time. This step works out the
month of a moment, the UTC start and end of a month, and groups October's events by when they happened. Every event
is invented. Run it with `python main.py`.
"""

import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, BaseModel

HERE = Path(__file__).parent
# The UK's time zone in the IANA time zone database: GMT in winter, British Summer Time (UTC+1) in summer.
UK = ZoneInfo("Europe/London")


class Event(BaseModel):
    """One delivery event, as the driver's handset sends it. Every time carries its offset from UTC. Given."""

    event_id: str
    consignment_ref: str
    kind: Literal["arrived", "departed", "signed"]
    postcode: str
    event_time: AwareDatetime
    received_time: AwareDatetime


def load_events(path: Path = HERE / "events.jsonl") -> list[Event]:
    """The stored events, one JSON object per line, in the order of their ids. Given."""
    return [Event.model_validate(json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines() if line]


def period(moment: datetime) -> str:
    """The month `moment` falls in, in UK time, written "YYYY-MM", such as "2026-10".

    A moment with no offset from UTC (a naive datetime) raises ValueError: "<moment> has no offset from UTC, so it is
    not a moment", because Python would read it in this computer's own time zone.
    """
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError(f"{moment.isoformat()} has no offset from UTC, so it is not a moment")
    return moment.astimezone(UK).strftime("%Y-%m")


def bounds(month: str) -> tuple[datetime, datetime]:
    """The first moment of `month` ("YYYY-MM") and the first moment of the next month, both midnight in UK time,
    given in UTC. The start belongs to the month and the end does not."""
    start = date.fromisoformat(f"{month}-01")
    after = date(start.year + start.month // 12, start.month % 12 + 1, 1)
    return (
        datetime(start.year, start.month, 1, tzinfo=UK).astimezone(UTC),
        datetime(after.year, after.month, 1, tzinfo=UK).astimezone(UTC),
    )


def by_period(events: list[Event]) -> dict[str, list[str]]:
    """The ids of `events` per month of their event time, in UK time.

    The months are in order, and each month's ids in the order the events happened (by event time, then by id).
    """
    grouped: dict[str, list[str]] = {}
    for event in sorted(events, key=lambda event: (event.event_time, event.event_id)):
        grouped.setdefault(period(event.event_time), []).append(event.event_id)
    return dict(sorted(grouped.items()))


if __name__ == "__main__":
    events = load_events()
    start, end = bounds("2026-10")
    print(f"October 2026 in UK time runs from {start.isoformat()} to {end.isoformat()}, in UTC.")
    for month, ids in by_period(events).items():
        print(f"By event time, {month} holds {', '.join(ids)}.")
    moved = [e.event_id for e in events if (period(e.event_time), period(e.received_time)) == ("2026-10", "2026-11")]
    print(f"By received time, November would also hold October's {', '.join(moved)}.")
