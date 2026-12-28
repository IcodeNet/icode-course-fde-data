"""Step 6.2: quality checks as code, each with a severity and an owner, run on every load.

Step 1.3 checks each row against its contract as it is read. A load can still be wrong as a whole: a reference
missing on more lines than agreed, a currency nobody agreed, a line sent twice, an amount far outside the usual. This
step runs four kinds of check (completeness, validity, uniqueness and range) on a whole load. Each check says how
bad a failure is ("warn" or "stop") and who answers for it, and the tests run them on recorded loads. Every load,
check and person is invented. Run it with `python main.py`.
"""

import json
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

HERE = Path(__file__).parent
Row = dict[str, str]
# As in step 2.1: an optional minus, digits with commas between thousands or none, and up to two decimal places.
AMOUNT = re.compile(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?")


class Check(BaseModel):
    """One quality check, as agreed with the person who answers for it. Given.

    - completeness: less than `max_missing_share` of the rows (a fraction, 0.01 for one in a hundred) may leave any
      of `columns` empty; the check fails when the share missing reaches it.
    - validity: every value of the column is one of `allowed`, exactly as written.
    - uniqueness: no two rows share the values of `columns`.
    - range: every value of the column is an amount between `min_minor` and `max_minor` pence, both included.
    """

    name: str
    kind: Literal["completeness", "validity", "uniqueness", "range"]
    columns: list[str]
    severity: Literal["warn", "stop"]
    owner: str
    max_missing_share: Decimal | None = None
    allowed: list[str] | None = None
    min_minor: int | None = None
    max_minor: int | None = None


class Result(BaseModel):
    """One check's result on one load."""

    check: str
    severity: Literal["warn", "stop"]
    owner: str
    passed: bool
    # The rows that break the rule, by their place in the load (1 for the first row), in order.
    rows: list[int]
    message: str


class Report(BaseModel):
    """Every check's result on one load, and what happens to the load."""

    load: str
    results: list[Result]
    # "stop" if a stop check failed, "warn" if only warn checks failed, "pass" if none failed.
    outcome: Literal["pass", "warn", "stop"]


def load_checks(path: Path = HERE / "checks.json") -> list[Check]:
    """The checks agreed for Acme Haulage's invoice lines. Given."""
    return [Check.model_validate(check) for check in json.loads(path.read_text(encoding="utf-8"))["checks"]]


def load_recorded(path: Path = HERE / "loads.json") -> dict[str, list[Row]]:
    """The recorded loads, by name, each a list of rows as text. Given."""
    return {load["load"]: load["rows"] for load in json.loads(path.read_text(encoding="utf-8"))["loads"]}


def to_minor(amount: str) -> int | None:
    """An amount as whole pence, as step 2.1 reads it, or None if it is not one. Given."""
    if not AMOUNT.fullmatch(amount):
        return None
    return int(Decimal(amount.replace(",", "")) * 100)


def run_check(check: Check, rows: list[Row]) -> Result:
    """`check` run on a whole load.

    - A load with no rows fails every check, with the message "no rows: a check on an empty load proves nothing".
    - Otherwise `rows` lists the rows that break the rule, and the message is "passed" or "<n> of <total> rows fail".
      A value of only spaces counts as empty. Uniqueness lists every row of a key that repeats, the first one too, and
      compares values without the spaces around them. Range counts a value that is not an amount as breaking it.
    - Completeness passes while the share of rows listed is below `max_missing_share`, even with some listed; every
      other kind passes only with none listed.
    """

    def result(passed: bool, rows_found: list[int], message: str) -> Result:
        return Result(
            check=check.name,
            severity=check.severity,
            owner=check.owner,
            passed=passed,
            rows=rows_found,
            message=message,
        )

    if not rows:
        return result(False, [], "no rows: a check on an empty load proves nothing")
    numbered = list(enumerate(rows, start=1))
    if check.kind == "completeness":
        found = [n for n, row in numbered if any(not row.get(column, "").strip() for column in check.columns)]
        assert check.max_missing_share is not None
        passed = Decimal(len(found)) / len(rows) < check.max_missing_share
    elif check.kind == "validity":
        assert check.allowed is not None
        found = [n for n, row in numbered if row.get(check.columns[0], "") not in check.allowed]
        passed = not found
    elif check.kind == "uniqueness":
        keys = {n: tuple(row.get(column, "").strip() for column in check.columns) for n, row in numbered}
        seen = Counter(keys.values())
        found = [n for n, key in keys.items() if seen[key] > 1]
        passed = not found
    else:
        assert check.min_minor is not None and check.max_minor is not None
        low, high = check.min_minor, check.max_minor
        amounts = {n: to_minor(row.get(check.columns[0], "")) for n, row in numbered}
        found = [n for n, minor in amounts.items() if minor is None or not low <= minor <= high]
        passed = not found
    return result(passed, found, "passed" if passed else f"{len(found)} of {len(rows)} rows fail")


def run_checks(load: str, checks: list[Check], rows: list[Row]) -> Report:
    """Every check on the load, in the order given, and the load's outcome."""
    results = [run_check(check, rows) for check in checks]
    failed = [result for result in results if not result.passed]
    outcome: Literal["pass", "warn", "stop"]
    if any(result.severity == "stop" for result in failed):
        outcome = "stop"
    elif failed:
        outcome = "warn"
    else:
        outcome = "pass"
    return Report(load=load, results=results, outcome=outcome)


if __name__ == "__main__":
    checks = load_checks()
    for name, rows in load_recorded().items():
        report = run_checks(name, checks, rows)
        print(f"{name}: {report.outcome}")
        for result in report.results:
            if not result.passed:
                where = f", rows {', '.join(map(str, result.rows))}" if result.rows else ""
                print(f"    {result.severity}: {result.check}: {result.message}{where}. Owner: {result.owner}.")
