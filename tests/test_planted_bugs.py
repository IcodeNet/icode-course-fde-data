"""Each lesson's tests catch the mistakes a learner is likely to make.

Every case copies a step's solution, plants one bug in its main.py, runs the step's own tests on the copy and expects
them to fail. A planted bug that the tests do not catch is a gap in the specification.
"""

import importlib.util
import json
import shutil
import subprocess
import sys
from functools import cache
from pathlib import Path

import pytest

COURSE = Path(__file__).resolve().parents[1] / "course"
EXERCISES = COURSE / "exercises"
# Steps that run PySpark, which needs Java 17 or later, as `config.java.steps` in course/package.json lists them
# (`npm test` and `npm run help` read the same list). Without such a Java, their tests fail on the Java check whatever
# the code holds, so their planted bugs are caught only with one.
NEEDS_JAVA = set(json.loads((COURSE / "package.json").read_text(encoding="utf-8"))["config"]["java"]["steps"])


@cache
def java_problem() -> str | None:
    """What step 4.5's own check (`java_problem` in its main.py) says about this computer's Java: None when it is
    Java 17 or later."""
    spec = importlib.util.spec_from_file_location("step_48_main", EXERCISES / "48" / "solution" / "main.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    problem: str | None = module.java_problem()
    return problem


# Step 4.4's line key, which four planted bugs replace.
LINE_KEY_46 = (
    "    to_json(nullif(trim(carrier), '')) || '/' || to_json(nullif(trim(invoice_no), '')) || '/'\n"
    "        || cast(cast(line_no as integer) as varchar) as line_key,\n"
)
# Step 2.1's rule for an amount, matched on the text as written, in DuckDB's SQL (steps 4.3 and 4.4), and the same
# rule checked only after the commas are removed, which lets 4,35 through as 435.00.
AMOUNT_CHECK = "when regexp_full_match(amount, '-?([0-9]{1,3}(,[0-9]{3})+|[0-9]+)([.][0-9]{1,2})?')\n"
STRIPPED_CHECK = "when regexp_full_match(replace(amount, ',', ''), '-?[0-9]+([.][0-9]{1,2})?')\n"
# Step 4.5's latest, written with a window: the text that two planted bugs replace.
LATEST_48 = (
    '    newest_first = Window.partitionBy("consignment_ref").orderBy(\n'
    '        F.desc_nulls_last("updated_at"), F.desc_nulls_last("update_no")\n'
    "    )\n"
    '    numbered = updates.withColumn("n", F.row_number().over(newest_first))\n'
    '    return numbered.where(F.col("n") == 1).select("consignment_ref", "customer", "weight_kg", "delivered_on")\n'
)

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
    (
        "20",
        "an amount is read as a float, so \u00a34.35 becomes 434 pence",
        'return Money(minor=int(Decimal(amount.replace(",", "")) * 100), currency=currency)',
        'return Money(minor=int(float(amount.replace(",", "")) * 100), currency=currency)',
    ),
    (
        "20",
        "a total rounded per line when the card rounds per invoice",
        '    if rounding == "per line":\n',
        "    if True:\n",
    ),
    (
        "20",
        "pounds are added to euros",
        "    if a.currency != b.currency:\n",
        "    if False:\n",
    ),
    (
        "20",
        "half up and half even are swapped",
        'rounding = ROUND_HALF_UP if rule == "half up" else ROUND_HALF_EVEN',
        'rounding = ROUND_HALF_EVEN if rule == "half up" else ROUND_HALF_UP',
    ),
    (
        "20",
        "a total is rounded per invoice when the card rounds per line",
        '    if rounding == "per line":\n',
        "    if False:\n",
    ),
    (
        "20",
        "an amount with three decimal places is accepted",
        "    if not AMOUNT.fullmatch(amount):\n",
        "    if False:\n",
    ),
    (
        "22",
        "today's rate is used instead of the invoice date's",
        "    return max(earlier, key=lambda rate: rate.day)",
        "    return max(rates, key=lambda rate: rate.day)",
    ),
    (
        "22",
        "a weekend date with no rate is filled from the next day instead of the last",
        "    return max(earlier, key=lambda rate: rate.day)",
        "    return min([rate for rate in rates if rate.day >= day] or earlier, key=lambda rate: rate.day)",
    ),
    (
        "22",
        "a rate weeks old is used as if the rates were complete",
        "    earlier = [rate for rate in rates if day - timedelta(days=MAX_AGE_DAYS) <= rate.day <= day]",
        "    earlier = [rate for rate in rates if rate.day <= day]",
    ),
    (
        "22",
        "the invoice date is kept instead of the rate's own date",
        "rate_day=rate.day)",
        "rate_day=day)",
    ),
    (
        "22",
        "the pounds are rounded half even, not half up",
        "rounding=ROUND_HALF_UP))",
        "rounding=__import__('decimal').ROUND_HALF_EVEN))",
    ),
    (
        "22",
        "an amount already in pounds is converted",
        '    if amount.currency != "EUR":\n',
        "    if False:\n",
    ),
    (
        "24",
        "tonnes read as kilograms",
        "    return Decimal(weight) * KG_IN[unit]",
        "    return Decimal(weight)",
    ),
    (
        "24",
        "the divisor applied to centimetres as if they were metres",
        "    return Decimal(space_cm3) / Decimal(divisor)",
        "    return Decimal(space_cm3) / Decimal(1000000) / Decimal(divisor)",
    ),
    (
        "24",
        "only one pallet of a consignment counts",
        "consignment.height_cm * consignment.pallets",
        "consignment.height_cm",
    ),
    (
        "24",
        "the smaller of the two weights is charged",
        "    return math.ceil(max(actual_kg, volumetric))",
        "    return math.ceil(min(actual_kg, volumetric))",
    ),
    (
        "24",
        "the chargeable weight is rounded down",
        "    return math.ceil(max(actual_kg, volumetric))",
        "    return math.floor(max(actual_kg, volumetric))",
    ),
    (
        "24",
        "KG is accepted as a unit",
        "    if unit not in KG_IN:\n",
        "    unit = unit.lower()\n    if unit not in KG_IN:\n",
    ),
    (
        "26",
        "a weight exactly on a bound priced in the wrong tier",
        "        if tier.over_kg < kg and (tier.up_to_kg is None or kg <= tier.up_to_kg):",
        "        if tier.over_kg <= kg and (tier.up_to_kg is None or kg < tier.up_to_kg):",
    ),
    (
        "26",
        "a surcharge taken from the wrong week",
        "    earlier = [fuel for fuel in card.fuel if fuel.from_day <= delivered_on]",
        "    earlier = [fuel for fuel in card.fuel if fuel.from_day < delivered_on]",
    ),
    (
        "26",
        "a gap between two tiers is missed",
        "        elif following.over_kg > tier.up_to_kg:\n",
        "        elif False:\n",
    ),
    (
        "26",
        "an overlap between two tiers is missed",
        "        elif following.over_kg < tier.up_to_kg:\n",
        "        elif False:\n",
    ),
    (
        "26",
        "the tiers are sorted before they are checked",
        "    problems: list[str] = []\n",
        "    tiers = sorted(tiers, key=lambda t: t.over_kg)\n    problems: list[str] = []\n",
    ),
    (
        "26",
        "a last tier with an upper bound is accepted",
        "    if tiers[-1].up_to_kg is not None:\n",
        "    if False:\n",
    ),
    (
        "28",
        "a fee that is not on the card priced at what was billed",
        "        agreed = Money(minor=0, currency=currency)\n",
        "        agreed = to_money(line.billed, line.currency)\n",
    ),
    (
        "28",
        "the fuel surcharge is rounded down",
        "            agreed = Money(minor=half_up(exact), currency=currency)\n",
        "            agreed = Money(minor=int(exact), currency=currency)\n",
    ),
    (
        "28",
        "a fee's quantity is ignored",
        "        agreed = Money(minor=price.minor * line.quantity, currency=currency)\n",
        "        agreed = price\n",
    ),
    (
        "28",
        "the difference is agreed minus billed",
        "    difference = Money(minor=billed.minor - agreed.minor, currency=currency)",
        "    difference = Money(minor=agreed.minor - billed.minor, currency=currency)",
    ),
    (
        "28",
        "an undercharge is not reported",
        "        differences=[item for item in priced if item.difference.minor != 0],",
        "        differences=[item for item in priced if item.difference.minor > 0],",
    ),
    (
        "28",
        "a fee is matched without its case",
        "    elif line.charge in card.fees:\n        price = to_money(card.fees[line.charge], currency)",
        "    elif line.charge.lower() in card.fees:\n"
        "        price = to_money(card.fees[line.charge.lower()], currency)",
    ),
    (
        "20",
        "the exact lines are added as floats before the total is rounded",
        "    return Money(minor=round_minor(sum(exact_lines, Decimal(0)), rule), currency=currency)",
        "    floats = sum(float(line) for line in exact_lines)\n"
        "    return Money(minor=round_minor(Decimal(floats), rule), currency=currency)",
    ),
    (
        "24",
        "a weight of zero or below is accepted",
        "    if not WEIGHT.fullmatch(weight) or Decimal(weight) <= 0:\n",
        "    if False:\n",
    ),
    (
        "28",
        "a line in another currency is priced against the card",
        "    if line.currency != currency:\n        raise ValueError(",
        "    if False:\n        raise ValueError(",
    ),
    (
        "28",
        "a card whose tiers overlap still prices lines",
        '    if problems:\n        raise ValueError(f"the card',
        '    if False:\n        raise ValueError(f"the card',
    ),
    (
        "28",
        "a delivery's quantity other than 1 is accepted",
        "        if line.quantity != 1:\n",
        "        if False:\n",
    ),
    (
        "30",
        "the latest file wins over a correction",
        "        elif later_version:\n",
        "        elif True:\n",
    ),
    (
        "30",
        "a credit note is dropped as a copy, because copies are found by consignment and charge",
        "    return frame.with_columns(copy=~pl.struct(KEY + CONTENT).is_first_distinct())",
        '    return frame.with_columns(copy=~pl.struct(["carrier", "consignment_ref", "charge"]).is_first_distinct())',
    ),
    (
        "30",
        "the amount is compared as the carrier wrote it, so 1204.50 is not a copy of 1,204.50",
        'CONTENT = ["consignment_ref", "charge", "minor", "currency"]',
        'CONTENT = ["consignment_ref", "charge", "amount", "currency"]',
    ),
    (
        "30",
        "the currency is left out of the content",
        'CONTENT = ["consignment_ref", "charge", "minor", "currency"]',
        'CONTENT = ["consignment_ref", "charge", "minor"]',
    ),
    (
        "30",
        "the last copy is kept and the first one marked",
        "    return frame.with_columns(copy=~pl.struct(KEY + CONTENT).is_first_distinct())",
        "    return frame.with_columns(copy=~pl.struct(KEY + CONTENT).is_last_distinct())",
    ),
    (
        "30",
        "a disagreement is settled by keeping the first row",
        "            held_keys.add(row.key)\n            del current[row.key]\n",
        "            pass\n",
    ),
    (
        "30",
        "a correction is accepted from any file with a higher version",
        "        later_version = line is not None and row.file == line.file and row.version > line.version\n",
        "        later_version = line is not None and row.version > line.version\n",
    ),
    (
        "30",
        "the totals add pounds and euros together",
        "        sums[row.currency] = sums.get(row.currency, 0) + row.minor",
        '        sums["GBP"] = sums.get("GBP", 0) + row.minor',
    ),
    (
        "32",
        "the rule changes a letter O to a zero, so a reference with a typing mistake becomes a real one",
        '    match = REFERENCE.fullmatch(SEPARATORS.sub("", written.upper()))',
        '    match = REFERENCE.fullmatch(SEPARATORS.sub("", written.upper()).replace("O", "0"))',
    ),
    (
        "32",
        "the normalised reference replaces the reference as written",
        "        KeyedLine(line=line, ref_key=normalise_ref(line.consignment_ref),"
        " carrier_key=normalise_carrier(line.carrier))",
        "        KeyedLine(\n"
        '            line=line.model_copy(update={"consignment_ref": normalise_ref(line.consignment_ref) or ""}),\n'
        "            ref_key=normalise_ref(line.consignment_ref),\n"
        "            carrier_key=normalise_carrier(line.carrier),\n"
        "        )",
    ),
    (
        "32",
        "every character that is not a letter or a digit is removed, not only separators",
        'SEPARATORS = re.compile(r"[\\s\\-/.]")',
        'SEPARATORS = re.compile(r"[^A-Za-z0-9]")',
    ),
    (
        "32",
        "digits are matched with \\d, so digits from another script pass",
        'REFERENCE = re.compile(r"(?:ACM)?([0-9]{6})")',
        'REFERENCE = re.compile(r"(?:ACM)?(\\d{6})")',
    ),
    (
        "32",
        "a reference of any length is accepted",
        'REFERENCE = re.compile(r"(?:ACM)?([0-9]{6})")',
        'REFERENCE = re.compile(r"(?:ACM)?([0-9]+)")',
    ),
    (
        "32",
        "a postcode's spaces are removed and not put back",
        '    return f"{match.group(1)} {match.group(2)}" if match else None',
        '    return f"{match.group(1)}{match.group(2)}" if match else None',
    ),
    (
        "32",
        "a carrier is taken from the start of the name",
        "    return CARRIERS.get(name)",
        "    return next((value for key, value in CARRIERS.items() if name.startswith(key)), None)",
    ),
    (
        "32",
        "a carrier name is compared without its case removed",
        '    name = LEGAL_FORM.sub("", " ".join(written.lower().split()))',
        '    name = LEGAL_FORM.sub("", " ".join(written.split()))',
    ),
    (
        "34",
        "a many-to-many join is allowed, so a charge is counted twice",
        '    if kind not in ("one to one", "many to one"):\n',
        '    if kind == "one to many":\n',
    ),
    (
        "34",
        "unmatched lines are dropped, as an inner join drops them",
        '    unmatched = lines.join(other, on="ref_key", how="anti", maintain_order="left")',
        "    unmatched = lines.clear()",
    ),
    (
        "34",
        "missing keys are counted as a repeated key",
        "        keys = frame.get_column(on).drop_nulls()\n",
        "        keys = frame.get_column(on)\n",
    ),
    (
        "34",
        "the totals are not checked after the join",
        "    if rows_after != lines.height or after != before:\n",
        "    if False:\n",
    ),
    (
        "34",
        "only the lines' own side is counted for the relationship",
        '    return f"{sides[0]} to {sides[1]}"  # type: ignore[return-value]',
        '    return f"{sides[0]} to one"  # type: ignore[return-value]',
    ),
    (
        "34",
        "the matched lines are sorted by key instead of kept in the lines' order",
        '    matched = lines.join(other.drop("consignment_ref", strict=False), on="ref_key", how="inner",'
        ' maintain_order="left")',
        '    matched = lines.join(other.drop("consignment_ref", strict=False), on="ref_key", how="inner")'
        '.sort("ref_key")',
    ),
    (
        "36",
        "a near match is accepted automatically on a large charge",
        "    if abs(minor) >= LIMITS[line.currency]:\n",
        "    if False:\n",
    ),
    (
        "36",
        "two candidates with the same score are settled by order",
        "    if len(best) > 1:\n",
        "    if False:\n",
    ),
    (
        "36",
        "candidates with the same score keep the order of the references given",
        "    return sorted(found, key=lambda candidate: (-candidate.score, candidate.ref))",
        "    return found",
    ),
    (
        "36",
        "a line exactly at the money limit is matched automatically",
        "    if abs(minor) >= LIMITS[line.currency]:\n",
        "    if abs(minor) > LIMITS[line.currency]:\n",
    ),
    (
        "36",
        "a large credit is matched automatically, because its amount is below zero",
        "    if abs(minor) >= LIMITS[line.currency]:\n",
        "    if minor >= LIMITS[line.currency]:\n",
    ),
    (
        "36",
        "the money limit is checked before a tie",
        "    if len(best) > 1:\n",
        "    if len(best) > 1 and abs(minor) < LIMITS[line.currency]:\n",
    ),
    (
        "36",
        "references that clean to the same text are scored once, so the order of the references decides",
        "    found = [Candidate(ref=refs[index], score=round(score, PLACES)) for _, score, index in scored"
        " if cleaned[index]]",
        "    by_text = {text: ref for text, ref in zip(cleaned, refs, strict=True) if text}\n"
        "    found = [\n"
        "        Candidate(ref=by_text[cleaned[index]], score=round(score, PLACES))\n"
        "        for _, score, index in scored\n"
        "        if cleaned[index]\n"
        "    ]",
    ),
    (
        "30",
        "the content leaves out the charge and the reference, so another line with the same amount is dropped",
        'CONTENT = ["consignment_ref", "charge", "minor", "currency"]',
        'CONTENT = ["minor", "currency"]',
    ),
    (
        "30",
        "a later version that goes back to an earlier amount is treated as a copy",
        "            if line is not None and later_version and content(row) != content(line):\n",
        "            if False:\n",
    ),
    (
        "30",
        "the corrections of a held line are still reported",
        "    corrections = [correction for correction in corrections if correction.by.key not in held_keys]\n",
        "",
    ),
    (
        "30",
        "the copies of a held row are held too",
        "    held = [row for row in rows if row.key in held_keys and row.position not in copy_positions]",
        "    held = [row for row in rows if row.key in held_keys]",
    ),
    (
        "32",
        "a legal-form word is removed anywhere in the name, not only at its end",
        'LEGAL_FORM = re.compile(r"\\s+(?:ltd\\.?|limited)$")',
        'LEGAL_FORM = re.compile(r"\\s+(?:ltd\\.?|limited)")',
    ),
    (
        "36",
        "the money limit is applied to lines in pounds only",
        "    if abs(minor) >= LIMITS[line.currency]:\n",
        '    if line.currency == "GBP" and abs(minor) >= LIMITS["GBP"]:\n',
    ),
    (
        "36",
        "a reference scoring exactly the threshold is left out",
        "    scored = process.extract(query, cleaned, scorer=fuzz.ratio, limit=None, score_cutoff=THRESHOLD)",
        "    scored = process.extract(query, cleaned, scorer=fuzz.ratio, limit=None, score_cutoff=THRESHOLD + 1e-9)",
    ),
    (
        "36",
        "an empty reference is scored, so it matches an empty reference at 100",
        " for _, score, index in scored if cleaned[index]]",
        " for _, score, index in scored]",
    ),
    (
        "40",
        "NULL is compared with =, so the unmatched lines vanish",
        "        WHERE s.consignment_ref IS NULL\n",
        "        WHERE s.consignment_ref = NULL\n",
    ),
    (
        "40",
        "NOT IN finds the unmatched lines, so the line whose key is NULL is lost",
        "        LEFT JOIN shipments AS s ON l.ref_key = s.consignment_ref\n        WHERE s.consignment_ref IS NULL\n",
        "        WHERE l.ref_key NOT IN (SELECT consignment_ref FROM shipments)\n",
    ),
    (
        "40",
        "the CSV is written to Parquet with guessed types, so references become numbers and 1.5e3 becomes 1500.0",
        '            f"COPY (SELECT * FROM read_csv({sql_path(csv_path)}, all_varchar = true))"',
        '            f"COPY (SELECT * FROM read_csv({sql_path(csv_path)}))"',
    ),
    (
        "40",
        "the unmatched lines have no ORDER BY, so they come back in whatever order the file holds them",
        "        WHERE s.consignment_ref IS NULL\n        ORDER BY l.invoice_no, l.line_no\n",
        "        WHERE s.consignment_ref IS NULL\n",
    ),
    (
        "40",
        "the Parquet file is written straight under its final name, so a crash leaves a part-written file there",
        '            f" TO {sql_path(temporary)} (FORMAT parquet)"\n        )\n        con.close()\n'
        "        os.replace(temporary, target)\n",
        '            f" TO {sql_path(target)} (FORMAT parquet)"\n        )\n        con.close()\n',
    ),
    (
        "40",
        "the Parquet file is moved with shutil.move, which copies it under the final name when the rename fails",
        "        os.replace(temporary, target)\n",
        "        __import__('shutil').move(temporary, target)\n",
    ),
    (
        "40",
        "a path is put into the SQL as it is, so a folder with an apostrophe in its name ends the text early",
        """    return "'" + path.as_posix().replace("'", "''") + "'"\n""",
        """    return "'" + path.as_posix() + "'"\n""",
    ),
    (
        "40",
        "the Parquet file is written again every time",
        "    if not target.exists():\n",
        "    if True:\n",
    ),
    (
        "40",
        "the matched lines are added up across currencies",
        "        SELECT l.currency, SUM(l.minor)",
        "        SELECT 'GBP' AS currency, SUM(l.minor)",
    ),
    (
        "40",
        "the view casts every amount, so a third decimal place is rounded instead of refused",
        "           WHEN regexp_full_match(amount, '-?([0-9]{{1,3}}(,[0-9]{{3}})+|[0-9]+)([.][0-9]{{1,2}})?')\n",
        "           WHEN true\n",
    ),
    (
        "40",
        "the view checks the amount after removing its commas, so 4,35 is read as 435.00",
        "           WHEN regexp_full_match(amount, '-?([0-9]{{1,3}}(,[0-9]{{3}})+|[0-9]+)([.][0-9]{{1,2}})?')\n",
        "           WHEN regexp_full_match(replace(amount, ',', ''), '-?[0-9]+([.][0-9]{{1,2}})?')\n",
    ),
    (
        "42",
        "the window is ordered by time alone, so a tie lets the kept row change from run to run",
        "ORDER BY updated_at DESC NULLS LAST, update_no DESC NULLS LAST\n",
        "ORDER BY updated_at DESC NULLS LAST\n",
    ),
    (
        "42",
        "the earliest update is kept instead of the latest",
        "ORDER BY updated_at DESC NULLS LAST, update_no DESC NULLS LAST\n",
        "ORDER BY updated_at ASC, update_no ASC\n",
    ),
    (
        "42",
        "the largest of each column is kept with GROUP BY and max(), not the latest update",
        "        SELECT consignment_ref, customer, weight_kg, delivered_on\n"
        "        FROM (\n"
        "            SELECT *,\n"
        "                   ROW_NUMBER() OVER (\n"
        "                       PARTITION BY consignment_ref ORDER BY updated_at DESC NULLS LAST,"
        " update_no DESC NULLS LAST\n"
        "                   ) AS n\n"
        "            FROM updates\n"
        "        )\n"
        "        WHERE n = 1\n",
        "        SELECT consignment_ref, max(customer), max(weight_kg), max(delivered_on)\n"
        "        FROM updates\n"
        "        GROUP BY consignment_ref\n",
    ),
    (
        "42",
        "an update with no time sorts first, as NULLs do under DESC in PostgreSQL and Snowflake",
        "ORDER BY updated_at DESC NULLS LAST, update_no DESC NULLS LAST\n",
        "ORDER BY updated_at DESC NULLS FIRST, update_no DESC NULLS LAST\n",
    ),
    (
        "42",
        "NULLS LAST is left out, so where NULLs go first under DESC an update with no time is the latest",
        "ORDER BY updated_at DESC NULLS LAST, update_no DESC NULLS LAST\n",
        "ORDER BY updated_at DESC, update_no DESC\n",
    ),
    (
        "42",
        "a tie on any earlier time is reported, not only on the latest",
        "            WHERE (consignment_ref, updated_at) IN (\n"
        "                SELECT consignment_ref, MAX(updated_at) FROM updates GROUP BY consignment_ref\n"
        "            )\n"
        "            GROUP BY consignment_ref\n",
        "            GROUP BY consignment_ref, updated_at\n",
    ),
    (
        "44",
        "the mart reads the source directly, so a fix made in staging does not reach it",
        "from {{ ref('stg_lines') }} as l\n",
        "from (\n    select carrier, invoice_no, cast(line_no as integer) as line_no, consignment_ref, ref_key, charge,"
        " currency, cast(cast(replace(amount, ',', '') as decimal(12, 2)) * 100 as bigint) as billed_minor\n"
        "    from {{ source('acme', 'lines') }}\n) as l\n",
    ),
    (
        "44",
        "an amount with a third decimal place is rounded by the cast instead of refused",
        "        " + AMOUNT_CHECK,
        "        when true\n",
    ),
    (
        "44",
        "the amount is checked after its commas are removed, so 4,35 becomes 43500 pence",
        "        " + AMOUNT_CHECK,
        "        " + STRIPPED_CHECK,
    ),
    (
        "44",
        "nulls last is left out, so where NULLs go first under desc an update with no time is the latest",
        "partition by consignment_ref order by updated_at desc nulls last, update_no desc nulls last\n",
        "partition by consignment_ref order by updated_at desc, update_no desc\n",
    ),
    (
        "44",
        "the lines are joined to the shipments with an inner join, so the unmatched lines vanish from the mart",
        "left join {{ ref('shipments') }} as s\n",
        "join {{ ref('shipments') }} as s\n",
    ),
    (
        "44",
        "a weight exactly on a tier's bound is priced in the tier above",
        "    and s.weight_kg > t.over_kg\n    and (s.weight_kg <= t.up_to_kg or t.up_to_kg is null)\n",
        "    and s.weight_kg >= t.over_kg\n    and (s.weight_kg < t.up_to_kg or t.up_to_kg is null)\n",
    ),
    (
        "44",
        "the last tier, which has no upper bound, never matches",
        "    and (s.weight_kg <= t.up_to_kg or t.up_to_kg is null)\n",
        "    and s.weight_kg <= t.up_to_kg\n",
    ),
    (
        "44",
        "the difference is taken as agreed minus billed",
        "    l.billed_minor - t.price_minor as difference_minor\n",
        "    t.price_minor - l.billed_minor as difference_minor\n",
    ),
    (
        "44",
        "a line in euros is priced against a card in pounds",
        "    and l.currency = t.currency\n",
        "",
    ),
    (
        "44",
        "the earliest update of each consignment is kept instead of the latest",
        "partition by consignment_ref order by updated_at desc nulls last, update_no desc nulls last\n",
        "partition by consignment_ref order by updated_at asc, update_no asc\n",
    ),
    (
        "44",
        "the largest of each column is kept with group by and max(), not the latest update",
        "select consignment_ref, customer, weight_kg, delivered_on\n"
        "from (\n"
        "    select\n"
        "        *,\n"
        "        row_number() over (\n"
        "            partition by consignment_ref order by updated_at desc nulls last, update_no desc nulls last\n"
        "        ) as n\n"
        "    from {{ ref('stg_shipment_updates') }}\n"
        ")\n"
        "where n = 1\n",
        "select consignment_ref, max(customer) as customer, max(weight_kg) as weight_kg,"
        " max(delivered_on) as delivered_on\n"
        "from {{ ref('stg_shipment_updates') }}\n"
        "group by consignment_ref\n",
    ),
    (
        "46",
        "the relationship test points at the lines' own key instead of the shipments', so unmatched lines pass",
        """"arguments": {"to": "ref('shipments')", "field": "consignment_ref"},""",
        """"arguments": {"to": "ref('stg_lines')", "field": "ref_key"},""",
    ),
    (
        "46",
        "the key's tests are on the reference as typed, so lines that match once normalised are reported",
        '                "name": "ref_key",\n',
        '                "name": "consignment_ref",\n',
    ),
    (
        "46",
        "the key has no not_null test, so the line with no key passes the relationship test unseen",
        '                    {"not_null": {"config": {"severity": "warn"}}},\n',
        "",
    ),
    (
        "46",
        "the relationship test is an error, so one unmatched line stops the mart",
        """                            "config": {"severity": "warn"},\n""",
        """                            "config": {"severity": "error"},\n""",
    ),
    (
        "46",
        "the line's key has no unique test, so a line sent twice reaches the mart",
        '{"name": "line_key", "data_tests": ["unique", "not_null"]}',
        '{"name": "line_key", "data_tests": ["not_null"]}',
    ),
    (
        "46",
        "the shipments have no unique test, so a consignment with two rows reaches the join",
        '{"name": "consignment_ref", "data_type": "varchar", "data_tests": ["unique", "not_null"]}',
        '{"name": "consignment_ref", "data_type": "varchar", "data_tests": ["not_null"]}',
    ),
    (
        "46",
        "the contract is not enforced, so a weight stored as text is built",
        '"config": {"contract": {"enforced": True}},',
        '"config": {"contract": {"enforced": False}},',
    ),
    (
        "46",
        "a folder is put into the sources' SQL with its apostrophe as it is, so the text ends early",
        """    folder = data.as_posix().replace("'", "''")  # SQL text in single quotes: each apostrophe doubled\n""",
        "    folder = data.as_posix()\n",
    ),
    (
        "46",
        "the carrier is left out of the line's key, so two carriers' INV-7001 line 1 stop the whole month's mart",
        LINE_KEY_46,
        "    to_json(nullif(trim(invoice_no), '')) || '/' || cast(cast(line_no as integer) as varchar) as line_key,\n",
    ),
    (
        "46",
        "the line's key is built from the line number as text, so a line sent again as ' 1' slips past unique",
        LINE_KEY_46,
        "    to_json(nullif(trim(carrier), '')) || '/' || to_json(nullif(trim(invoice_no), '')) || '/' || line_no"
        " as line_key,\n",
    ),
    (
        "46",
        "the key's parts are joined with a bare '/', so Acme/North's INV-1 and Acme's North/INV-1 share one",
        LINE_KEY_46,
        "    nullif(trim(carrier), '') || '/' || nullif(trim(invoice_no), '') || '/'"
        " || cast(cast(line_no as integer) as varchar) as line_key,\n",
    ),
    (
        "46",
        "a part of only spaces is kept as empty text, so a line with no invoice number gets a key and passes not_null",
        LINE_KEY_46,
        "    to_json(trim(carrier)) || '/' || to_json(trim(invoice_no)) || '/'"
        " || cast(cast(line_no as integer) as varchar) as line_key,\n",
    ),
    (
        "46",
        "the amount is checked after its commas are removed, so 4,35 becomes 43500 pence",
        "        " + AMOUNT_CHECK,
        "        " + STRIPPED_CHECK,
    ),
    (
        "48",
        "the latest update is the last row met, which relies on the order Spark does not keep",
        LATEST_48,
        '    return updates.groupBy("consignment_ref").agg(\n'
        '        *(F.last(column).alias(column) for column in ("customer", "weight_kg", "delivered_on"))\n'
        "    )\n",
    ),
    (
        "48",
        "the largest of each column is kept with groupBy and F.max, not the latest update",
        LATEST_48,
        '    return updates.groupBy("consignment_ref").agg(\n'
        '        *(F.max(column).alias(column) for column in ("customer", "weight_kg", "delivered_on"))\n'
        "    )\n",
    ),
    (
        "48",
        "the rows are collected without an order, so they come back in the order the partitions finish",
        'frame.orderBy("carrier", "invoice_no", "line_no").collect()',
        "frame.collect()",
    ),
    (
        "48",
        "the rows are ordered without the carrier, so two carriers' lines of one invoice number come back in any order",
        'frame.orderBy("carrier", "invoice_no", "line_no").collect()',
        'frame.orderBy("invoice_no", "line_no").collect()',
    ),
    (
        "48",
        "the lines are joined to the shipments with an inner join, so the unmatched lines vanish",
        'F.col("line.ref_key") == F.col("shipment.consignment_ref"), "left")',
        'F.col("line.ref_key") == F.col("shipment.consignment_ref"), "inner")',
    ),
    (
        "48",
        "a weight exactly on a tier's bound also matches the tier above",
        '(F.col("shipment.weight_kg") > F.col("tier.over_kg"))',
        '(F.col("shipment.weight_kg") >= F.col("tier.over_kg"))',
    ),
    (
        "48",
        "the amount is checked after its commas are removed, so 4,35 becomes 43500 cents",
        '.when(F.col("amount").rlike(AMOUNT),',
        '.when(exact.rlike("^-?[0-9]+([.][0-9]{1,2})?$"),',
    ),
    (
        "50",
        "the offset is committed before the event is stored, so a crash after the commit loses the event",
        """        if store_event(con, read_event(value), message):
            stored += 1
        else:
            repeated += 1
        consumer.commit(message=message, asynchronous=False)
""",
        """        consumer.commit(message=message, asynchronous=False)
        if store_event(con, read_event(value), message):
            stored += 1
        else:
            repeated += 1
""",
    ),
    (
        "50",
        "the table has no primary key, so a repeated event is stored twice",
        "            event_id TEXT PRIMARY KEY,\n",
        "            event_id TEXT NOT NULL,\n",
    ),
    (
        "50",
        "a repeat replaces the first row (INSERT OR REPLACE), so the row no longer says which message brought it first",
        "        INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?)\n        ON CONFLICT (event_id) DO NOTHING\n",
        "        INSERT OR REPLACE INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?)\n",
    ),
    (
        "50",
        "the row is never committed to the database, so a crash loses an event whose offset is committed",
        "    con.commit()\n    return cursor.rowcount == 1\n",
        "    return cursor.rowcount == 1\n",
    ),
    (
        "50",
        "a message's error is not checked",
        "        if message.error() is not None:\n",
        "        if False:\n",
    ),
    (
        "52",
        "events are grouped by the time they reached us",
        "        grouped.setdefault(period(event.event_time), []).append(event.event_id)\n",
        "        grouped.setdefault(period(event.received_time), []).append(event.event_id)\n",
    ),
    (
        "52",
        "the month is taken in UTC, so 00:40 on 1 October in summer time is September's",
        '    return moment.astimezone(UK).strftime("%Y-%m")\n',
        '    return moment.astimezone(UTC).strftime("%Y-%m")\n',
    ),
    (
        "52",
        "a month starts and ends at midnight UTC, an hour late in British Summer Time",
        "    return (\n        datetime(start.year, start.month, 1, tzinfo=UK).astimezone(UTC),\n"
        "        datetime(after.year, after.month, 1, tzinfo=UK).astimezone(UTC),\n    )\n",
        "    return (\n        datetime(start.year, start.month, 1, tzinfo=UTC),\n"
        "        datetime(after.year, after.month, 1, tzinfo=UTC),\n    )\n",
    ),
    (
        "52",
        "a time with no offset is read in this computer's time zone instead of refused",
        "    if moment.tzinfo is None or moment.utcoffset() is None:\n",
        "    if False:\n",
    ),
    (
        "52",
        "a month's events are listed by the time they reached us",
        "    for event in sorted(events, key=lambda event: (event.event_time, event.event_id)):\n",
        "    for event in sorted(events, key=lambda event: (event.received_time, event.event_id)):\n",
    ),
    (
        "52",
        "events at the same moment are left in the order given",
        "    for event in sorted(events, key=lambda event: (event.event_time, event.event_id)):\n",
        "    for event in sorted(events, key=lambda event: event.event_time):\n",
    ),
    (
        "54",
        "the watermark is the newest event time seen, so October closes as soon as a November event arrives",
        "    mark = watermark(now, contract)\n",
        "    mark = max((e.event_time for e in events if e.received_time <= now), default=now)\n",
    ),
    (
        "54",
        "the lateness limit is written in the code, so a new contract version changes nothing",
        "    return now - timedelta(hours=contract.max_delay_hours)\n",
        "    return now - timedelta(hours=72)\n",
    ),
    (
        "54",
        "a month whose end is exactly at the watermark is kept open",
        "        if end > mark:\n",
        "        if end >= mark:\n",
    ),
    (
        "54",
        "events not received yet are counted",
        "        if event.received_time > now:\n            continue\n",
        "",
    ),
    (
        "54",
        "an event is late if it arrives after its month ends, not after the month closes",
        "        if event.received_time <= end + limit:\n",
        "        if event.received_time <= end:\n",
    ),
    (
        "54",
        "a late event is added to its closed month",
        "        if event.received_time <= end + limit:\n",
        "        if True:\n",
    ),
    (
        "56",
        "a late event is dropped",
        "        if not new:\n            continue\n",
        "        continue\n",
    ),
    (
        "56",
        "the corrected month's earlier version is replaced, so the report finance saw is gone",
        "    return [*reports, *added]\n",
        "    return [*(r for r in reports if r.month not in {a.month for a in added}), *added]\n",
    ),
    (
        "56",
        "a late event already in the report is counted again",
        "            if event.event_id not in before.event_ids and event.event_id not in new:\n",
        "            if event.event_id not in new:\n",
    ),
    (
        "56",
        "the correction does not say what changed",
        "for k in KINDS if counts[k] != before.counts[k]\n",
        "for k in ()\n",
    ),
    (
        "56",
        "latest keeps the last version it reads, whatever its number",
        "        if report.month not in newest or report.version > newest[report.month].version:\n",
        "        if True:\n",
    ),
    (
        "56",
        "a late event for a month never reported is accepted",
        "        if month not in current:\n",
        "        if False:\n",
    ),
    (
        "58",
        "a departure is matched to the first arrival of the day, so two visits become one",
        """    moves = events.filter(pl.col("kind").is_in(["arrived", "departed"]))
    place, order = ["consignment_ref", "postcode"], ["event_time", "event_id"]
    paired = moves.with_columns(
        next_kind=pl.col("kind").shift(-1).over(place, order_by=order),
        next_time=pl.col("event_time").shift(-1).over(place, order_by=order),
    )
    return (
        paired.filter(pl.col("kind") == "arrived")
        .select(
            "consignment_ref",
            "postcode",
            arrived=pl.col("event_time"),
            departed=pl.when(pl.col("next_kind") == "departed").then(pl.col("next_time")),
        )
""",
        """    place = ["consignment_ref", "postcode"]
    return (
        events.group_by(place)
        .agg(
            arrived=pl.col("event_time").filter(pl.col("kind") == "arrived").min(),
            departed=pl.col("event_time").filter(pl.col("kind") == "departed").max(),
        )
        .filter(pl.col("arrived").is_not_null())
""",
    ),
    (
        "58",
        "a departure at another address ends a visit",
        '    place, order = ["consignment_ref", "postcode"], ["event_time", "event_id"]\n',
        '    place, order = ["consignment_ref"], ["event_time", "event_id"]\n',
    ),
    (
        "58",
        "the events are paired in the order they are read, not by event time",
        '    place, order = ["consignment_ref", "postcode"], ["event_time", "event_id"]\n',
        '    place, order = ["consignment_ref", "postcode"], ["event_id"]\n',
    ),
    (
        "58",
        "a line waiting for its departure is called not backed while its month is still open",
        "            if end > watermark:\n",
        "            if False:\n",
    ),
    (
        "58",
        "the free time is subtracted once per line, not once per visit",
        "            chargeable = sum(max(0, wait - terms.free_minutes_per_visit) for wait in minutes)\n",
        "            chargeable = max(0, sum(minutes) - terms.free_minutes_per_visit)\n",
    ),
    (
        "58",
        "a line is backed only when the chargeable minutes are more than the billed ones",
        '            status = "backed" if chargeable >= billed else "not backed"\n',
        '            status = "backed" if chargeable > billed else "not backed"\n',
    ),
    (
        "58",
        "a line in another currency is checked as if it were in pounds",
        '        if line["currency"] != terms.currency:\n',
        "        if False:\n",
    ),
    (
        "50",
        "the commit does not wait until Kafka has recorded it (asynchronous=True)",
        "        consumer.commit(message=message, asynchronous=False)\n",
        "        consumer.commit(message=message, asynchronous=True)  # type: ignore[arg-type]\n",
    ),
    (
        "54",
        "the closed months are left in the order their events came",
        "        closed={month: month_of(found) for month, found in sorted(on_time.items())},\n",
        "        closed={month: month_of(found) for month, found in on_time.items()},\n",
    ),
    (
        "56",
        "the new version's event ids are not sorted",
        "                event_ids=tuple(sorted([*before.event_ids, *new])),\n",
        "                event_ids=(*before.event_ids, *new),\n",
    ),
    (
        "56",
        "the reason lists late events by id, not in the order they arrived",
        "        for event in sorted(events, key=lambda event: (event.received_time, event.event_id)):\n",
        "        for event in sorted(events, key=lambda event: event.event_id):\n",
    ),
    (
        "58",
        "the billed minutes are worked out with floats",
        '        billed = Decimal(line["amount"]) * 60 / terms.per_hour\n',
        '        billed = Decimal(float(line["amount"]) * 60 / float(terms.per_hour))\n',
    ),
    (
        "58",
        "the amount is divided by the hourly price before it is multiplied by 60, so 70.10 gives 70.0999...",
        '        billed = Decimal(line["amount"]) * 60 / terms.per_hour\n',
        '        billed = Decimal(line["amount"]) / terms.per_hour * 60\n',
    ),
    (
        "60",
        "the shipment's lineage is dropped in the join",
        "        *[pl.col(name) for name in LINEAGE_COLUMNS],\n",
        "        *[pl.col(name) for name in LINEAGE_COLUMNS[:3]],\n",
    ),
    (
        "60",
        "the rule version comes from the first rule loaded, not the rule of this run",
        '        pl.lit(rule.version).alias("rule_version"),\n',
        '        pl.lit(load_rule().version).alias("rule_version"),\n',
    ),
    (
        "60",
        "rows are numbered from 0",
        "        pl.int_range(1, frame.height + 1, dtype=pl.Int64)",
        "        pl.int_range(0, frame.height, dtype=pl.Int64)",
    ),
    (
        "60",
        "a line that was not priced is traced to another line of the same invoice",
        '    found = priced_lines.filter((pl.col("invoice_no") == invoice_no) & (pl.col("line_no") == line_no))\n'
        "    if found.height == 0:\n",
        '    found = priced_lines.filter(pl.col("invoice_no") == invoice_no)\n    if found.height == 0:\n',
    ),
    (
        "60",
        "a line priced twice is traced as if it were once",
        "    if found.height > 1:\n",
        "    if False:\n",
    ),
    (
        "62",
        "completeness looks at the first column only",
        'any(not row.get(column, "").strip() for column in check.columns)',
        'not row.get(check.columns[0], "").strip()',
    ),
    (
        "62",
        "validity strips the spaces around a value, so GBP with a space passes",
        'row.get(check.columns[0], "") not in check.allowed]',
        'row.get(check.columns[0], "").strip() not in check.allowed]',
    ),
    (
        "62",
        "a check passes on an empty load",
        '        return result(False, [], "no rows: a check on an empty load proves nothing")\n',
        '        return result(True, [], "passed")\n',
    ),
    (
        "62",
        "a failed stop check is reported as a warning",
        '    if any(result.severity == "stop" for result in failed):\n',
        "    if False:\n",
    ),
    (
        "62",
        "a share of exactly one in a hundred passes",
        "        passed = Decimal(len(found)) / len(rows) < check.max_missing_share\n",
        "        passed = Decimal(len(found)) / len(rows) <= check.max_missing_share\n",
    ),
    (
        "62",
        "a value of only spaces counts as present",
        'any(not row.get(column, "").strip() for column in check.columns)',
        'any(not row.get(column, "") for column in check.columns)',
    ),
    (
        "62",
        "values are compared without their case",
        'row.get(check.columns[0], "") not in check.allowed]',
        'row.get(check.columns[0], "").upper() not in [a.upper() for a in check.allowed]]',
    ),
    (
        "62",
        "only the second row of a repeated key is listed",
        "        found = [n for n, key in keys.items() if seen[key] > 1]\n",
        "        found = [n for n, key in keys.items() if list(keys.values())[: n - 1].count(key)]\n",
    ),
    (
        "62",
        "a value that is not an amount is let through",
        "if minor is None or not low <= minor <= high]",
        "if minor is not None and not low <= minor <= high]",
    ),
    (
        "64",
        "a source that sends nothing raises no alert",
        "            found.append(\n"
        '                Alert(source=source.id, owner=source.owner, kind="missing", '
        'message=f"{source.id} has sent no load")\n'
        "            )\n",
        "",
    ),
    (
        "64",
        "the newest load is the last one logged",
        "    return max(own, key=lambda arrival: arrival.landed_at, default=None)\n",
        "    return own[-1] if own else None\n",
    ),
    (
        "64",
        "the rows of every load are added together",
        "        if latest.rows < source.min_rows:\n",
        "        if sum(a.rows for a in arrivals if a.source == source.id) < source.min_rows:\n",
    ),
    (
        "64",
        "a load exactly at the limit is called late",
        "        if hours > source.fresh_within_hours:\n",
        "        if hours >= source.fresh_within_hours:\n",
    ),
    (
        "64",
        "another source's loads are counted",
        "    own = [arrival for arrival in arrivals if arrival.source == source]\n",
        "    own = list(arrivals)\n",
    ),
    (
        "66",
        "the AI step reads the newest load instead of the newest passed load",
        "    passed = [admission for admission in admissions if admission.passed]\n",
        "    passed = list(admissions)\n",
    ),
    (
        "66",
        "a load that only warns is stopped",
        '        passed=report.outcome != "stop",\n',
        '        passed=report.outcome == "pass",\n',
    ),
    (
        "66",
        "the newest is found by the order of the records",
        "    return max(passed, key=lambda admission: admission.landed_at).load\n",
        "    return passed[-1].load\n",
    ),
    (
        "66",
        "no passed load is handed over as an empty input",
        '        raise LookupError("no load has passed the gate")\n',
        '        return ""\n',
    ),
    (
        "70",
        "the month ties out on the sum of its differences",
        "    return bool(controls) and all(control.ties for control in controls)\n",
        "    return sum((c.header_minus_lines or 0) + (c.unexplained_minor or 0) for c in controls) == 0\n",
    ),
    (
        "70",
        "every line is counted as pounds",
        "        key = (line.carrier, line.invoice_no, line.currency)\n",
        '        key = (line.carrier, line.invoice_no, "GBP")\n',
    ),
    (
        "70",
        "a missing header is compared as zero",
        "        header_minus_lines = None if lines_minor is None or header_minor is None else header_minor"
        " - lines_minor\n",
        "        header_minus_lines = (header_minor or 0) - (lines_minor or 0)\n",
    ),
    (
        "70",
        "only the invoices in the lines are checked",
        "        keys.add(key)\n        header_totals[key]",
        "        header_totals[key]",
    ),
    (
        "70",
        "a deduction is counted as paid",
        '        if row.kind == "paid":\n',
        "        if True:\n",
    ),
    (
        "70",
        "a header above its lines is called less",
        "{'more' if gap > 0 else 'less'}",
        "{'less' if gap > 0 else 'more'}",
    ),
    (
        "70",
        "a control ties when the header equals the lines, whatever was paid",
        "                and unexplained == 0\n",
        "",
    ),
    (
        "70",
        "a payment with no header and no lines is described as both",
        "    if control.lines_minor is None and control.header_minor is None:\n",
        "    if False:\n",
    ),
    (
        "70",
        "money held back with no reason ties",
        "                and all(deduction.reason.strip() for deduction in deductions),\n",
        "",
    ),
    (
        "70",
        "a reason of only spaces counts as a reason",
        "all(deduction.reason.strip() for deduction in deductions)",
        "all(deduction.reason for deduction in deductions)",
    ),
    (
        "72",
        "a line that was not priced is also counted as unmatched",
        "            groups[group_of(line)].append(entry)\n",
        '            groups[group_of(line)].append(entry)\n            if line.finding != "priced":\n       '
        '         groups["unmatched"].append(entry)\n',
    ),
    (
        "72",
        "overcharges and undercharges are swapped",
        "    if line.billed_minor > line.agreed_minor:\n",
        "    if line.billed_minor < line.agreed_minor:\n",
    ),
    (
        "72",
        "a report ties whatever its control total",
        "                ties=control is not None and billed == control,\n",
        "                ties=True,\n",
    ),
    (
        "72",
        "a report with no control total ties",
        "                ties=control is not None and billed == control,\n",
        "                ties=control is None or billed == control,\n",
    ),
    (
        "72",
        "an empty group is left out of the report",
        "            for name, members in groups.items()\n        ]\n",
        "            for name, members in groups.items()\n            if members\n        ]\n",
    ),
    (
        "72",
        "a line waiting for evidence is reported as unmatched",
        '    if line.finding == "waiting for evidence":\n        return "waiting for evidence"\n',
        '    if line.finding == "waiting for evidence":\n        return "unmatched"\n',
    ),
    (
        "72",
        "lines of another currency go in the same report",
        "            if (line.carrier, line.month, line.currency) != key:\n",
        "            if (line.carrier, line.month) != key[:2]:\n",
    ),
    (
        "72",
        "the row in the explanation is counted from 0",
        'f"row {line.line_row} of',
        'f"row {line.line_row - 1} of',
    ),
    (
        "72",
        "an undercharge is written with a minus sign",
        "{money(abs(gap), line.currency)} {side}",
        "{money(gap, line.currency)} {side}",
    ),
    (
        "74",
        "an unkeyed hash, which anyone can reverse by hashing known names",
        'hmac.new(key, normalised.encode("utf-8"), hashlib.sha256).hexdigest()',
        'hashlib.sha256(normalised.encode("utf-8")).hexdigest()',
    ),
    (
        "74",
        "a name is left in a note when only one word of it is written",
        '    patterns += [(rf"\\b{re.escape(word)}\\b", placeholder) for words, placeholder in named for'
        " word in words]\n",
        "",
    ),
    (
        "74",
        "names are matched with their case",
        '"|".join(f"({pattern})" for pattern, _ in patterns), re.IGNORECASE)',
        '"|".join(f"({pattern})" for pattern, _ in patterns))',
    ),
    (
        "74",
        "a name is hashed as written",
        '    normalised = " ".join(name.split()).casefold()\n',
        '    normalised = name if name.strip() else ""\n',
    ),
    (
        "74",
        "the recipient is left in the note",
        "            note=redact(note.note, [note.driver, note.recipient], key),\n",
        "            note=redact(note.note, [note.driver], key),\n",
    ),
    (
        "74",
        "a name is matched inside another word",
        'patterns += [(rf"\\b{re.escape(word)}\\b", placeholder)',
        "patterns += [(re.escape(word), placeholder)",
    ),
    (
        "74",
        "phone numbers are left in the note",
        "    patterns = [(PHONE.pattern, PHONE_PLACEHOLDER)]\n",
        "    patterns: list[tuple[str, str]] = []\n",
    ),
    (
        "74",
        "a first name is matched before a full name another person shares",
        '    patterns += [(rf"\\b{re.escape(word)}\\b", placeholder) for words, placeholder in named for'
        " word in words]\n",
        '    patterns[1:1] = [(rf"\\b{re.escape(word)}\\b", placeholder) for words, placeholder in named for'
        " word in words]\n",
    ),
    (
        "74",
        "a placeholder already written is read again as a name",
        "patterns[(match.lastindex or 1) - 1][1], text)",
        "patterns[(match.lastindex or 1) - 1][1], PHONE.sub(PHONE_PLACEHOLDER, text))",
    ),
    (
        "74",
        "a mobile number written with hyphens is left in the note",
        "[0-9]{3}\\)?[ \\t\\r\\n-]*[0-9]{3}[ \\t\\r\\n-]*[0-9]{3}(?![0-9])",
        "[0-9]{3}\\)?\\s?[0-9]{3}\\s?[0-9]{3}(?![0-9])",
    ),
    (
        "74",
        "a mobile number broken over two lines is left in the note",
        "[0-9]{3}\\)?[ \\t\\r\\n-]*[0-9]{3}[ \\t\\r\\n-]*[0-9]{3}(?![0-9])",
        "[0-9]{3}\\)?[ \\t-]*[0-9]{3}[ \\t-]*[0-9]{3}(?![0-9])",
    ),
    (
        "76",
        "a month is counted as 30 days",
        "    month_index = start.month - 1 + months\n",
        "    from datetime import timedelta\n\n    return start + timedelta(days=30 * months)\n   "
        " month_index = start.month - 1 + months\n",
    ),
    (
        "76",
        "a row is kept on the day its keeping ends",
        "rule.keep_months) <= today:",
        "rule.keep_months) < today:",
    ),
    (
        "76",
        "deletion that changes a reported total: events deleted instead of anonymised",
        '            if rule.then == "anonymise":\n',
        "            if False:\n",
    ),
    (
        "76",
        "a table with no rule is kept for ever",
        '            raise ValueError(f"no retention rule for {table}")\n',
        "            continue\n",
    ),
    (
        "76",
        "a person is found by name only, so a pseudonym in a redacted note is missed",
        " or alias in value:",
        ":",
    ),
    (
        "76",
        "a name is compared as written",
        'if " ".join(value.split()).casefold() == name or',
        "if value == person or",
    ),
    (
        "76",
        "the tables given are changed",
        "                kept[table].append({**row, **{field: None for field in rule.personal_fields}})\n",
        "                row.update({field: None for field in rule.personal_fields})\n               "
        " kept[table].append(row)\n",
    ),
    (
        "76",
        "every field is searched, not only the personal ones",
        "not refers(row, rule.personal_fields)",
        "not refers(row, list(row))",
    ),
    (
        "76",
        "the last day of a shorter month is not used",
        "min(start.day, calendar.monthrange(year, month)[1])",
        "start.day",
    ),
    (
        "70",
        "a header with no lines ties when it is paid",
        "                ties=header_minus_lines == 0\n",
        "                ties=header_minus_lines in (0, None)\n",
    ),
    (
        "72",
        "a refused line is reported as unmatched",
        '    if line.finding == "refused":\n        return "refused"\n',
        '    if line.finding == "refused":\n        return "unmatched"\n',
    ),
    (
        "74",
        "a phone number is found inside a longer run of digits",
        'r"(?<![0-9+])(?:',
        'r"(?:',
    ),
    (
        "76",
        "a name is found inside another person's name",
        'if " ".join(value.split()).casefold() == name or',
        'if name in " ".join(value.split()).casefold() or',
    ),
    (
        "76",
        "the rows due are not in the order of the schedule",
        "    for rule in schedule:\n        for row in tables.get(rule.table, []):\n",
        "    for rule in sorted(schedule, key=lambda rule: rule.table):\n"
        "        for row in tables.get(rule.table, []):\n",
    ),
    (
        "76",
        "erasing keeps a table with no rule as it is",
        "    if missing:\n",
        "    if False:\n",
    ),
    (
        "80",
        "a criterion with no owner is accepted",
        "        if not criterion.owner.strip():\n",
        "        if not criterion.owner:\n",
    ),
    (
        "80",
        "a gate above zero is accepted",
        '        elif kind == "gate" and target != 0:\n',
        '        elif kind == "gate" and target > 1:\n',
    ),
    (
        "80",
        "a share to reach of 0 is accepted",
        'comparison == "at least" and not 0 < target <= 1:',
        'comparison == "at least" and not 0 <= target <= 1:',
    ),
    (
        "80",
        "a metric agreed twice is not named",
        '            problems.append(f"{metric}: agreed more than once")\n            continue\n',
        "            continue\n",
    ),
    (
        "80",
        "a missing metric is not named",
        '    problems.extend(f"{metric}: not agreed" for metric in METRICS if metric not in seen)\n',
        "",
    ),
    (
        "80",
        "a number not measured counts as met",
        '            outcome: Literal["met", "missed", "not measured"] = "not measured"\n',
        '            outcome: Literal["met", "missed", "not measured"] = "met"\n',
    ),
    (
        "80",
        "a number exactly at its target is missed",
        'value >= criterion.target if comparison == "at least" else value <= criterion.target',
        'value > criterion.target if comparison == "at least" else value < criterion.target',
    ),
    (
        "80",
        "the sign-off believes numbers that meet unfit criteria",
        "    if not problems and not unmet:\n",
        "    if not unmet:\n",
    ),
    (
        "81",
        "a file is known by its name, so a re-sent copy lands again",
        "    if sha in landing.blobs:\n        return None\n",
        "    if any(entry.name == path.name for entry in landing.entries):\n        return None\n",
    ),
    (
        "81",
        "every version of a file is numbered 1",
        "    version = 1 + sum(entry.name == path.name for entry in landing.entries)\n",
        "    version = 1\n",
    ),
    (
        "81",
        "a carrier's new layout is loaded under the old contract",
        "    version = max(in_force, key=lambda candidate: candidate.agreed_from)\n",
        "    version = min(in_force, key=lambda candidate: candidate.agreed_from)\n",
    ),
    (
        "81",
        "the version is picked by the header, so a new layout is read before it is agreed",
        "    in_force = [version for version in contract.versions if version.agreed_from <= landed_at]\n",
        "    in_force = [version for version in contract.versions if set(version.columns) == set(header)]"
        " or [version for version in contract.versions if version.agreed_from <= landed_at]\n",
    ),
    (
        "81",
        "a version agreed from the very moment the file lands is not in force yet",
        "if version.agreed_from <= landed_at]",
        "if version.agreed_from < landed_at]",
    ),
    (
        "81",
        "a field of only spaces counts as present",
        '        if not row.get(field, "").strip():\n',
        '        if not row.get(field, ""):\n',
    ),
    (
        "81",
        "a currency is stripped of its spaces before it is checked",
        '    if row["currency"] not in CURRENCIES:\n',
        '    if row["currency"].strip() not in CURRENCIES:\n',
    ),
    (
        "81",
        "a line number of 0 is accepted",
        "row[field].isdigit() and int(row[field]) >= 1",
        "row[field].isdigit() and int(row[field]) >= 0",
    ),
    (
        "81",
        "the key is compared as written, so line 01 is not a copy of line 1",
        '    key = (row["invoice_no"], str(int(row["line_no"])))\n    if key in accepted:\n',
        '    key = (row["invoice_no"], row["line_no"])\n    if key in accepted:\n',
    ),
    (
        "81",
        "the offset is committed before the event is stored",
        "        if store.add(Event.model_validate_json(record.value)):\n            stored += 1\n"
        "        consumer.commit(record.offset + 1)\n",
        "        consumer.commit(record.offset + 1)\n"
        "        if store.add(Event.model_validate_json(record.value)):\n            stored += 1\n",
    ),
    (
        "81",
        "the offset of the record itself is committed, so a restart reads it again",
        "        consumer.commit(record.offset + 1)\n",
        "        consumer.commit(record.offset)\n",
    ),
    (
        "81",
        "every event read is counted as new",
        "        if store.add(Event.model_validate_json(record.value)):\n            stored += 1\n",
        "        store.add(Event.model_validate_json(record.value))\n        stored += 1\n",
    ),
    (
        "82",
        "an extracted line is trusted without the contract's checks",
        '    return check_rows(rows, file, contract.carrier, f"{contract.source} v{version.version}")\n',
        "    from common import Line, Load, to_money\n\n"
        "    lines = [\n"
        "        Line(carrier=contract.carrier, invoice_no=r['invoice_no'], line_no=int(r['line_no']),\n"
        "             invoice_date=r['invoice_date'], consignment_ref=r['consignment_ref'], charge=r['charge'],\n"
        "             quantity=int(r['quantity']), amount=to_money(r['amount'], 'EUR'), note='', file=file,\n"
        '             row=n, contract=f"{contract.source} v{version.version}")\n'
        "        for n, r in enumerate(rows, start=1) if AMOUNT.fullmatch(r['amount'])\n"
        "    ]\n"
        '    return Load(file=file, contract=f"{contract.source} v{version.version}", read=len(rows), lines=lines,'
        " quarantined=[])\n",
    ),
    (
        "82",
        "a reply that stopped early is loaded",
        '    if message.stop_reason != "end_turn":\n',
        '    if message.stop_reason not in ("end_turn", "max_tokens"):\n',
    ),
    (
        "82",
        "the lines that look right are loaded when one is not on the invoice",
        "    problems = grounding_problems(invoice, text)\n    if problems:\n",
        "    problems = grounding_problems(invoice, text)\n    if problems and len(problems) == len(invoice.lines):\n",
    ),
    (
        "82",
        "the lines are not added up against the total",
        "        if added != printed:\n",
        "        if False:\n",
    ),
    (
        "82",
        "the invoice number is not looked for",
        '    if invoice.invoice_no != header_value(text, "Invoice"):\n',
        "    if False:\n",
    ),
    (
        "82",
        "the service is not mapped to the auditor's charge",
        '            "charge": version.charges.get(line.service, line.service.strip().lower()),\n',
        '            "charge": line.service,\n',
    ),
    (
        "83",
        "the first update in the file is kept, not the latest",
        '    newest = keyed.filter(pl.col("moment") == pl.col("moment").max().over("key"))\n',
        '    newest = keyed.filter(pl.col("moment") == pl.col("moment").first().over("key"))\n',
    ),
    (
        "83",
        "times are compared as text",
        '        moment=pl.col("updated_at").str.to_datetime(time_zone="UTC"),\n',
        '        moment=pl.col("updated_at"),\n',
    ),
    (
        "83",
        "a tie is settled by the order of the file",
        "        if group.height > 1:\n",
        "        if False:\n",
    ),
    (
        "83",
        "a join that multiplies a detention charge",
        "    if counts.height:\n",
        "    if False:\n",
    ),
    (
        "83",
        "references are compared as written, not normalised",
        '            "key": [normalise_ref(line.consignment_ref) for line in lines],\n',
        '            "key": [line.consignment_ref for line in lines],\n',
    ),
    (
        "83",
        "a line that matches nothing is dropped",
        "            unmatched.append(line)\n",
        "            pass\n",
    ),
    (
        "84",
        "the actual weight is priced, not the chargeable one",
        "    chargeable = max(shipment.actual_kg, volumetric)\n",
        "    chargeable = shipment.actual_kg\n",
    ),
    (
        "84",
        "the fuel surcharge is worked out on what was billed",
        "        exact = Decimal(delivery.minor) * percent / 100\n",
        "        exact = Decimal(line.amount.minor) * percent / 100\n",
    ),
    (
        "84",
        "every card rounds half up",
        "        agreed = Money(minor=round_minor(exact, card.rounding), currency=currency)\n",
        '        agreed = Money(minor=round_minor(exact, "half up"), currency=currency)\n',
    ),
    (
        "84",
        "detention is agreed for every minute billed, not the minutes proved",
        "        charged = min(beyond, line.quantity * 60)\n",
        "        charged = line.quantity * 60\n",
    ),
    (
        "84",
        "free minutes are taken once, not per visit",
        "        beyond = sum(max(0, wait - free) for wait in waits)\n",
        "        beyond = max(0, sum(waits) - free)\n",
    ),
    (
        "84",
        "detention is agreed beyond the hours billed",
        "        charged = min(beyond, line.quantity * 60)\n",
        "        charged = beyond\n",
    ),
    (
        "84",
        "a wait with no departure is disputed while the month is still open",
        "            if end > watermark:\n",
        "            if False:\n",
    ),
    (
        "84",
        "an unagreed fee approved because it matches last month's bill",
        "        status: Status\n        difference = None\n",
        "        status: Status\n        difference = None\n"
        "        if any(paid.carrier == line.carrier and paid.charge == line.charge for paid in history):\n"
        "            agreed = line.amount\n",
    ),
    (
        "84",
        "an unmatched line is left out of the findings",
        "    for line in joined.unmatched:\n",
        "    for line in []:\n",
    ),
    (
        "85",
        "a report built from a load that failed its gate",
        "    reported = [finding for finding in findings if finding.line.file in passed]\n",
        "    reported = list(findings)\n",
    ),
    (
        "85",
        "the control total counts the loads that failed the gate",
        "        if load.file not in passed:\n            continue\n",
        "",
    ),
    (
        "85",
        "a load that only warns is held back",
        '            stopped = stopped or check.severity == "stop"\n',
        "            stopped = True\n",
    ),
    (
        "85",
        "a share of exactly the limit stops the load",
        "            elif Decimal(len(load.quarantined)) / load.read > limit:\n",
        "            elif Decimal(len(load.quarantined)) / load.read >= limit:\n",
    ),
    (
        "85",
        "a load with no rows read passes the share check",
        "            if load.read == 0:\n",
        "            if load.read < 0:\n",
    ),
    (
        "85",
        "a line in two groups",
        "            members = [finding for finding in by_key[key] if finding.status == status]\n",
        '            members = [f for f in by_key[key] if f.status == status or (status == "agreed" and f.agreed)]\n',
    ),
    (
        "85",
        "unexplained pence are always zero",
        "                unexplained=Money(minor=control.minor - explained, currency=currency),\n",
        "                unexplained=Money(minor=0, currency=currency),\n",
    ),
    (
        "85",
        "a load with no record from the gate is reported",
        "        if load.file not in gate:\n",
        "        if False:\n",
    ),
    (
        "86",
        "a draft that names a driver",
        '        problems.append("the draft names a person in the register")\n',
        "        pass\n",
    ),
    (
        "86",
        "the note is sent to the model as written",
        '                "note": redact(f.line.note, names, key),\n',
        '                "note": f.line.note,\n',
    ),
    (
        "86",
        "the lines' files are sent to the model too",
        '                "note": redact(f.line.note, names, key),\n',
        '                "note": redact(f.line.note, names, key),\n                "file": f.line.file,\n',
    ),
    (
        "86",
        "every line of the carrier is sent, not only the overcharged ones",
        '    lines = [f for f in findings if f.line.carrier == carrier and f.status == "overcharged"]\n',
        "    lines = [f for f in findings if f.line.carrier == carrier and f.difference]\n",
    ),
    (
        "86",
        "a line and its difference anywhere in the draft count as given",
        "        if not any(found_label.search(row) and found_difference.search(row) for row in rows):\n",
        "        if not (found_label.search(text) and found_difference.search(text)):\n",
    ),
    (
        "86",
        "a draft is sent without a person's approval",
        "    if approval is None or not approval.by.strip():\n",
        "    if approval is not None and not approval.by.strip():\n",
    ),
    (
        "86",
        "an approval of any text sends this one",
        "    if approval.sha256 != draft.sha256:\n",
        "    if False:\n",
    ),
    (
        "86",
        "a draft with problems is sent once approved",
        "    if draft.problems:\n",
        "    if draft.problems and approval is None:\n",
    ),
    (
        "87",
        "a golden case whose expected overcharge is computed by the code under test",
        "                expected_status=case.expected_status,\n"
        "                expected_difference_minor=case.expected_difference_minor,\n",
        "                expected_status=finding.status,\n"
        "                expected_difference_minor=finding.difference.minor if finding.difference else 0,\n",
    ),
    (
        "87",
        "a found overcharge counts as exact whatever its amount",
        "    exact = [r for r in found if r.found_difference_minor == r.expected_difference_minor]\n",
        "    exact = found\n",
    ),
    (
        "87",
        "a line waiting for evidence counts as found",
        '    found = [r for r in expected_over if r.found_status == "overcharged"]\n',
        '    found = [r for r in expected_over if r.found_status != "agreed"]\n',
    ),
    (
        "87",
        "an over and an under in two sections cancel",
        "sum(abs(section.unexplained.minor) for section in report.sections)",
        "abs(sum(section.unexplained.minor for section in report.sections))",
    ),
    (
        "87",
        "names sent to a model are not counted",
        "            personal += mentions(text, [person.name for person in people]) + len(LONG_NUMBER.findall(text))\n",
        "            personal += len(LONG_NUMBER.findall(text))\n",
    ),
    (
        "87",
        "nothing sent counts as nothing found",
        "    personal = None\n",
        "    personal = 0\n",
    ),
    (
        "87",
        "the note leaves out the cases the auditor got wrong",
        "    for record in wrong:\n",
        "    for record in []:\n",
    ),
    (
        "81",
        "a header that names a column twice is read, keeping only one of the two",
        '    if repeated:\n        raise ValueError(f"{contract.source}: the header repeats',
        '    if False:\n        raise ValueError(f"{contract.source}: the header repeats',
    ),
    (
        "81",
        "a record with the wrong number of cells is checked as if it had the header's",
        '    if "cells" in row:\n',
        "    if False:\n",
    ),
    (
        "82",
        "a line is grounded by its reference and amount only, so a swapped service or quantity loads",
        "        places = [place for place, row in enumerate(rows, start=1) if exact.fullmatch(row)]\n",
        "        written = as_in_text(line.amount)\n"
        "        places = [p for p, row in enumerate(rows, start=1)"
        " if line.consignment_ref in row and written in row.split()]\n",
    ),
    (
        "82",
        "the lines are added up against the reply's own total",
        "    printed = printed_total(text)\n",
        '    printed = Decimal(invoice.total.replace(",", "")) if AMOUNT.fullmatch(invoice.total) else None\n',
    ),
    (
        "82",
        "the invoice date is looked for anywhere in the text, not on the header",
        '    if invoice.invoice_date != header_value(text, "Invoice date:"):\n',
        "    if invoice.invoice_date not in text:\n",
    ),
    (
        "82",
        "the currency is looked for in brackets anywhere in the text, not in the column headings",
        "    if invoice.currency != printed_currency(text):\n",
        '    if f"({invoice.currency})" not in text:\n',
    ),
    (
        "82",
        "the invoice number is looked for anywhere in the text, not on the header",
        '    if invoice.invoice_no != header_value(text, "Invoice"):\n',
        "    if invoice.invoice_no not in text:\n",
    ),
    (
        "82",
        "the printed total is taken from the reply whenever it is an amount",
        "    printed = printed_total(text)\n",
        "    printed = Decimal(invoice.total.replace(',', ''))"
        " if AMOUNT.fullmatch(invoice.total) else printed_total(text)\n",
    ),
    (
        "84",
        "an event's reference is compared as written, so detention is never backed",
        "if normalise_ref(event.consignment_ref) == ref and event.postcode == postcode",
        "if event.consignment_ref == ref and event.postcode == postcode",
    ),
    (
        "85",
        "two loads with the same file name are both counted",
        '        if repeated:\n            raise ValueError(f"{repeated[0]} {what}")\n',
        "",
    ),
    (
        "86",
        "the evidence is sent to the model as written",
        '                "evidence": [redact(step, names, key) for step in f.evidence],\n',
        '                "evidence": f.evidence,\n',
    ),
    (
        "86",
        "the charge is sent to the model as written",
        '                "charge": redact(f.line.charge, names, key),\n',
        '                "charge": f.line.charge,\n',
    ),
    (
        "86",
        "line 1 is found inside line 10",
        "        if not any(found_label.search(row) and found_difference.search(row) for row in rows):\n",
        "        if not any(label in row and found_difference.search(row) for row in rows):\n",
    ),
    (
        "87",
        "the request's body is scanned as escaped JSON, so a number written with a tab is missed",
        "        body = json.loads(request.content)\n",
        '        texts.append(request.content.decode("utf-8"))\n        body = {}\n',
    ),
    (
        "84",
        "a line in another currency than its card is priced, and the whole audit stops",
        "        if line.amount.currency != card.currency:\n            reason",
        "        if False:\n            reason",
    ),
    (
        "85",
        "the refused group is left out of the report",
        '"waiting for evidence", "refused")',
        '"waiting for evidence")',
    ),
    (
        "82",
        "a header value is read from anywhere in the text, below the table too",
        '        if row.lstrip().startswith("ACM-"):\n            return None\n',
        "",
    ),
    (
        "82",
        "a reply line that is only part of a longer row counts as that row",
        "exact.fullmatch(row)",
        "exact.search(row)",
    ),
    (
        "82",
        "a line's number is not checked against its place in the table",
        "        elif line.line_no not in places:\n",
        "        elif False:\n",
    ),
    (
        "84",
        "one line the card cannot price stops the whole audit",
        "        except ValueError as problem:\n",
        "        except ArithmeticError as problem:\n",
    ),
    (
        "84",
        "an unmatched line in another currency than its card is called unmatched, not refused",
        "        if card is not None and line.amount.currency != card.currency:\n",
        "        if False:\n",
    ),
    (
        "85",
        "a line counted twice ties when another of the same amount is left out",
        '            raise ValueError(f"{file} row {row} has more than one finding")\n',
        "            pass\n",
    ),
    (
        "85",
        "a line left out is not named",
        '            raise ValueError(f"{file} row {row} has no finding")\n',
        "            pass\n",
    ),
    (
        "85",
        "a finding for a row that is not an accepted line is reported",
        '            raise ValueError(f"{finding.line.file} row {finding.line.row} is not an accepted line")\n',
        "            pass\n",
    ),
    (
        "85",
        "a finding from a file in no load is dropped without a word",
        '            raise ValueError(f"{finding.line.file} row {finding.line.row} is in no load")\n',
        "            pass\n",
    ),
    (
        "85",
        "quarantined rows are left out of the report",
        "        quarantined=[row for load in loads if load.file in passed for row in load.quarantined],\n",
        "        quarantined=[],\n",
    ),
    (
        "86",
        "the invoice number is sent to the model as written",
        '                "invoice_no": redact(f.line.invoice_no, names, key),\n',
        '                "invoice_no": f.line.invoice_no,\n',
    ),
    (
        "86",
        "the total is found as a loose substring",
        "    if not re.search(rf\"(?<![\\w.,]){re.escape(sent['total'])}(?!\\w)\", text):\n",
        '    if sent["total"].lstrip("£€") not in text:\n',
    ),
    (
        "87",
        "a golden case judged wrong that no number counts leaves the auditor ready",
        '    if wrong and lines[0] == "Ready to hand over":\n        lines = ["Not ready to hand over"]\n',
        "",
    ),
    (
        "87",
        "long numbers are found only by step 7.3's pattern",
        "len(LONG_NUMBER.findall(text))",
        "len(PHONE.findall(text))",
    ),
    (
        "87",
        "the system prompt is not scanned",
        '        texts += strings_in(body.get("system", ""))\n',
        "",
    ),
    (
        "87",
        "only Acme Haulage's dispute is drafted and scanned",
        '    for carrier in sorted({f.line.carrier for f in findings if f.status == "overcharged"}):\n',
        '    for carrier in ["Acme Haulage"]:\n',
    ),
    (
        "82",
        "two rows whose amounts cancel can both be left out of the reply",
        "        if count == 0:\n",
        "        if False:\n",
    ),
    (
        "82",
        "the first of two totals after the table is taken",
        "    if len(totals) != 1:\n",
        "    if not totals:\n",
    ),
    (
        "82",
        "a printed total that is not an amount, such as sNaN, is read as one",
        "    if not TEXT_AMOUNT.fullmatch(written):\n        return None\n"
        '    amount = Decimal(written.replace(".", "").replace(",", "."))\n'
        "    return amount if amount.is_finite() else None\n",
        '    return Decimal(written.replace(".", "").replace(",", "."))\n',
    ),
    (
        "82",
        "the header runs on to the first ACM- row, so a footer date counts when references have no prefix",
        '        if row.split()[:1] == ["Consignment"]:\n            return None\n',
        '        if row.lstrip().startswith("ACM-"):\n            return None\n',
    ),
    (
        "82",
        "the text invoice is sent to the model unredacted",
        "    text = redact(text, people, key)\n",
        "",
    ),
    (
        "82",
        "rows are built in the reply's order, so a row's lineage can be another row's",
        "        for line in sorted(invoice.lines, key=lambda line: line.line_no)\n",
        "        for line in invoice.lines\n",
    ),
    (
        "86",
        "a draft asking for another amount passes because the total is named elsewhere",
        '    if not any(found == [sent["total"]] for found in amounts):\n',
        '    if sent["total"] not in text:\n',
    ),
    (
        "87",
        "a number sent as a JSON number is not read",
        "        return [str(value)]\n",
        "        return []\n",
    ),
    (
        "87",
        "a number broken over two lines or written with full stops is not counted",
        "[ \\t\\r\\n\\-().]",
        "[ \\t\\-()]",
    ),
    (
        "82",
        "a line outside the table with a bad amount is let through and shifts the rows' lineage",
        "        else:\n            # Whatever its amount",
        "        elif False:\n            # Whatever its amount",
    ),
]


@pytest.mark.parametrize(("step", "bug", "old", "new"), PLANTED, ids=[f"{step}: {bug}" for step, bug, _, _ in PLANTED])
def test_the_steps_tests_catch_the_planted_bug(step, bug, old, new, tmp_path):
    if step in NEEDS_JAVA and java_problem() is not None:
        pytest.skip(f"step {step} runs PySpark: {java_problem()}")
    copy = tmp_path / step
    shutil.copytree(EXERCISES / step / "solution", copy, ignore=shutil.ignore_patterns("__pycache__", ".*"))
    source = (copy / "main.py").read_text(encoding="utf-8")
    assert source.count(old) == 1, f"the text to replace is not in the solution once: {old!r}"
    (copy / "main.py").write_text(source.replace(old, new), encoding="utf-8")
    result = subprocess.run(
        # -x: the first failing test is enough, and the dbt and PySpark steps take seconds per test.
        [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"],
        cwd=copy,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 1, f"{step}: the tests pass with the bug '{bug}':\n{result.stdout[-2000:]}"
