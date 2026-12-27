"""Step 1.3: the contract as code. Check every row against it, and quarantine the rows that break it.

Step 0.1 writes Acme Northern Freight's contract down; step 1.2 reads its file as text and casts it. This step turns
the contract into checks on every row: a required field that is empty, a value that does not fit its kind, a code
that is not in the agreed list, and a key that an earlier row already has. A row that breaks a rule goes to a
quarantine table, with the rule, the column, the value and the file, so that nothing is dropped without a record, and
the load reports how many rows it read, accepted and quarantined. Every file is invented. Run it with `python main.py`.
"""

import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

import polars as pl
from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent

FieldKind = Literal["text", "ref", "date", "money", "weight", "count"]
# A value after its cast, as in step 1.2. None means missing.
Value = str | int | Decimal | date | None
# The rules a row can break. required: an empty field the contract requires. kind: a value that does not fit its kind.
# allowed: a value that is not in the field's agreed list. key: a key that an earlier row in the file already has.
Rule = Literal["required", "kind", "allowed", "key"]


class Field(BaseModel):
    """One field of a contract. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    kind: FieldKind
    # True when every row must have a value. An optional field may be empty.
    required: bool = True
    # The only values the field may hold, as written, such as the service codes. None means any value of its kind.
    allowed: list[str] | None = None


class Contract(BaseModel):
    """A data contract as code: the fields of one source and its key. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    version: str
    owner: str
    fields: list[Field]
    # The fields that, together, identify one row.
    key: list[str]


class Problem(BaseModel):
    """One rule that one row breaks: a line of the quarantine table. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    # The file the row came from, as landed in step 1.1.
    file: str
    # The row, counted from 1 below the header.
    row: int
    rule: Rule
    # The field, or for the key rule the key's fields, joined with ", ".
    column: str
    # The value as the file wrote it ("" when it is empty), or for the key rule the key's values joined with ", ".
    value: str
    # What is wrong, in words the source's owner can act on.
    message: str


class Load(BaseModel):
    """What a load did with one file. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    file: str
    rows_read: int
    rows_accepted: int
    rows_quarantined: int
    # The rows that keep every rule, cast to their kinds, in the order of the file.
    accepted: list[dict[str, Value]]
    # Every rule that every quarantined row breaks, in the order of the rows.
    quarantine: list[Problem]


# Acme Northern Freight's invoices, by contract northern-invoices v1, agreed with its accounts lead. Invented.
NORTHERN = Contract(
    id="northern-invoices",
    version="v1",
    owner="Accounts lead, Acme Northern Freight",
    fields=[
        Field(name="invoice_no", kind="text"),
        Field(name="line_no", kind="count"),
        Field(name="account_no", kind="text"),
        # NA is next day, morning; ND next day; ST standard.
        Field(name="service", kind="text", allowed=["NA", "ND", "ST"]),
        Field(name="consignment_ref", kind="ref"),
        Field(name="delivered_on", kind="date"),
        Field(name="weight_kg", kind="weight"),
        Field(name="amount", kind="money"),
        Field(name="note", kind="text", required=False),
    ],
    key=["invoice_no", "line_no"],
)

COUNT = re.compile(r"[0-9]+")
# An amount: an optional minus, then digits with commas between thousands or none, a point and exactly two digits.
MONEY = re.compile(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)\.[0-9]{2}")
# A weight: digits, and up to three decimal places. No exponent: "1.5e3" (scientific notation for 1.5 × 1,000) is not
# how a carrier writes 1,500 kg.
WEIGHT = re.compile(r"[0-9]+(?:\.[0-9]{1,3})?")
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
# The largest values the typed columns hold. A count is a 64-bit whole number (Polars' Int64). Money is Decimal(12, 2):
# 12 digits in all, 2 of them after the point, so 10 before it. A weight is Decimal(12, 3): 3 after the point, so 9
# before it. A larger value is a failure with its reason, as in step 1.2.
MAX_COUNT = 2**63 - 1
MONEY_DIGITS = 10
WEIGHT_DIGITS = 9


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


def read_text(path: Path) -> pl.DataFrame:
    """Every column as text, as step 1.2 reads it: an empty field and a quoted empty field ("") are missing. Given."""
    return pl.read_csv(path, infer_schema=False, null_values=[""])


def cast_value(field: Field, text: str | None) -> Value:
    """One value of a row that keeps every rule, cast to its kind; None where it is empty. Given."""
    return None if text is None else parse(field.kind, text)


def key_value(field: Field, text: str | None) -> str:
    """One field's value in a key, the way a person reads it. Given.

    The spaces at each end are removed, so " 0007101" is invoice 0007101, as step 0.1 compares keys. A value that
    `parse` reads is compared as what it means: line_no "01" is line 1. Leading zeros of a text field stay, because
    0007101 and 7101 are different invoice numbers.
    """
    stripped = (text or "").strip()
    try:
        return str(parse(field.kind, stripped))
    except ValueError:
        return stripped


def row_problems(file: str, number: int, row: dict[str, str | None], contract: Contract) -> list[Problem]:
    """The rules that one row, read as text, breaks, field by field in the order of the contract's fields.

    For each field, the first rule that fails, and no other for that field:

    - required: the value is missing (None), and the field is required. The value is "", and the message
      "<field> is empty, and the contract requires it". A missing value in an optional field breaks no rule.
    - kind: `parse` refuses the value. The message is the reason `parse` gives.
    - allowed: the field has an agreed list, and the value as written is not in it. The message
      "<value> is not one of <the list, joined with ", ">".
    """
    problems: list[Problem] = []
    for field in contract.fields:
        text = row[field.name]
        if text is None:
            if field.required:
                message = f"{field.name} is empty, and the contract requires it"
                problems.append(
                    Problem(file=file, row=number, rule="required", column=field.name, value="", message=message)
                )
            continue
        try:
            parse(field.kind, text)
        except ValueError as error:
            problems.append(
                Problem(file=file, row=number, rule="kind", column=field.name, value=text, message=str(error))
            )
            continue
        if field.allowed is not None and text not in field.allowed:
            message = f"{text} is not one of {', '.join(field.allowed)}"
            problems.append(
                Problem(file=file, row=number, rule="allowed", column=field.name, value=text, message=message)
            )
    return problems


def load(file: str, frame: pl.DataFrame, contract: Contract) -> Load:
    """Check every row of `frame`, a table read as text from `file`, and split the rows into accepted and quarantined.

    - Each row's problems are `row_problems`, then the key rule: when every key field has a value, and an earlier row
      has the same key, the row breaks the key rule. Keys are compared the way a person reads them, as in step 0.1:
      `key_value` gives each field's value. The column is the key's fields joined with ", ", the value the key's
      values as `key_value` gives them, joined with ", ", and the message "the key is already on row <the earlier
      row>". The first row with a key keeps it, whatever other rules it breaks.
    - A row with no problem is accepted, cast to its kinds with `parse` (None where it is empty).
    - A row with one problem or more is quarantined, with every problem. It counts once, however many rules it breaks,
      so rows_read is always rows_accepted plus rows_quarantined.
    """
    accepted: list[dict[str, Value]] = []
    quarantine: list[Problem] = []
    quarantined = 0
    first_row_of: dict[tuple[str, ...], int] = {}
    key_fields = [field for name in contract.key for field in contract.fields if field.name == name]
    for number, row in enumerate(frame.iter_rows(named=True), start=1):
        problems = row_problems(file, number, row, contract)
        values = [row[name] for name in contract.key]
        if all(value is not None for value in values):
            key = tuple(key_value(field, row[field.name]) for field in key_fields)
            if key in first_row_of:
                problems.append(
                    Problem(
                        file=file,
                        row=number,
                        rule="key",
                        column=", ".join(contract.key),
                        value=", ".join(key),
                        message=f"the key is already on row {first_row_of[key]}",
                    )
                )
            else:
                first_row_of[key] = number
        if problems:
            quarantine.extend(problems)
            quarantined += 1
        else:
            typed = {field.name: cast_value(field, row[field.name]) for field in contract.fields}
            accepted.append(typed)
    return Load(
        file=file,
        rows_read=frame.height,
        rows_accepted=len(accepted),
        rows_quarantined=quarantined,
        accepted=accepted,
        quarantine=quarantine,
    )


def quarantine_table(result: Load) -> pl.DataFrame:
    """The quarantine as a Polars table, one row per problem, for a person to read or a file to keep. Given."""
    schema = {name: pl.Int64() if name == "row" else pl.String() for name in Problem.model_fields}
    return pl.DataFrame([problem.model_dump() for problem in result.quarantine], schema=schema, orient="row")


if __name__ == "__main__":
    name = "northern-2026-11.csv"
    result = load(name, read_text(HERE / name), NORTHERN)
    counts = f"{result.rows_read} rows read, {result.rows_accepted} accepted, {result.rows_quarantined} quarantined"
    print(f"{result.file}: {counts}")
    with pl.Config(tbl_rows=20, fmt_str_lengths=60):
        print(quarantine_table(result).select("row", "rule", "column", "value", "message"))
