"""Step 1.2: read a carrier's file with an explicit schema, and keep every value that does not fit it.

Acme Northern Freight's October invoice file has invoice numbers and account numbers with leading zeros, a service
code "NA" (next day, morning), and some values that do not fit their kind. A reader that guesses each column's type
turns 0007012 into 7012 and "NA" into a missing value, and a cast that fails quietly turns a bad amount into an empty
one. This step reads every column as text, then casts it by the contract, and keeps every failure with its reason.
Every file is invented. Run it with `python main.py`.
"""

import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

import pandas as pd
import polars as pl
from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent

FieldKind = Literal["text", "ref", "date", "money", "weight", "count"]
# A value after its cast: text and refs stay strings; a count is an int; money and weights are exact Decimals; a date
# is a date. None means missing: the field was empty, or its text did not fit the kind.
Value = str | int | Decimal | date | None


class Field(BaseModel):
    """One column of a source, by name and kind, as step 0.1's contract writes it. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    kind: FieldKind


class CastFailure(BaseModel):
    """One value that did not fit its kind. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    # The row, counted from 1 below the header, as a person counts the rows of a file.
    row: int
    column: str
    # The value exactly as the file wrote it.
    value: str
    # Why it does not fit, in words the source's owner can act on.
    reason: str


class Cast(BaseModel):
    """The rows after the cast, and every value that did not fit. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rows: list[dict[str, Value]]
    failures: list[CastFailure]


# Acme Northern Freight's invoice file, by contract northern-invoices v1. Invented.
NORTHERN = [
    Field(name="invoice_no", kind="text"),
    Field(name="line_no", kind="count"),
    Field(name="account_no", kind="text"),
    # NA is next day, morning; ND next day; ST standard.
    Field(name="service", kind="text"),
    Field(name="consignment_ref", kind="ref"),
    Field(name="delivered_on", kind="date"),
    Field(name="weight_kg", kind="weight"),
    Field(name="amount", kind="money"),
]

COUNT = re.compile(r"[0-9]+")
# An amount: an optional minus, then digits with commas between thousands or none, a point and exactly two digits.
MONEY = re.compile(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)\.[0-9]{2}")
# A weight: digits, and up to three decimal places. No exponent: "1.5e3" (scientific notation for 1.5 × 1,000) is not
# how a carrier writes 1,500 kg.
WEIGHT = re.compile(r"[0-9]+(?:\.[0-9]{1,3})?")
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
# The largest values the typed columns hold. A count is a 64-bit whole number (Polars' Int64). Money is Decimal(12, 2):
# 12 digits in all, 2 of them after the point, so 10 before it. A weight is Decimal(12, 3): 3 after the point, so 9
# before it. A larger value is a failure with its reason, never a crash when the table is built.
MAX_COUNT = 2**63 - 1
MONEY_DIGITS = 10
WEIGHT_DIGITS = 9

# The type of each kind's column in a Polars table, for `typed_frame`.
DTYPES: dict[str, pl.DataType] = {
    "text": pl.String(),
    "ref": pl.String(),
    "count": pl.Int64(),
    # 12 digits in all, 2 after the point.
    "money": pl.Decimal(12, 2),
    # 12 digits in all, 3 after the point.
    "weight": pl.Decimal(12, 3),
    "date": pl.Date(),
}


def parse(kind: FieldKind, text: str) -> Value:
    """One value read by its kind, exactly, or ValueError with the reason. Given.

    The whole text must fit: a space at either end, a letter O for a zero or a third decimal place is a failure, never
    a guess. Text and refs are kept as written.
    """
    if kind in ("text", "ref"):
        return text
    if kind == "count":
        if not COUNT.fullmatch(text):
            raise ValueError("not a whole number")
        if int(text) > MAX_COUNT:
            raise ValueError("too large for a whole number")
        return int(text)
    if kind == "money":
        if not MONEY.fullmatch(text):
            raise ValueError("not an amount with two decimal places")
        if len(text.lstrip("-").split(".")[0].replace(",", "")) > MONEY_DIGITS:
            raise ValueError("too large for an amount")
        return Decimal(text.replace(",", ""))
    if kind == "weight":
        if not WEIGHT.fullmatch(text):
            raise ValueError("not a weight written in digits")
        if len(text.split(".")[0]) > WEIGHT_DIGITS:
            raise ValueError("too large for a weight")
        return Decimal(text)
    if not ISO_DATE.fullmatch(text):
        raise ValueError("not a date written YYYY-MM-DD")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError("not a real date") from None


def read_text_polars(path: Path) -> pl.DataFrame:
    """Every column of the CSV file at `path` as text (Polars' String), each value exactly as written.

    Switch type inference off, so Polars guesses nothing: 0007012 stays "0007012". Make an empty field and a quoted
    empty field ("") missing (null) with `null_values=[""]`: without it, Polars reads "" as the empty text. "NA" is the
    text "NA", and a field of spaces keeps its spaces.
    """
    return pl.read_csv(path, infer_schema=False, null_values=[""])


def read_text_pandas(path: Path) -> pd.DataFrame:
    """The same file in pandas, every column as text, each value exactly as written.

    Read every column as `str`, so 000731 stays "000731", and switch off pandas' list of words that mean missing
    (`keep_default_na=False`), so the service code "NA" stays "NA". Only an empty field, quoted or not, is missing:
    `na_values=[""]`. Keep a blank line as a row of missing values (`skip_blank_lines=False`), as Polars does, so the
    two readers count the same rows.
    """
    return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""], skip_blank_lines=False)


def cast_by_contract(frame: pl.DataFrame, fields: list[Field]) -> Cast:
    """Each row of `frame`, a table read as text, cast field by field with `parse`, in the order of `fields`.

    - A missing value (null) stays None, and is not a failure: whether a field may be empty is the contract's rule,
      and step 1.3 checks it.
    - A value that `parse` refuses becomes None in the row, and a CastFailure with the row (counted from 1), the
      column, the value as written and the reason `parse` gives. Failures come in the order of the rows, then of the
      fields.
    - Every row is kept, with one key per field, even a row with failures.
    """
    rows: list[dict[str, Value]] = []
    failures: list[CastFailure] = []
    for number, raw in enumerate(frame.iter_rows(named=True), start=1):
        row: dict[str, Value] = {}
        for field in fields:
            text = raw[field.name]
            if text is None:
                row[field.name] = None
                continue
            try:
                row[field.name] = parse(field.kind, text)
            except ValueError as error:
                row[field.name] = None
                failures.append(CastFailure(row=number, column=field.name, value=text, reason=str(error)))
        rows.append(row)
    return Cast(rows=rows, failures=failures)


def typed_frame(cast: Cast, fields: list[Field]) -> pl.DataFrame:
    """The cast rows as a Polars table, each column of its kind's type. Given."""
    return pl.DataFrame(cast.rows, schema={field.name: DTYPES[field.kind] for field in fields}, orient="row")


if __name__ == "__main__":
    path = HERE / "northern-2026-10.csv"
    print("Polars, guessing the types:")
    print(pl.read_csv(path).select("invoice_no", "account_no", "weight_kg").head(3))
    print("pandas, guessing the types:")
    print(pd.read_csv(path)[["invoice_no", "account_no", "service"]].head(3))
    cast = cast_by_contract(read_text_polars(path), NORTHERN)
    print("Read as text, then cast by the contract:")
    print(typed_frame(cast, NORTHERN).select("invoice_no", "account_no", "service", "weight_kg", "amount"))
    print(f"{len(cast.failures)} values do not fit their kind:")
    for failure in cast.failures:
        print(f"  row {failure.row}, {failure.column} {failure.value!r}: {failure.reason}")
