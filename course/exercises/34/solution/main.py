"""Step 3.3: join invoice lines to shipments without counting a charge twice or losing a line that matches nothing.

Step 3.2 gives each of October's 13 lines a reference key. Joined to acme-logistics' shipments, one row per
consignment, each line finds its shipment or none. Joined to the warehouse's pallet export, one row per pallet, a
consignment on two pallets would bring its £1,104.50 delivery twice. This step checks how many rows can match on each
side before it joins, keeps every line that matches nothing in a table of its own, and checks that the money is the
same after the join as before. Every file is invented. Run it with `python main.py`.
"""

import re
from decimal import Decimal
from pathlib import Path
from typing import Literal, NamedTuple

import polars as pl

HERE = Path(__file__).parent

Relationship = Literal["one to one", "one to many", "many to one", "many to many"]
# As in step 3.2: the separators removed, and acme-logistics' references, ACM and six digits.
SEPARATORS = re.compile(r"[\s\-/.]")
REFERENCE = re.compile(r"(?:ACM)?([0-9]{6})")
# As in step 2.1: an optional minus, digits with commas between thousands or none, and up to two decimal places.
AMOUNT = re.compile(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?")


def normalise_ref(written: str) -> str | None:
    """A consignment reference as acme-logistics writes it, or None, as step 3.2 writes it. Given."""
    match = REFERENCE.fullmatch(SEPARATORS.sub("", written.upper()))
    return f"ACM-{match.group(1)}" if match else None


def to_minor(amount: str) -> int:
    """An amount written as text, as whole pence (or cents), read exactly, as step 2.1 reads it. Given."""
    if not AMOUNT.fullmatch(amount):
        raise ValueError(f"{amount!r} is not an amount with at most two decimal places")
    # 100 minor units to the major one holds for GBP and EUR, the two currencies of this course (step 2.1).
    return int(Decimal(amount.replace(",", "")) * 100)


def read_text(path: Path) -> pl.DataFrame:
    """A CSV with every column as text and an empty field as missing, as Module 1 reads files. Given."""
    return pl.read_csv(path, infer_schema=False, null_values=[""])


def load_lines(path: Path = HERE / "lines.csv") -> pl.DataFrame:
    """Step 3.1's lines, with `minor` (exact pence) and `ref_key` (step 3.2's key) beside the values as written.
    Given."""
    return read_text(path).with_columns(
        pl.col("line_no").cast(pl.Int64),
        minor=pl.col("amount").map_elements(to_minor, return_dtype=pl.Int64),
        ref_key=pl.col("consignment_ref").map_elements(normalise_ref, return_dtype=pl.String),
    )


def load_shipments(path: Path = HERE / "shipments.csv") -> pl.DataFrame:
    """acme-logistics' shipments, one row per consignment, with `ref_key` beside the reference. Given."""
    return read_text(path).with_columns(
        pl.col("weight_kg").cast(pl.Int64),
        ref_key=pl.col("consignment_ref").map_elements(normalise_ref, return_dtype=pl.String),
    )


def load_pallets(path: Path = HERE / "pallets.csv") -> pl.DataFrame:
    """The warehouse's export, one row per pallet, with `ref_key` beside the reference. Given."""
    return read_text(path).with_columns(
        pl.col("pallet").cast(pl.Int64),
        pl.col("weight_kg").cast(pl.Int64),
        ref_key=pl.col("consignment_ref").map_elements(normalise_ref, return_dtype=pl.String),
    )


def totals(frame: pl.DataFrame) -> dict[str, int]:
    """The pence in `frame`'s `minor` column, added up per currency, in alphabetical order of the currency. Given."""
    sums = frame.group_by("currency").agg(pl.col("minor").sum()).sort("currency")
    return {row["currency"]: row["minor"] for row in sums.iter_rows(named=True)}


def pence(sums: dict[str, int]) -> str:
    """Pence per currency as a person reads them: "EUR 69760, GBP 362713", or "none". Given."""
    return ", ".join(f"{currency} {minor}" for currency, minor in sums.items()) or "none"


class Joined(NamedTuple):
    """The lines that found a row on the other side, with its columns, and the lines that found none. Given."""

    matched: pl.DataFrame
    unmatched: pl.DataFrame


def relationship(left: pl.DataFrame, right: pl.DataFrame, on: str) -> Relationship:
    """How many rows a key can have on each side: "one" if no key repeats on that side, "many" if any does.

    The left side is named first, so lines (several per consignment) against shipments (one each) are "many to
    one". A missing key (null) never matches in a join, so it is not counted on either side.
    """
    sides = []
    for frame in (left, right):
        keys = frame.get_column(on).drop_nulls()
        sides.append("many" if keys.is_duplicated().any() else "one")
    return f"{sides[0]} to {sides[1]}"  # type: ignore[return-value]


def join_lines(lines: pl.DataFrame, other: pl.DataFrame) -> Joined:
    """`lines` joined to `other` on `ref_key`, refused if it could count a line twice, with nothing lost.

    - Unless `relationship(lines, other, "ref_key")` is "one to one" or "many to one", raise ValueError: "<n> rows of
      the other side share a key (<keys>): joining would count their lines' money more than once", where <n> is how
      many rows of `other` have a repeated key and <keys> are those keys, sorted and comma-separated.
    - `matched`: each line with the other side's columns, except its reference as written (an inner join), in the
      lines' order.
    - `unmatched`: every line whose key is missing or matches nothing (an anti join), with the lines' own columns, in
      the lines' order.
    - Then, unless matched and unmatched together hold as many rows as `lines` and the same `totals`, raise
      ValueError: "the join changed the lines: rows <n> before, <m> after; pence <before> before, <after> after",
      where each set of pence is written by `pence`, such as "GBP 100".
    """
    kind = relationship(lines, other, "ref_key")
    if kind not in ("one to one", "many to one"):
        repeated = other.filter(pl.col("ref_key").is_not_null() & pl.col("ref_key").is_duplicated())
        keys = ", ".join(sorted(set(repeated.get_column("ref_key").to_list())))
        raise ValueError(
            f"{repeated.height} rows of the other side share a key ({keys}):"
            " joining would count their lines' money more than once"
        )
    matched = lines.join(other.drop("consignment_ref", strict=False), on="ref_key", how="inner", maintain_order="left")
    unmatched = lines.join(other, on="ref_key", how="anti", maintain_order="left")
    rows_after = matched.height + unmatched.height
    before, after = totals(lines), totals(pl.concat([matched.select(lines.columns), unmatched]))
    if rows_after != lines.height or after != before:
        raise ValueError(
            f"the join changed the lines: rows {lines.height} before, {rows_after} after;"
            f" pence {pence(before)} before, {pence(after)} after"
        )
    return Joined(matched=matched, unmatched=unmatched)


if __name__ == "__main__":
    lines, shipments, pallets = load_lines(), load_shipments(), load_pallets()
    print(f"Lines against pallets: {relationship(lines, pallets, 'ref_key')}.")
    try:
        join_lines(lines, pallets)
    except ValueError as refused:
        print(f"    Refused: {refused}.")
    print(f"Lines against shipments: {relationship(lines, shipments, 'ref_key')}.")
    joined = join_lines(lines, shipments)
    print(f"{joined.matched.height} lines matched a shipment, {joined.unmatched.height} matched none:")
    for line in joined.unmatched.iter_rows(named=True):
        print(f"    {line['invoice_no']} line {line['line_no']}: {line['consignment_ref']!r}, key {line['ref_key']}")
    print(f"Pence before the join: {pence(totals(lines))}. Matched: {pence(totals(joined.matched))}.")
    print(f"Unmatched: {pence(totals(joined.unmatched))}.")
