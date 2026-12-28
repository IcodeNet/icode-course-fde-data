"""Step 5.4: an event later than the watermark reopens its month with a correction, never a silent change.

October 2026 was reported to finance when step 5.3's watermark reached its end. EV-016, a departure on 29 October,
arrives on 6 November, after that. Dropping it hides a wait that a detention line may bill; adding it to October's
report in place changes a number finance has already seen, with no record. This step keeps every version of a
month's report and adds a new one for late events, which says what changed and why. Every event and report is
invented. Run it with `python main.py`.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, BaseModel, ConfigDict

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


class Report(BaseModel):
    """One version of a month's report, as sent to finance. A sent version never changes (`frozen`). Given."""

    model_config = ConfigDict(frozen=True)

    month: str
    version: int
    reported_at: AwareDatetime
    # How many events of each kind, every kind in `KINDS`.
    counts: dict[str, int]
    # The ids of the events the version holds, sorted.
    event_ids: tuple[str, ...]
    # The version this one corrects, or None for the first.
    corrects: int | None = None
    # What changed from the version it corrects, one line per kind: "departed: 4 to 5".
    changes: tuple[str, ...] = ()
    # Why this version exists.
    reason: str


def load_events(path: Path = HERE / "events.jsonl") -> list[Event]:
    """The stored events, one JSON object per line, in the order of their ids. Given."""
    return [Event.model_validate(json.loads(line)) for line in path.read_text(encoding="utf-8").splitlines() if line]


def load_reported(path: Path = HERE / "reported.json") -> list[Report]:
    """The reports sent so far, oldest first. Given."""
    return [Report.model_validate(report) for report in json.loads(path.read_text(encoding="utf-8"))["reports"]]


def period(moment: datetime) -> str:
    """The month `moment` falls in, in UK time, "YYYY-MM", as step 5.2 writes it. Given."""
    if moment.utcoffset() is None:
        raise ValueError(f"{moment.isoformat()} has no offset from UTC, so it is not a moment")
    return moment.astimezone(UK).strftime("%Y-%m")


def latest(reports: list[Report]) -> dict[str, Report]:
    """The highest version of each month's report, whatever order `reports` are in, months in order."""
    newest: dict[str, Report] = {}
    for report in reports:
        if report.month not in newest or report.version > newest[report.month].version:
            newest[report.month] = report
    return dict(sorted(newest.items()))


def correct(reports: list[Report], late: list[Event], now: datetime) -> list[Report]:
    """Every report in `reports`, unchanged and in order, then one new version for each month that `late` changes.

    - Late events are grouped by the month of their event time (`period`), months in order. A month with no report
      raises ValueError: "<month> has not been reported, so <ids> are not late: they count when it closes", with the
      ids sorted and comma-separated.
    - Against the month's `latest` version, an event whose id it already holds is a repeat and changes nothing, as is
      a second copy of the same id in `late`. A month with no new event gets no new version.
    - The new version: the next version number, `reported_at` = `now`, the counts and sorted ids with the new events
      added, `corrects` = the version it corrects, `changes` = "<kind>: <before> to <after>" for each kind whose count
      changed, in the order of `KINDS`, and `reason` = "late: " and, for each new event in the order received (then by
      id), "<id> (<kind>, <consignment_ref>, happened <event_time>, received <received_time>)", joined with "; ",
      then ", after <month> was reported at <reported_at>", the times written with `isoformat()`.
    - `reports` itself is never changed.
    """
    current = latest(reports)
    months: dict[str, list[Event]] = {}
    for event in late:
        months.setdefault(period(event.event_time), []).append(event)
    added: list[Report] = []
    for month, events in sorted(months.items()):
        if month not in current:
            ids = ", ".join(sorted({event.event_id for event in events}))
            raise ValueError(f"{month} has not been reported, so {ids} are not late: they count when it closes")
        before = current[month]
        new: dict[str, Event] = {}
        for event in sorted(events, key=lambda event: (event.received_time, event.event_id)):
            if event.event_id not in before.event_ids and event.event_id not in new:
                new[event.event_id] = event
        if not new:
            continue
        counts = {kind: before.counts[kind] + sum(e.kind == kind for e in new.values()) for kind in KINDS}
        details = "; ".join(
            f"{e.event_id} ({e.kind}, {e.consignment_ref}, happened {e.event_time.isoformat()}, "
            f"received {e.received_time.isoformat()})"
            for e in new.values()
        )
        added.append(
            Report(
                month=month,
                version=before.version + 1,
                reported_at=now,
                counts=counts,
                event_ids=tuple(sorted([*before.event_ids, *new])),
                corrects=before.version,
                changes=tuple(
                    f"{k}: {before.counts[k]} to {counts[k]}" for k in KINDS if counts[k] != before.counts[k]
                ),
                reason=f"late: {details}, after {month} was reported at {before.reported_at.isoformat()}",
            )
        )
    return [*reports, *added]


if __name__ == "__main__":
    reports, events = load_reported(), load_events()
    october = latest(reports)["2026-10"]
    late = [
        event
        for event in events
        if period(event.event_time) == "2026-10"
        and event.event_id not in october.event_ids
        and event.received_time > october.reported_at
    ]
    now = datetime.fromisoformat("2026-11-06T12:00:00+00:00")
    for report in correct(reports, late, now):
        print(f"{report.month} version {report.version}, reported at {report.reported_at.isoformat()}: {report.counts}")
        if report.corrects is not None:
            print(f"    Corrects version {report.corrects}: {', '.join(report.changes)}.")
        print(f"    {report.reason}")
