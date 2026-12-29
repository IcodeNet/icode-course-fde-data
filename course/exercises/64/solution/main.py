"""Step 6.3: an alert when a source is late, thin or has sent nothing at all.

Step 6.2's checks read a load that has arrived. They cannot see a load that never came, or one that came with a
fraction of its rows. Each source's contract says how often its loads land and how many rows a load holds, and this
step compares the newest load of each source with that promise at a given moment. Every source, load and person is
invented. Run it with `python main.py`.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

HERE = Path(__file__).parent


class Source(BaseModel):
    """What a source's contract promises about its loads. Given."""

    id: str
    owner: str
    # The newest load must have landed no longer ago than this.
    fresh_within_hours: int = Field(ge=1)
    # The newest load must hold at least this many rows.
    min_rows: int = Field(ge=1)


class Arrival(BaseModel):
    """One load that has landed. Given."""

    source: str
    load: str
    landed_at: AwareDatetime
    rows: int


class Alert(BaseModel):
    """Something a source's owner must know."""

    source: str
    owner: str
    kind: Literal["missing", "late", "thin"]
    message: str


def load_sources(path: Path = HERE / "sources.json") -> list[Source]:
    """The sources, with what each contract promises. Given."""
    return [Source.model_validate(source) for source in json.loads(path.read_text(encoding="utf-8"))["sources"]]


def load_arrivals(path: Path = HERE / "arrivals.json") -> list[Arrival]:
    """Every load that has landed, in the order the landing log wrote them. Given."""
    return [Arrival.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))["arrivals"]]


def newest(source: str, arrivals: list[Arrival]) -> Arrival | None:
    """The load of `source` that landed last, whatever order `arrivals` are in, or None if it has sent none."""
    own = [arrival for arrival in arrivals if arrival.source == source]
    return max(own, key=lambda arrival: arrival.landed_at, default=None)


def alerts(sources: list[Source], arrivals: list[Arrival], now: datetime) -> list[Alert]:
    """The alerts at `now`, source by source in the order given, from each source's newest load only.

    - No load at all: "missing", "<id> has sent no load".
    - Otherwise, if the newest landed more than `fresh_within_hours` before `now`: "late", "the newest load of <id>,
      <load>, landed <hours> hours ago; the contract says within <limit>", with <hours> to one decimal place.
    - And, if the newest holds fewer than `min_rows` rows: "thin", "the newest load of <id>, <load>, holds <rows>
      rows; the contract says at least <min_rows>".
    """
    found = []
    for source in sources:
        latest = newest(source.id, arrivals)
        if latest is None:
            found.append(
                Alert(source=source.id, owner=source.owner, kind="missing", message=f"{source.id} has sent no load")
            )
            continue
        hours = (now - latest.landed_at).total_seconds() / 3600
        if hours > source.fresh_within_hours:
            message = (
                f"the newest load of {source.id}, {latest.load}, landed {hours:.1f} hours ago; "
                f"the contract says within {source.fresh_within_hours}"
            )
            found.append(Alert(source=source.id, owner=source.owner, kind="late", message=message))
        if latest.rows < source.min_rows:
            message = (
                f"the newest load of {source.id}, {latest.load}, holds {latest.rows} rows; "
                f"the contract says at least {source.min_rows}"
            )
            found.append(Alert(source=source.id, owner=source.owner, kind="thin", message=message))
    return found


if __name__ == "__main__":
    now = datetime.fromisoformat("2026-11-03T09:00:00+00:00")
    print(f"At {now.isoformat()}:")
    for alert in alerts(load_sources(), load_arrivals(), now):
        print(f"    {alert.kind}: {alert.message}. Tell: {alert.owner}.")
