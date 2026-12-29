"""Step 7.4: keeping and deleting, by a written schedule, without changing a total finance has seen.

Step 7.3 keeps personal data out of the AI step. The pipeline's own tables still hold it: the delivery notes name
drivers and recipients, the events carry drivers' pseudonyms, and the AI step's inputs are kept to check its drafts.
This step works out, from a written retention schedule, which rows have been kept as long as the schedule allows,
and erases one person's data on request: rows are deleted or anonymised as the schedule says, and the totals finance
has seen stay exactly as they were. Every table, row and person is invented. Run it with `python main.py`.
"""

import calendar
import hashlib
import hmac
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

HERE = Path(__file__).parent
# The course's test key, which is not a secret: the given tables' pseudonyms were made with it, as in step 7.3.
TEST_KEY = b"course-test-key-not-a-secret"
Row = dict[str, str | None]
Tables = dict[str, list[Row]]


class Rule(BaseModel):
    """One table's line in the retention schedule. Given."""

    table: str
    holds: str
    # The column that holds the day the keeping starts from (ISO dates, such as 2026-10-06).
    date_field: str
    keep_months: int = Field(ge=1)
    # What happens to a row at the end: deleted, or anonymised by emptying its personal fields.
    then: Literal["delete", "anonymise"]
    personal_fields: list[str]
    why: str


class Change(BaseModel):
    """One row deleted or anonymised, and in which table."""

    table: str
    id: str
    action: Literal["delete", "anonymise"]


class Totals(BaseModel):
    """What finance has seen: the pence billed per currency, and the delivery events per kind. Given."""

    billed_minor: dict[str, int]
    events: dict[str, int]


def load_schedule(path: Path = HERE / "retention.json") -> list[Rule]:
    """acme-logistics' retention schedule. Given."""
    return [Rule.model_validate(rule) for rule in json.loads(path.read_text(encoding="utf-8"))["schedule"]]


def load_tables(path: Path = HERE / "tables.json") -> Tables:
    """Four of acme-logistics' tables, each a list of rows with an `id`. Given."""
    tables: Tables = json.loads(path.read_text(encoding="utf-8"))["tables"]
    return tables


def pseudonym(name: str, key: bytes) -> str:
    """A person's pseudonym, as step 7.3 makes it. Given."""
    normalised = " ".join(name.split()).casefold()
    if not normalised:
        raise ValueError("no name to make a pseudonym of")
    return "person-" + hmac.new(key, normalised.encode("utf-8"), hashlib.sha256).hexdigest()[:12]


def totals(tables: Tables) -> Totals:
    """The numbers finance has seen, worked out from the tables. Given."""
    billed: dict[str, int] = {}
    for line in tables["invoice_lines"]:
        currency, amount = line["currency"] or "", Decimal((line["amount"] or "").replace(",", ""))
        billed[currency] = billed.get(currency, 0) + int(amount * 100)
    events: dict[str, int] = {}
    for event in tables["events"]:
        events[event["kind"] or ""] = events.get(event["kind"] or "", 0) + 1
    return Totals(billed_minor=billed, events=events)


def keep_until(start: date, months: int) -> date:
    """The day a row stops being kept: `months` calendar months after `start`, on the same day of the month, or on
    the month's last day when it is shorter (31 October 2026 and 4 months is 28 February 2027). The row may be kept
    on the day before; on this day it is due."""
    month_index = start.month - 1 + months
    year, month = start.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


def expired(schedule: list[Rule], tables: Tables, today: date) -> list[Change]:
    """Every row whose keeping has ended on or before `today`, with what the schedule says to do, in the order of
    the schedule and then of each table. A table with no rule raises ValueError: "no retention rule for <table>"."""
    rules = {rule.table: rule for rule in schedule}
    for table in tables:
        if table not in rules:
            raise ValueError(f"no retention rule for {table}")
    found = []
    for rule in schedule:
        for row in tables.get(rule.table, []):
            if keep_until(date.fromisoformat(row[rule.date_field] or ""), rule.keep_months) <= today:
                found.append(Change(table=rule.table, id=row["id"] or "", action=rule.then))
    return found


def erase(schedule: list[Rule], tables: Tables, person: str, key: bytes) -> tuple[Tables, list[Change]]:
    """A person's data erased on request, without changing `tables`: a new set of tables, and every change made, in
    the order of the tables and their rows.

    A row refers to the person when one of its table's personal fields is their whole name (compared as `pseudonym`
    compares names, so "Reed" is not Tom Reed), is their pseudonym, or contains their pseudonym (as a redacted note
    does). Such a row is deleted or anonymised (each personal field set to None), as its table's rule says. Tables
    with no personal fields, and rows that do not refer to the person, are kept as they are. A table with no rule
    raises ValueError: "no retention rule for <table>", as `expired` does, so no person's data is left in a table
    nobody wrote a rule for.
    """
    name = " ".join(person.split()).casefold()
    alias = pseudonym(person, key)

    def refers(row: Row, fields: list[str]) -> bool:
        for field in fields:
            value = row.get(field) or ""
            if " ".join(value.split()).casefold() == name or alias in value:
                return True
        return False

    rules = {rule.table: rule for rule in schedule}
    missing = [table for table in tables if table not in rules]
    if missing:
        raise ValueError(f"no retention rule for {missing[0]}")
    kept: Tables = {}
    changes = []
    for table, rows in tables.items():
        rule = rules[table]
        kept[table] = []
        for row in rows:
            if not refers(row, rule.personal_fields):
                kept[table].append(dict(row))
                continue
            changes.append(Change(table=table, id=row["id"] or "", action=rule.then))
            if rule.then == "anonymise":
                kept[table].append({**row, **{field: None for field in rule.personal_fields}})
    return kept, changes


if __name__ == "__main__":
    schedule, tables = load_schedule(), load_tables()
    for day in (date(2027, 1, 20), date(2027, 11, 20)):
        due = expired(schedule, tables, day)
        print(f"On {day}: {', '.join(f'{c.action} {c.table} {c.id}' for c in due) or 'nothing is due'}")
    after, changes = erase(schedule, tables, "Tom Reed", TEST_KEY)
    print("Erasing Tom Reed: " + ", ".join(f"{c.action} {c.table} {c.id}" for c in changes))
    print(f"Totals before: {totals(tables)}")
    print(f"Totals after:  {totals(after)}")
