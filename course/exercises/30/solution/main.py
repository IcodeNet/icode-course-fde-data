"""Step 3.1: remove copies, apply corrections by a written rule, and keep credit notes as lines of their own.

Acme Haulage's October lines reached the landing area in four files: October's invoice file, a re-sent file that
repeats two of its lines and adds a new invoice, version 2 of October's file with one amount corrected, and a credit
note. Read together, they hold 26 rows for 13 lines. This step finds the copies by their key and content, lets a later
version of the same file correct a line, holds any other disagreement for a person, and keeps the credit note as a
line with its own negative amount. Every file and amount is invented. Run it with `python main.py`.
"""

import csv
import re
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal

import polars as pl
from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent

Currency = Literal["GBP", "EUR"]
# An amount as a carrier writes it, as in step 2.1: an optional minus, digits with commas between thousands or none,
# and up to two decimal places.
AMOUNT = re.compile(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?")
SYMBOLS = {"GBP": "£", "EUR": "€"}
# The key: the fields that identify one line (step 0.1). Two carriers may both have an invoice INV-7002.
KEY = ["carrier", "invoice_no", "line_no"]
# What a line says once it is identified. Two rows with the same key and the same content are the same line, sent
# twice. The amount is compared as exact pence (`minor`), never as the text the carrier wrote.
CONTENT = ["consignment_ref", "charge", "minor", "currency"]


class Money(BaseModel):
    """Whole pence (or cents) and the currency, as in step 2.1. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    minor: int
    currency: Currency

    def __str__(self) -> str:
        sign = "-" if self.minor < 0 else ""
        amount = abs(self.minor)
        return f"{sign}{SYMBOLS[self.currency]}{amount // 100:,}.{amount % 100:02d}"


def to_minor(amount: str) -> int:
    """An amount written as text, as whole pence (or cents), read exactly, as step 2.1 reads it. Given.

    Text that is not an amount with at most two decimal places raises ValueError."""
    if not AMOUNT.fullmatch(amount):
        raise ValueError(f"{amount!r} is not an amount with at most two decimal places")
    # 100 minor units to the major one holds for GBP and EUR, the two currencies of this course (step 2.1).
    return int(Decimal(amount.replace(",", "")) * 100)


class Row(BaseModel):
    """One row as it landed: the file and version it came in (step 1.1), and the line it holds. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    # 1 for the first row to land, 2 for the next, and so on: files in the order they landed, rows in file order.
    position: int
    file: str
    version: int
    landed_at: datetime
    carrier: str
    invoice_no: str
    line_no: int
    consignment_ref: str
    charge: str
    # The amount as the carrier wrote it, such as "1,204.50", and the same amount as exact pence.
    amount: str
    minor: int
    currency: Currency

    @property
    def key(self) -> tuple[str, str, int]:
        return (self.carrier, self.invoice_no, self.line_no)

    @property
    def document(self) -> str:
        """Acme Haulage numbers its invoices INV- and its credit notes CN-."""
        return "credit note" if self.invoice_no.startswith("CN-") else "invoice"


def load_rows(path: Path = HERE / "landed.csv") -> list[Row]:
    """Every row of every landed file, in landing order. Given."""
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    return [
        Row.model_validate({**row, "position": number, "minor": to_minor(row["amount"])})
        for number, row in enumerate(rows, start=1)
    ]


# One column per field of Row, with its type, so that even no rows make a frame with every column.
SCHEMA: dict[str, pl.DataType] = {
    "position": pl.Int64(),
    "file": pl.String(),
    "version": pl.Int64(),
    "landed_at": pl.Datetime("us", "UTC"),
    "carrier": pl.String(),
    "invoice_no": pl.String(),
    "line_no": pl.Int64(),
    "consignment_ref": pl.String(),
    "charge": pl.String(),
    "amount": pl.String(),
    "minor": pl.Int64(),
    "currency": pl.String(),
}


def to_frame(rows: list[Row]) -> pl.DataFrame:
    """The rows as a Polars DataFrame, one column per field, in the order given. Given."""
    return pl.DataFrame([row.model_dump() for row in rows], schema=SCHEMA)


def from_frame(frame: pl.DataFrame) -> list[Row]:
    """A frame's rows back as Row models, in the frame's order. Extra columns are left out. Given."""
    return [Row.model_validate({name: row[name] for name in Row.model_fields}) for row in frame.iter_rows(named=True)]


def content(row: "Row") -> tuple[object, ...]:
    """A row's CONTENT, as one value to compare. Given."""
    return tuple(getattr(row, name) for name in CONTENT)


class Correction(BaseModel):
    """A line in a later version of a file that replaces the same line in an earlier version. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    replaced: Row
    by: Row


class Resolution(BaseModel):
    """What the landed rows come to. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    # One row per line, in the order the line first landed: the lines to price.
    kept: list[Row]
    # Rows that repeat an earlier row's key and content, in landing order.
    copies: list[Row]
    corrections: list[Correction]
    # Every row of a line whose rows disagree in a way the rule does not settle, except its copies, in landing order.
    # A person decides; until then the line is in neither `kept`, `corrections` nor the totals.
    held: list[Row]
    # The kept lines added up, one total per currency, in alphabetical order of the currency code.
    totals: list[Money]


def mark_copies(frame: pl.DataFrame) -> pl.DataFrame:
    """`frame` with one more column, `copy`: true for a row whose KEY and CONTENT both equal an earlier row's.

    The frame comes in landing order. The first row with a key and content is the original, never a copy, whichever
    file it came in. A row with the same key and other content is not a copy: it is a correction or a disagreement,
    which `resolve` decides.
    """
    return frame.with_columns(copy=~pl.struct(KEY + CONTENT).is_first_distinct())


def resolve(rows: list[Row]) -> Resolution:
    """Copies removed, corrections applied by the written rule, disagreements held, credit notes kept.

    `rows` come in landing order, and `mark_copies` marks the copies. Then, for every row, in landing order:

    - the first row with a key is the line;
    - a later row with the same key, from the same file name and a higher version, is a correction: it replaces the
      line, and the pair is recorded in `corrections`;
    - a later version of the same file that goes back to content the line had before (a row `mark_copies` marks)
      undoes a correction: it is not a copy, and the line is held;
    - any other later row with the same key and other content (another file, or the same version) is a disagreement,
      and the line is held;
    - any other copy is a copy.

    A held line leaves `kept`; every row of it except its copies goes to `held`, and its corrections leave
    `corrections`, because no amount was kept for it. A credit note has its own key (CN-…), so it is a line of its
    own, kept with its negative amount; it never deletes the line it credits. `totals` adds the kept lines' pence per
    currency, never across currencies.
    """
    marked = mark_copies(to_frame(rows))
    current: dict[tuple[str, str, int], Row] = {}
    held_keys: set[tuple[str, str, int]] = set()
    corrections: list[Correction] = []
    copies: list[Row] = []
    for row, is_copy in zip(from_frame(marked), marked.get_column("copy").to_list(), strict=True):
        line = current.get(row.key)
        later_version = line is not None and row.file == line.file and row.version > line.version
        if is_copy:
            if line is not None and later_version and content(row) != content(line):
                held_keys.add(row.key)
                del current[row.key]
            else:
                copies.append(row)
            continue
        if row.key in held_keys:
            continue
        if line is None:
            current[row.key] = row
        elif later_version:
            corrections.append(Correction(replaced=line, by=row))
            current[row.key] = row
        else:
            held_keys.add(row.key)
            del current[row.key]
    copy_positions = {row.position for row in copies}
    held = [row for row in rows if row.key in held_keys and row.position not in copy_positions]
    corrections = [correction for correction in corrections if correction.by.key not in held_keys]
    first_landed: dict[tuple[str, str, int], int] = {}
    for row in rows:
        first_landed.setdefault(row.key, row.position)
    kept = sorted(current.values(), key=lambda row: first_landed[row.key])
    sums: dict[str, int] = {}
    for row in kept:
        sums[row.currency] = sums.get(row.currency, 0) + row.minor
    totals = [Money(minor=minor, currency=currency) for currency, minor in sorted(sums.items())]  # type: ignore[arg-type]
    return Resolution(kept=kept, copies=copies, corrections=corrections, held=held, totals=totals)


if __name__ == "__main__":
    rows = load_rows()
    result = resolve(rows)
    print(f"{len(rows)} rows landed in {len({(row.file, row.version) for row in rows})} files.")
    print(f"{len(result.copies)} copies:")
    for row in result.copies:
        print(f"    {row.invoice_no} line {row.line_no} in {row.file} version {row.version}")
    for correction in result.corrections:
        old, new = correction.replaced, correction.by
        print(
            f"Corrected: {new.invoice_no} line {new.line_no}, {Money(minor=old.minor, currency=old.currency)}"
            f" in version {old.version} to {Money(minor=new.minor, currency=new.currency)} in version {new.version}"
        )
    print(f"Held for a person: {len(result.held)} rows.")
    print(f"{len(result.kept)} lines to price:")
    for row in result.kept:
        money = Money(minor=row.minor, currency=row.currency)
        print(f"    {row.document} {row.invoice_no} line {row.line_no}, {row.consignment_ref}, {row.charge}: {money}")
    print("Totals: " + ", ".join(str(total) for total in result.totals))
