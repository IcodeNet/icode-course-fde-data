"""Each lesson's tests catch the mistakes a learner is likely to make.

Every case copies a step's solution, plants one bug in its main.py, runs the step's own tests on the copy and expects
them to fail. A planted bug that the tests do not catch is a gap in the specification.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

EXERCISES = Path(__file__).resolve().parents[1] / "course" / "exercises"

# (step, what the bug is, text in the solution's main.py, the text that replaces it)
PLANTED = [
    (
        "01",
        "an owner of only spaces is accepted",
        'if not (contract.owner or "").strip():',
        "if not contract.owner:",
    ),
    (
        "01",
        "a key field that is not a field is missed",
        "        if key_field not in field_names:\n",
        "        if False:\n",
    ),
    (
        "01",
        "any weight unit is accepted",
        'elif field.kind == "weight" and field.unit not in WEIGHT_UNITS:',
        'elif field.kind == "weight" and not field.unit:',
    ),
    (
        "01",
        "a lateness limit of 0 is accepted",
        "or contract.max_delay_hours < 1:",
        "or contract.max_delay_hours < 0:",
    ),
    (
        "01",
        "key values are compared with their spaces",
        'values = tuple((row.get(field) or "").strip() for field in key)',
        'values = tuple(row.get(field) or "" for field in key)',
    ),
    (
        "01",
        "a row with a missing key field is counted as a copy",
        "        if not missing:\n            rows_by_key",
        "        if True:\n            rows_by_key",
    ),
    (
        "01",
        "only the first two rows that share a key are reported",
        'listed = ", ".join(str(number) for number in numbers)',
        'listed = ", ".join(str(number) for number in numbers[:2])',
    ),
    (
        "02",
        "copies are found by the whole line, so a re-sent line written differently is missed",
        "key = (line.carrier, line.invoice_no, line.line_no)",
        "key = (line.carrier, line.invoice_no, line.line_no, line.amount, line.source_file)",
    ),
    (
        "02",
        "the carrier is left out of the key",
        "key = (line.carrier, line.invoice_no, line.line_no)",
        'key = ("", line.invoice_no, line.line_no)',
    ),
    (
        "02",
        "the first line with a key is counted as a copy",
        "        if key in seen:\n            copies.append(line)\n",
        "        if key in seen or not seen:\n            copies.append(line)\n",
    ),
    (
        "02",
        "the lines' references are compared without normalising",
        "if normalise_ref(line.consignment_ref) not in known]",
        "if line.consignment_ref not in known]",
    ),
    (
        "02",
        "the shipments' references are compared without normalising",
        "known = {normalise_ref(shipment.consignment_ref) for shipment in shipments}",
        "known = {shipment.consignment_ref for shipment in shipments}",
    ),
    (
        "02",
        "late events are found by the time received alone",
        "if event.event_time < cutoff <= event.received_time]",
        "if cutoff <= event.received_time]",
    ),
    (
        "02",
        "an event received exactly at the cutoff counts as on time",
        "if event.event_time < cutoff <= event.received_time]",
        "if event.event_time < cutoff < event.received_time]",
    ),
    (
        "02",
        "an event at the cutoff counts in the period",
        "if event.event_time < cutoff <= event.received_time]",
        "if event.event_time <= cutoff <= event.received_time]",
    ),
    (
        "01",
        "the shared key is printed as its first row wrote it",
        "the key ({', '.join(values)}) is not unique.",
        "the key ({', '.join(rows[numbers[0] - 1].get(field) or '' for field in key)}) is not unique.",
    ),
    (
        "01",
        "key fields are reported in alphabetical order",
        "    for key_field in contract.key:\n",
        "    for key_field in sorted(contract.key):\n",
    ),
    (
        "02",
        "invoice numbers are compared without their case",
        "key = (line.carrier, line.invoice_no, line.line_no)",
        "key = (line.carrier, line.invoice_no.upper(), line.line_no)",
    ),
    (
        "02",
        "two lines with one unmatched reference are reported once",
        "    return [line for line in lines if normalise_ref(line.consignment_ref) not in known]\n",
        "    found = {normalise_ref(line.consignment_ref): line for line in lines}\n"
        "    return [line for ref, line in found.items() if ref not in known]\n",
    ),
    (
        "02",
        "only copies from another file count",
        "        if key in seen:\n            copies.append(line)\n        seen.add(key)\n",
        "        if key in seen and line.source_file != lines[0].source_file:\n            copies.append(line)\n"
        "        seen.add(key)\n",
    ),
]


@pytest.mark.parametrize(("step", "bug", "old", "new"), PLANTED, ids=[f"{step}: {bug}" for step, bug, _, _ in PLANTED])
def test_the_steps_tests_catch_the_planted_bug(step, bug, old, new, tmp_path):
    copy = tmp_path / step
    shutil.copytree(EXERCISES / step / "solution", copy, ignore=shutil.ignore_patterns("__pycache__", ".*"))
    source = (copy / "main.py").read_text(encoding="utf-8")
    assert source.count(old) == 1, f"the text to replace is not in the solution once: {old!r}"
    (copy / "main.py").write_text(source.replace(old, new), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=copy,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 1, f"{step}: the tests pass with the bug '{bug}':\n{result.stdout[-2000:]}"
