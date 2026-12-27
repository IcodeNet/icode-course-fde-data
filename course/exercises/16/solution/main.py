"""Step 1.4: find a changed layout before the load, and read each file with the version that describes it.

Acme Northern Freight renames a column and adds a new one in December. acme-logistics agrees a new version of the
contract with the carrier's accounts lead, and reads the old layout for two more weeks while the carrier moves over.
This step compares each file's header with the contract's versions before anything is loaded: a file is read with the
version in force when it landed whose columns match its header exactly, and refused, with what changed, when no
version describes it. Every file is invented. Run it with `python main.py`.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import polars as pl
from pydantic import AwareDatetime, BaseModel, ConfigDict

HERE = Path(__file__).parent


class Version(BaseModel):
    """One version of a source's layout. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: str
    # A file that landed at valid_from or later, and before valid_to, may be read with this version. No valid_to: no
    # end yet.
    valid_from: AwareDatetime
    valid_to: AwareDatetime | None = None
    # What changed, and who agreed it.
    agreed: str
    # Each column of the file, by its name in the header, and the contract's field it holds, in the order of the fields.
    columns: dict[str, str]


class Contract(BaseModel):
    """A source's contract, with every version of its layout. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    about: str = ""
    id: str
    owner: str
    versions: list[Version]


class Drift(BaseModel):
    """How a file's header differs from one version's columns. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    # Columns in the header that the version does not have, in the order of the header.
    added: list[str]
    # Columns of the version that the header does not have, in the order of the version.
    missing: list[str]


class Refused(BaseModel):
    """A file that is not loaded, and why. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    file: str
    reason: str


def load_contract(path: Path = HERE / "contract.json") -> Contract:
    data = json.loads(path.read_text(encoding="utf-8"))
    data["about"] = data.pop("_about", "")
    return Contract.model_validate(data)


def read_text(path: Path) -> pl.DataFrame:
    """Every column as text, as step 1.2 reads it: an empty field and a quoted empty field ("") are missing. Given."""
    return pl.read_csv(path, infer_schema=False, null_values=[""])


def in_force(version: Version, landed_at: AwareDatetime) -> bool:
    """True when a file that landed at `landed_at` may be read with `version`. Given."""
    return version.valid_from <= landed_at and (version.valid_to is None or landed_at < version.valid_to)


def drift(header: list[str], version: Version) -> Drift:
    """The columns that `header` adds to `version`'s columns, and the ones it is missing.

    Names are compared exactly as written: "Amount" is not "amount". A renamed column shows as one missing and one
    added; only the source's owner can say that it is a rename.
    """
    added = [name for name in header if name not in version.columns]
    missing = [name for name in version.columns if name not in header]
    return Drift(added=added, missing=missing)


def version_for(header: list[str], landed_at: AwareDatetime, versions: list[Version]) -> Version | None:
    """The version to read a file with: in force when the file landed (`in_force`), and with no drift from `header`.

    The order of the columns does not matter, because columns are read by name. When more than one version fits,
    the one with the latest valid_from. None when no version fits: the file is refused, and nothing is loaded.
    """
    fitting = [
        version
        for version in versions
        if in_force(version, landed_at) and drift(header, version) == Drift(added=[], missing=[])
    ]
    return max(fitting, key=lambda version: version.valid_from, default=None)


def apply_version(frame: pl.DataFrame, version: Version) -> pl.DataFrame:
    """`frame` with each column renamed to its field, in the order of the version's columns, and a last column,
    contract_version, that holds the version on every row.

    Every column of the version must be in `frame`: one that is not raises Polars' ColumnNotFoundError, and is never
    read as an empty column.
    """
    renamed = [pl.col(column).alias(field) for column, field in version.columns.items()]
    return frame.select(*renamed, pl.lit(version.version).alias("contract_version"))


def describe(found: Drift) -> str:
    """Drift in words: "missing consignment_ref; new shipment_ref, co2_kg". Given."""
    parts = []
    if found.missing:
        parts.append("missing " + ", ".join(found.missing))
    if found.added:
        parts.append("new " + ", ".join(found.added))
    return "; ".join(parts)


def prepare(file: str, frame: pl.DataFrame, landed_at: AwareDatetime, contract: Contract) -> pl.DataFrame | Refused:
    """The file ready to check against its contract, or the reason it is refused. Given: it uses your functions."""
    version = version_for(frame.columns, landed_at, contract.versions)
    if version is not None:
        return apply_version(frame, version)
    against = [v for v in contract.versions if in_force(v, landed_at)]
    changes = "; ".join(f"against {v.version}: {describe(drift(frame.columns, v))}" for v in against)
    when = f"{landed_at.astimezone(UTC):%d %B %Y %H:%M} UTC"
    found = changes or "no version in force"
    return Refused(
        file=file,
        reason=f"no version of {contract.id} describes this layout for a file landed {when} ({found})."
        f" Agree a new version with {contract.owner} before loading it.",
    )


if __name__ == "__main__":
    contract = load_contract()
    for name, landed_at in [
        ("northern-2026-11.csv", datetime(2026, 12, 2, 7, 30, tzinfo=UTC)),
        ("northern-2026-12.csv", datetime(2026, 11, 20, 9, 0, tzinfo=UTC)),
        ("northern-2026-12.csv", datetime(2027, 1, 4, 7, 30, tzinfo=UTC)),
        ("northern-2026-12-draft.csv", datetime(2027, 1, 4, 8, 10, tzinfo=UTC)),
    ]:
        result = prepare(name, read_text(HERE / name), landed_at, contract)
        print(f"{name}, landed {landed_at:%d %b %Y}:")
        print(f"  refused: {result.reason}" if isinstance(result, Refused) else result)
