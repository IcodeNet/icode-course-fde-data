"""Step 1.1: land each file once, and know which version of it to read.

Acme Haulage sends its October invoice file, sends the same file again under another name, then sends a corrected
file under the first name, and finally sends the first file again. This step keeps a landing area: every file's
bytes stored once, under their SHA-256 content hash, and a manifest that records each file's hash, size, source,
arrival time and version. Every file is invented. Run it with `python main.py`; it lands into a fresh temporary folder.
"""

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict

HERE = Path(__file__).parent
# The manifest: one JSON object per line, one line per file landed, in the order they landed.
MANIFEST = "manifest.jsonl"
# Where the bytes go: files/<hash>, so the same bytes can only ever be stored once.
FILES = "files"
# How much of a hash the printout shows: "sha256:" and its first 12 digits, enough for a person to tell files apart.
PREVIEW = len("sha256:") + 12
# The same for where the bytes are stored: "files/" and the first 12 digits.
STORED_PREVIEW = len(FILES + "/") + 12


class Arrival(BaseModel):
    """One file as it reached acme-logistics: its name, the contract it falls under, and when. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    # The file's name as the carrier sent it.
    name: str
    # The id of the data contract the file falls under, as in step 0.1, such as haulage-invoices.
    source: str
    # The given file beside main.py that holds the bytes that arrived.
    bytes_in: str
    arrived_at: AwareDatetime


class Entry(BaseModel):
    """One line of the manifest: a file that is landed. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    source: str
    # "sha256:" and 64 hexadecimal digits: the SHA-256 hash of the file's bytes, exactly as they arrived.
    sha256: str
    # The file's size in bytes.
    size: int
    arrived_at: AwareDatetime
    # 1 for the first file with this source and name, 2 for the next one with new bytes, and so on.
    version: int
    # Where the bytes are, relative to the landing area: files/<the 64 digits of the hash>.
    stored_as: str


class Landing(BaseModel):
    """What happened when a file arrived. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    # new: a file never seen; new version: new bytes under a name already landed; copy: bytes already landed.
    outcome: Literal["new", "new version", "copy"]
    # The entry that holds these bytes: a new one, or, for a copy, the one landed earlier.
    entry: Entry


def load_arrivals(path: Path = HERE / "arrivals.json") -> list[Arrival]:
    return [Arrival.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))["arrivals"]]


def read_manifest(landing: Path) -> list[Entry]:
    """Every entry in the landing area's manifest, in the order the files landed. Given."""
    path = landing / MANIFEST
    if not path.exists():
        return []
    return [Entry.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append_entry(landing: Path, entry: Entry) -> None:
    """Add one entry at the end of the manifest, in one step. Given.

    The whole manifest, with the new line, is written to a temporary file beside it, flushed to the disk, and then
    renamed onto the manifest. A rename within one folder happens all at once, so a crash leaves the old manifest or
    the new one, never half a line.
    """
    landing.mkdir(parents=True, exist_ok=True)
    path = landing / MANIFEST
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    temporary = landing / (MANIFEST + ".tmp")
    with temporary.open("w", encoding="utf-8") as file:
        file.write(old + entry.model_dump_json() + "\n")
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)


def fingerprint(data: bytes) -> str:
    """The file's content hash: "sha256:" and the 64 lowercase hexadecimal digits of SHA-256 over `data`.

    Hash the bytes exactly as they arrived, before any parsing: a file with other line endings or other quoting is
    other bytes, and the landing area keeps exactly what the source sent.
    """
    return "sha256:" + hashlib.sha256(data).hexdigest()


def land(landing: Path, name: str, source: str, data: bytes, arrived_at: AwareDatetime) -> Landing:
    """Land one file in the `landing` folder, once.

    - Bytes whose fingerprint is already in the manifest are a copy, whatever their name or source: store nothing,
      add no entry, and return the entry that holds them, with outcome "copy".
    - Otherwise store the bytes at files/<the hash's 64 digits> and add an entry to the manifest. Its version is one
      more than the number of entries with the same source and name: 1 and outcome "new" for the first, 2 and
      outcome "new version" for the next, and so on.
    """
    sha256 = fingerprint(data)
    entries = read_manifest(landing)
    for entry in entries:
        if entry.sha256 == sha256:
            return Landing(outcome="copy", entry=entry)
    version = 1 + sum(1 for entry in entries if entry.source == source and entry.name == name)
    stored_as = f"{FILES}/{sha256.removeprefix('sha256:')}"
    (landing / FILES).mkdir(parents=True, exist_ok=True)
    (landing / stored_as).write_bytes(data)
    entry = Entry(
        name=name,
        source=source,
        sha256=sha256,
        size=len(data),
        arrived_at=arrived_at,
        version=version,
        stored_as=stored_as,
    )
    append_entry(landing, entry)
    return Landing(outcome="new" if version == 1 else "new version", entry=entry)


def files_to_read(entries: list[Entry]) -> list[Entry]:
    """The entry to read for each source and name: the one with the highest version.

    One entry per source and name, in the order that source and name first landed. A file sent again after it was
    corrected is a copy of an old version, so it never becomes the one to read.
    """
    latest: dict[tuple[str, str], Entry] = {}
    for entry in entries:
        key = (entry.source, entry.name)
        if key not in latest or entry.version > latest[key].version:
            latest[key] = entry
    return list(latest.values())


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        landing = Path(folder)
        for arrival in load_arrivals():
            data = (HERE / arrival.bytes_in).read_bytes()
            result = land(landing, arrival.name, arrival.source, data, arrival.arrived_at)
            entry = result.entry
            when, what = f"{arrival.arrived_at:%d %b %H:%M}", f"version {entry.version} of {entry.name}"
            print(f"{when}  {arrival.name}: {result.outcome}, {what}, {entry.sha256[:PREVIEW]}…")
        print("\nTo read:")
        for entry in files_to_read(read_manifest(landing)):
            print(f"  {entry.name} version {entry.version}, {entry.size} bytes, {entry.stored_as[:STORED_PREVIEW]}…")
