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
    (
        "10",
        "a file is known by its name, so a corrected file is ignored",
        "        if entry.sha256 == sha256:\n",
        "        if entry.sha256 == sha256 or (entry.source, entry.name) == (source, name):\n",
    ),
    (
        "10",
        "the hash is taken after the CSV is parsed",
        '    return "sha256:" + hashlib.sha256(data).hexdigest()\n',
        '    rows = [line.split(",") for line in data.decode().splitlines()]\n'
        '    return "sha256:" + hashlib.sha256(json.dumps(rows).encode()).hexdigest()\n',
    ),
    (
        "10",
        "line endings are normalised before hashing",
        '    return "sha256:" + hashlib.sha256(data).hexdigest()\n',
        '    return "sha256:" + hashlib.sha256(data.replace(b"\\r\\n", b"\\n")).hexdigest()\n',
    ),
    (
        "10",
        "a copy under another name is landed again",
        "        if entry.sha256 == sha256:\n",
        "        if entry.sha256 == sha256 and entry.name == name:\n",
    ),
    (
        "10",
        "every version is numbered 1",
        "    version = 1 + sum(1 for entry in entries if entry.source == source and entry.name == name)\n",
        "    version = 1\n",
    ),
    (
        "10",
        "the first version of a name is the one to read",
        "if key not in latest or entry.version > latest[key].version:",
        "if key not in latest:",
    ),
    (
        "10",
        "the last entry is the one to read",
        "if key not in latest or entry.version > latest[key].version:",
        "if True:",
    ),
    (
        "12",
        "type inference is left on in Polars, so leading zeros vanish",
        'return pl.read_csv(path, infer_schema=False, null_values=[""])',
        'return pl.read_csv(path, null_values=[""])',
    ),
    (
        "12",
        "type inference is left on in pandas, so leading zeros vanish",
        'return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""], skip_blank_lines=False)',
        'return pd.read_csv(path, keep_default_na=False, na_values=[""], skip_blank_lines=False)',
    ),
    (
        "12",
        "pandas reads the service code NA as missing",
        'return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""], skip_blank_lines=False)',
        'return pd.read_csv(path, dtype=str, na_values=[""], skip_blank_lines=False)',
    ),
    (
        "12",
        "a failed cast becomes a null with no reason",
        "                failures.append(CastFailure(row=number, column=field.name, value=text, reason=str(error)))\n",
        "                pass\n",
    ),
    (
        "12",
        "an empty value is counted as a cast failure",
        "            if text is None:\n                row[field.name] = None\n                continue\n",
        "",
    ),
    (
        "12",
        "a row with a failure is dropped",
        "        rows.append(row)\n",
        "        if not any(failure.row == number for failure in failures):\n            rows.append(row)\n",
    ),
    (
        "12",
        "a value is stripped of its spaces before the cast",
        "row[field.name] = parse(field.kind, text)",
        "row[field.name] = parse(field.kind, text.strip())",
    ),
    (
        "14",
        "a rejected row is dropped with no record",
        "            quarantine.extend(problems)\n",
        "",
    ),
    (
        "14",
        "the counts do not add up: problems are counted, not rows",
        "            quarantined += 1\n",
        "            quarantined += len(problems)\n",
    ),
    (
        "14",
        "an empty optional field breaks the required rule",
        "            if field.required:\n",
        "            if True:\n",
    ),
    (
        "14",
        "a value that does not fit its kind is also checked against its list",
        'rule="kind", column=field.name, value=text, message=str(error))\n            )\n            continue\n',
        'rule="kind", column=field.name, value=text, message=str(error))\n            )\n',
    ),
    (
        "14",
        "a quarantined first row gives up its key",
        "            else:\n                first_row_of[key] = number\n",
        "            elif not problems:\n                first_row_of[key] = number\n",
    ),
    (
        "14",
        "a row with an empty key field is checked for its key",
        "        if all(value is not None for value in values):\n",
        "        if True:\n",
    ),
    (
        "14",
        "accepted rows are kept as text",
        "            typed = {field.name: cast_value(field, row[field.name]) for field in contract.fields}\n",
        "            typed = dict(row)\n",
    ),
    (
        "16",
        "a renamed column is read as a new, empty one",
        "    renamed = [pl.col(column).alias(field) for column, field in version.columns.items()]\n",
        "    renamed = [\n"
        "        (pl.col(column) if column in frame.columns else pl.lit(None, pl.String)).alias(field)\n"
        "        for column, field in version.columns.items()\n"
        "    ]\n",
    ),
    (
        "16",
        "a new version is applied to files landed before it",
        "if in_force(version, landed_at) and drift(header, version) == Drift(added=[], missing=[])",
        "if (version.valid_to is None or landed_at < version.valid_to)\n"
        "        and drift(header, version) == Drift(added=[], missing=[])",
    ),
    (
        "16",
        "an old version is applied after it ends",
        "if in_force(version, landed_at) and drift(header, version) == Drift(added=[], missing=[])",
        "if version.valid_from <= landed_at and drift(header, version) == Drift(added=[], missing=[])",
    ),
    (
        "16",
        "the version in force reads a file whatever its layout",
        "if in_force(version, landed_at) and drift(header, version) == Drift(added=[], missing=[])",
        "if in_force(version, landed_at)",
    ),
    (
        "16",
        "a new column is ignored",
        "if in_force(version, landed_at) and drift(header, version) == Drift(added=[], missing=[])",
        "if in_force(version, landed_at) and not drift(header, version).missing",
    ),
    (
        "16",
        "when two versions fit, the earlier one wins",
        "return max(fitting, key=lambda version: version.valid_from, default=None)",
        "return min(fitting, key=lambda version: version.valid_from, default=None)",
    ),
    (
        "16",
        "column names are compared without their case",
        "    added = [name for name in header if name not in version.columns]\n",
        "    added = [name for name in header if name.lower() not in version.columns]\n",
    ),
    (
        "10",
        "the manifest is appended to in place, so a crash can leave half a line",
        '    with temporary.open("w", encoding="utf-8") as file:\n'
        '        file.write(old + entry.model_dump_json() + "\\n")\n'
        "        file.flush()\n"
        "        os.fsync(file.fileno())\n"
        "    os.replace(temporary, path)\n",
        '    with path.open("a", encoding="utf-8") as file:\n        file.write(entry.model_dump_json() + "\\n")\n',
    ),
    (
        "12",
        "a quoted empty field is read as text in Polars",
        'return pl.read_csv(path, infer_schema=False, null_values=[""])',
        "return pl.read_csv(path, infer_schema=False)",
    ),
    (
        "12",
        "pandas skips a blank line, so its rows are numbered differently",
        'na_values=[""], skip_blank_lines=False)',
        'na_values=[""])',
    ),
    (
        "12",
        "an amount too large for its column is accepted",
        '        if len(text.lstrip("-").split(".")[0].replace(",", "")) > MONEY_DIGITS:\n',
        "        if False:\n",
    ),
    (
        "14",
        "a quoted empty field is read as text, so the required rule misses it",
        'return pl.read_csv(path, infer_schema=False, null_values=[""])',
        "return pl.read_csv(path, infer_schema=False)",
    ),
    (
        "14",
        "keys are compared as written, so a key with a space is a new key",
        "            key = tuple(key_value(field, row[field.name]) for field in key_fields)\n",
        '            key = tuple(row[field.name] or "" for field in key_fields)\n',
    ),
    (
        "16",
        "a landing time with an offset is labelled UTC without converting it",
        'when = f"{landed_at.astimezone(UTC):%d %B %Y %H:%M} UTC"',
        'when = f"{landed_at:%d %B %Y %H:%M} UTC"',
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
