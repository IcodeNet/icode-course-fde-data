"""Step 5.5: check each detention line against the delivery events: backed, not backed, or waiting for evidence.

A detention line bills for a driver kept waiting. The events prove the wait: a visit starts with an arrival and ends
with the departure that follows it at the same address. This step builds every visit from the events in Polars,
subtracts the free time per visit from the detention terms, and compares the minutes left with the minutes the line
bills. A visit whose departure has not arrived yet is waiting for evidence while its month is still open (step 5.3),
and not backed once the month is complete without it. Every line, event and term is invented. Run it with
`python main.py`.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

import polars as pl
from pydantic import BaseModel, Field

HERE = Path(__file__).parent
UK = ZoneInfo("Europe/London")
# The lateness limit of version 2 of the delivery-events contract (step 5.3).
LATENESS = timedelta(hours=72)
Status = Literal["backed", "not backed", "waiting for evidence"]
EVENT_COLUMNS = ("event_id", "consignment_ref", "kind", "postcode", "event_time", "received_time")


class Terms(BaseModel):
    """The detention terms of the carrier's rate card. Given."""

    carrier: str
    version: str
    free_minutes_per_visit: int = Field(ge=0)
    per_hour: Decimal
    currency: str


class Finding(BaseModel):
    """What the events say about one detention line."""

    invoice_no: str
    line_no: int
    consignment_ref: str
    # The minutes the line bills: its amount times 60, divided by the hourly price.
    billed_minutes: Decimal
    # The minutes waited in all the consignment's visits, and the minutes beyond each visit's free time; None while a
    # visit has no departure.
    waited_minutes: int | None
    chargeable_minutes: int | None
    status: Status
    reason: str


def load_events(path: Path = HERE / "events.jsonl") -> pl.DataFrame:
    """The stored events, one row each, with both times as UTC datetimes. Given."""
    return pl.read_ndjson(path, schema={name: pl.String for name in EVENT_COLUMNS}).with_columns(
        pl.col("event_time", "received_time").str.to_datetime(time_zone="UTC")
    )


def load_lines(path: Path = HERE / "detention_lines.csv") -> pl.DataFrame:
    """The detention lines of Acme Haulage's October invoices, every column as text but the line number. Given."""
    return pl.read_csv(path, infer_schema=False).with_columns(pl.col("line_no").cast(pl.Int64))


def load_terms(path: Path = HERE / "detention_terms.json") -> Terms:
    """The detention terms that go with the October rate card. Given."""
    return Terms.model_validate_json(path.read_text(encoding="utf-8"))


def received_by(events: pl.DataFrame, now: datetime) -> pl.DataFrame:
    """The events that had reached us at `now`. Given."""
    return events.filter(pl.col("received_time") <= now)


def bounds(month: str) -> tuple[datetime, datetime]:
    """The UTC start of a UK month and the UTC start of the next, as step 5.2 writes them. Given."""
    start = date.fromisoformat(f"{month}-01")
    after = date(start.year + start.month // 12, start.month % 12 + 1, 1)
    return (
        datetime(start.year, start.month, 1, tzinfo=UK).astimezone(UTC),
        datetime(after.year, after.month, 1, tzinfo=UK).astimezone(UTC),
    )


def as_text(minutes: Decimal) -> str:
    """Minutes as a person writes them: 90, not 90.0000; 55.5 stays 55.5. Given."""
    return f"{minutes.normalize():f}"


def visits(events: pl.DataFrame) -> pl.DataFrame:
    """Every visit: one row per arrival, with the departure that ends it, whatever order the events are in.

    The departure that ends an arrival is the next arrival-or-departure event of the same consignment at the same
    postcode, by event time (then by id), if that event is a departure. An arrival with no such departure has
    `departed` and `minutes` null; a departure with no arrival before it starts no visit. Signatures play no part.
    Columns: `consignment_ref`, `postcode`, `arrived`, `departed`, and `minutes`, the whole minutes from arrival to
    departure. Rows sorted by consignment, then arrival.
    """
    raise NotImplementedError("Not implemented: visits")


def detention(lines: pl.DataFrame, visits: pl.DataFrame, watermark: datetime, terms: Terms) -> list[Finding]:
    """One finding per detention line, in the lines' order, from the visits of its consignment.

    - A line in another currency than the terms raises ValueError: "<invoice_no> line <line_no> is in <currency>, and
      the detention terms are in <terms currency>".
    - `billed_minutes` is the line's amount times 60, divided by `per_hour`, with `Decimal`: multiplying first avoids
      the rounding that dividing first causes for £70.10, which gives exactly 70.1. `Decimal` still works to 28
      significant digits (Python's default precision), so a result that needs more is rounded at the 28th.
    - If the consignment has no visit, or a visit with no departure, the wait is not proven yet. While the month of
      `delivered_on` is still open (its end, from `bounds`, after `watermark`), the line is "waiting for evidence":
      "no departure yet for <ref>; <month> is complete when the watermark reaches <end>". Once it is complete, it is
      "not backed": "no departure for <ref>, and <month> is complete: the watermark has reached <end>". Both findings
      have no minutes, and <end> is written with `isoformat()`.
    - Otherwise `waited_minutes` adds up every visit's minutes, and `chargeable_minutes` adds up, per visit, the
      minutes beyond `free_minutes_per_visit` (0 for a visit within it). The line is "backed" if the chargeable
      minutes are at least the billed minutes, and "not backed" if not: "waited <waited> minutes in <n> visit(s),
      <chargeable> beyond the free <free> a visit; the line bills <billed>", with <billed> written by `as_text`.
    """
    raise NotImplementedError("Not implemented: detention")


if __name__ == "__main__":
    events, lines, terms = load_events(), load_lines(), load_terms()
    print(visits(events))
    for text in ("2026-11-02T12:00:00+00:00", "2026-11-05T00:00:00+00:00", "2026-11-06T12:00:00+00:00"):
        now = datetime.fromisoformat(text)
        print(f"At {now.isoformat()}, with the events received by then:")
        for finding in detention(lines, visits(received_by(events, now)), now - LATENESS, terms):
            print(f"    {finding.invoice_no} line {finding.line_no}: {finding.status}: {finding.reason}")
