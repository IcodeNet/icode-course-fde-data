"""Step 0.1: what does each of the customer's data sources promise, and does the data keep the promise?

acme-logistics, an invented freight company, pays carriers to move its customers' goods. Each month the carriers send
invoices, and the finance team has to say which charges match the rates both sides agreed. Before any of that, the
engineer writes down what each source of data promises: a data contract. This step reads the contracts written so far,
says what each one is missing, and checks one promise, the key, on a sample of rows. Run it with `python main.py`.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

# The kinds of value a field can hold. A ref is an identifier that joins one source to another, such as a consignment
# reference. Money and weight need a unit to mean anything: 412.50 is not a price until you know it is pounds.
FieldKind = Literal["text", "ref", "date", "timestamp", "money", "weight", "count"]
# The currencies the course uses, as ISO 4217 codes (the three-letter codes banks use), and the weight units, as
# symbols of the International System of Units (SI): kg for kilograms and t for tonnes (1,000 kg). Codes and symbols
# are exact: "gbp", "KG" and "tonnes" are not.
CURRENCIES = {"GBP", "EUR"}
WEIGHT_UNITS = {"kg", "t"}


class Field(BaseModel):
    """One field of a source, by name and kind. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    kind: FieldKind
    # For money, the currency; for a weight, the unit. None for every other kind.
    unit: str | None = None


class Contract(BaseModel):
    """What one source of data promises, as the engineer and the source's owner write it down. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    # Who sends the data, and how.
    source: str
    # The person at the source who answers for the data and agrees any change to the contract.
    owner: str | None = None
    # The contract's version, such as v1. A change to the fields or the key is a new version.
    version: str | None = None
    # The fields that, together, identify one row: no two rows share them.
    key: list[str] = []
    fields: list[Field] = []
    # The latest a row may arrive, in hours after the event it records. A row later than that is late.
    max_delay_hours: int | None = None


# The contracts written so far, after the first meeting with each source. Every name, number and source is invented.
CONTRACTS = [
    Contract(
        id="haulage-invoices",
        source="Acme Haulage, a carrier: one invoice file a month, as CSV",
        owner="Accounts lead, Acme Haulage",
        version="v1",
        key=["invoice_no", "line_no"],
        fields=[
            Field(name="invoice_no", kind="text"),
            Field(name="line_no", kind="count"),
            Field(name="consignment_ref", kind="ref"),
            Field(name="amount", kind="money", unit="GBP"),
            Field(name="weight", kind="weight", unit="kg"),
        ],
        max_delay_hours=72,
    ),
    Contract(
        id="northern-invoices",
        source="Acme Northern Freight, a carrier: invoice files as CSV, sent when each invoice is raised",
        version="v1",
        key=["invoice_no", "line_no"],
        fields=[
            Field(name="invoice_no", kind="text"),
            Field(name="line_no", kind="count"),
            Field(name="consignment_ref", kind="ref"),
            Field(name="amount", kind="money"),
            Field(name="weight", kind="weight", unit="tonnes"),
        ],
        max_delay_hours=72,
    ),
    Contract(
        id="delivery-events",
        # Telematics: the devices in acme-logistics' vans and drivers' handsets that report where they are and what
        # happens.
        source="acme-logistics telematics: an event from the driver's handset at each arrival, departure and signature",
        owner="Fleet systems lead, acme-logistics",
        key=["event_id"],
        fields=[
            Field(name="consignment_ref", kind="ref"),
            Field(name="kind", kind="text"),
            Field(name="event_time", kind="timestamp"),
        ],
    ),
    Contract(
        id="shipments",
        source="acme-logistics transport management system: a nightly export of every shipment, as CSV",
        owner="Head of Operations, acme-logistics",
        version="v2",
        key=["consignment_ref"],
        fields=[
            Field(name="consignment_ref", kind="ref"),
            Field(name="customer", kind="text"),
            Field(name="weight_kg", kind="weight", unit="kg"),
            Field(name="delivered_on", kind="date"),
        ],
        max_delay_hours=24,
    ),
]

# Six rows from a draft of Acme Haulage's October file, before the file was sent and sent again, as text, the way a
# CSV reader gives them. Invented.
SAMPLE = [
    {"invoice_no": "INV-7001", "line_no": "1", "consignment_ref": "ACM-104231", "amount": "412.50", "weight": "820"},
    {"invoice_no": "INV-7001", "line_no": "2", "consignment_ref": "ACM-104231", "amount": "37.13", "weight": "820"},
    {"invoice_no": "INV-7002", "line_no": "1", "consignment_ref": "ACM-104233", "amount": "1204.50", "weight": "2400"},
    {"invoice_no": "INV-7002", "line_no": "2", "consignment_ref": "ACM-104233", "amount": "90.00", "weight": "2400"},
    {"invoice_no": "INV-7002", "line_no": " 1", "consignment_ref": "ACM-104233", "amount": "1204.50", "weight": "2400"},
    {"invoice_no": "INV-7003", "line_no": "", "consignment_ref": "ACM-104235", "amount": "515.00", "weight": "640"},
]


def contract_problems(contract: Contract) -> list[str]:
    """What stops `contract` from being a promise a test can check, one line per problem, in this order.

    - No owner, or only spaces: "<id>: no owner. Name who at the source answers for the data."
    - No version, or only spaces: "<id>: no version. Give the contract a version, such as v1, so that a change shows."
    - No key: "<id>: no key. Name the fields that identify one row."
    - Each key field that is not one of the fields, in the key's order: "<id>: the key field <name> is not a field."
    - Each money field, in the fields' order, whose unit is not in CURRENCIES: "<id>: the money field <name> has no
      known currency. Give GBP or EUR."
    - Each weight field, in the fields' order, whose unit is not in WEIGHT_UNITS: "<id>: the weight field <name> has
      no known unit. Give kg or t."
    - No lateness limit, or one below 1 hour: "<id>: no lateness limit. Say how many hours after the event a row may
      arrive."

    The money and weight lines come in the order of the fields, mixed: a weight field before a money field is
    reported first. An empty list means the contract is ready.
    """
    problems: list[str] = []
    name = contract.id
    if not (contract.owner or "").strip():
        problems.append(f"{name}: no owner. Name who at the source answers for the data.")
    if not (contract.version or "").strip():
        problems.append(f"{name}: no version. Give the contract a version, such as v1, so that a change shows.")
    if not contract.key:
        problems.append(f"{name}: no key. Name the fields that identify one row.")
    field_names = {field.name for field in contract.fields}
    for key_field in contract.key:
        if key_field not in field_names:
            problems.append(f"{name}: the key field {key_field} is not a field.")
    for field in contract.fields:
        if field.kind == "money" and field.unit not in CURRENCIES:
            problems.append(f"{name}: the money field {field.name} has no known currency. Give GBP or EUR.")
        elif field.kind == "weight" and field.unit not in WEIGHT_UNITS:
            problems.append(f"{name}: the weight field {field.name} has no known unit. Give kg or t.")
    if contract.max_delay_hours is None or contract.max_delay_hours < 1:
        problems.append(f"{name}: no lateness limit. Say how many hours after the event a row may arrive.")
    return problems


def key_problems(rows: list[dict[str, str]], key: list[str]) -> list[str]:
    """Where `rows` break the promise that `key` identifies one row, one line per problem.

    Rows are numbered from 1, the way a person counts the rows of a file below its header. Key values are compared
    after removing spaces at each end, because " 1" and "1" are the same line number to a person.

    - First, for each row in order, each key field that is missing or only spaces, in the key's order:
      "row <n>: no <field>."
    - Then, for each key that more than one complete row shares, in the order of its first row: "rows <n>, <m>: the
      key (<value>, <value>) is not unique." with every row that shares it, and the key's values as stripped. A row
      with a key field missing is left out of this check.
    """
    problems: list[str] = []
    rows_by_key: dict[tuple[str, ...], list[int]] = {}
    for number, row in enumerate(rows, start=1):
        values = tuple((row.get(field) or "").strip() for field in key)
        missing = [field for field, value in zip(key, values, strict=True) if not value]
        problems.extend(f"row {number}: no {field}." for field in missing)
        if not missing:
            rows_by_key.setdefault(values, []).append(number)
    for values, numbers in rows_by_key.items():
        if len(numbers) > 1:
            listed = ", ".join(str(number) for number in numbers)
            problems.append(f"rows {listed}: the key ({', '.join(values)}) is not unique.")
    return problems


if __name__ == "__main__":
    for contract in CONTRACTS:
        print(f"{contract.id}: {contract.source}")
        for line in contract_problems(contract) or [f"{contract.id}: ready to check against the data."]:
            print(f"    {line}")
    print("\nSix rows from a draft of Acme Haulage's October file, against the key its contract promises:")
    for line in key_problems(SAMPLE, CONTRACTS[0].key) or ["the key holds on these rows."]:
        print(f"    {line}")
