"""Step 6.1: every number the pipeline produces carries where it came from, and can be traced back in one call.

Finance sees a £100.00 overcharge on INV-7002 line 1 and asks where it came from. This step adds lineage to every
row as it is read (the file, the row in that file and the contract version it was read under), keeps the lineage of
both sides through the join to the shipments, stamps each priced line with the version of the rule that priced it,
and answers "where did this number come from?" for any line. Every file is invented. Run it with `python main.py`.
"""

import json
import re
from decimal import Decimal
from pathlib import Path

import polars as pl
from pydantic import BaseModel

HERE = Path(__file__).parent
LINES_FILE, SHIPMENTS_FILE = "acme-haulage-2026-10.csv", "shipments.csv"
# The contract versions the two files are read under: step 0.1's haulage-invoices v1 and shipments v2.
LINES_CONTRACT, SHIPMENTS_CONTRACT = "haulage-invoices v1", "shipments v2"
# The lineage columns of both sides, which every priced line keeps.
LINEAGE_COLUMNS = [f"{side}_{part}" for side in ("line", "shipment") for part in ("file", "row", "contract")]
# As in step 3.2: the separators removed, and acme-logistics' references, ACM and six digits.
SEPARATORS = re.compile(r"[\s\-/.]")
REFERENCE = re.compile(r"(?:ACM)?([0-9]{6})")
# As in step 2.1: an optional minus, digits with commas between thousands or none, and up to two decimal places.
AMOUNT = re.compile(r"-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?")


class Tier(BaseModel):
    """A weight tier of the rate card: over `over_kg`, up to and including `up_to_kg` (None: no upper bound)."""

    over_kg: int
    up_to_kg: int | None
    price: Decimal


class Rule(BaseModel):
    """The pricing rule: the rate card's weight tiers, with the card's version as the rule's version. Given."""

    version: str
    currency: str
    tiers: list[Tier]


class Lineage(BaseModel):
    """Where one priced line's difference came from."""

    invoice_no: str
    line_no: int
    difference_minor: int
    line_file: str
    line_row: int
    line_contract: str
    shipment_file: str
    shipment_row: int
    shipment_contract: str
    rule_version: str


def normalise_ref(written: str) -> str | None:
    """A consignment reference as acme-logistics writes it, or None, as step 3.2 writes it. Given."""
    match = REFERENCE.fullmatch(SEPARATORS.sub("", written.upper()))
    return f"ACM-{match.group(1)}" if match else None


def to_minor(amount: str) -> int:
    """An amount written as text, as whole pence, read exactly, as step 2.1 reads it. Given."""
    if not AMOUNT.fullmatch(amount):
        raise ValueError(f"{amount!r} is not an amount with at most two decimal places")
    return int(Decimal(amount.replace(",", "")) * 100)


def load_rule(path: Path = HERE / "rate_card.json") -> Rule:
    """Step 2.5's October rate card, as the pricing rule. Given."""
    return Rule.model_validate(json.loads(path.read_text(encoding="utf-8")))


def tier_price(rule: Rule, kg: int) -> int:
    """The price, in pence, of the tier a chargeable weight falls in, as step 2.4 finds it. Given."""
    for tier in rule.tiers:
        if kg > tier.over_kg and (tier.up_to_kg is None or kg <= tier.up_to_kg):
            return int(tier.price * 100)
    raise ValueError(f"no tier for {kg} kg")


def with_lineage(frame: pl.DataFrame, side: str, file: str, contract: str) -> pl.DataFrame:
    """`frame` with three columns added, named for `side` ("line" or "shipment") so that both sides keep theirs in a
    join: `<side>_file` (the file's name), `<side>_row` (the row's place in the file: 1 for the first row after the
    header) and `<side>_contract` (the contract version the file was read under)."""
    return frame.with_columns(
        pl.lit(file).alias(f"{side}_file"),
        pl.int_range(1, frame.height + 1, dtype=pl.Int64).alias(f"{side}_row"),
        pl.lit(contract).alias(f"{side}_contract"),
    )


def load_lines(path: Path = HERE / LINES_FILE) -> pl.DataFrame:
    """The invoice lines as text, with their lineage, then `line_no`, `minor` (exact pence) and `ref_key`. The
    lineage is added first, while each row is still in its place in the file. Given."""
    frame = pl.read_csv(path, infer_schema=False, null_values=[""])
    return with_lineage(frame, "line", path.name, LINES_CONTRACT).with_columns(
        pl.col("line_no").cast(pl.Int64),
        minor=pl.col("amount").map_elements(to_minor, return_dtype=pl.Int64),
        ref_key=pl.col("consignment_ref").map_elements(normalise_ref, return_dtype=pl.String),
    )


def load_shipments(path: Path = HERE / SHIPMENTS_FILE) -> pl.DataFrame:
    """acme-logistics' shipments, one row per consignment, with their lineage. Given."""
    frame = pl.read_csv(path, infer_schema=False, null_values=[""])
    return with_lineage(frame, "shipment", path.name, SHIPMENTS_CONTRACT).with_columns(
        pl.col("weight_kg").cast(pl.Int64)
    )


def priced(lines: pl.DataFrame, shipments: pl.DataFrame, rule: Rule) -> pl.DataFrame:
    """The delivery lines in the rule's currency that match a shipment, priced by the rule, in the lines' order.

    Columns: `invoice_no`, `line_no`, `billed_minor` (the line's pence), `agreed_minor` (`tier_price` for the
    shipment's weight), the line's three lineage columns and the shipment's three (`LINEAGE_COLUMNS`),
    `rule_version` (the version of `rule`), and `difference_minor` (billed minus agreed).
    """
    deliveries = lines.filter((pl.col("charge") == "delivery") & (pl.col("currency") == rule.currency))
    joined = deliveries.join(
        shipments, left_on="ref_key", right_on="consignment_ref", how="inner", maintain_order="left"
    )
    return joined.select(
        pl.col("invoice_no"),
        pl.col("line_no"),
        pl.col("minor").alias("billed_minor"),
        pl.col("weight_kg").map_elements(lambda kg: tier_price(rule, kg), return_dtype=pl.Int64).alias("agreed_minor"),
        *[pl.col(name) for name in LINEAGE_COLUMNS],
        pl.lit(rule.version).alias("rule_version"),
    ).with_columns(difference_minor=pl.col("billed_minor") - pl.col("agreed_minor"))


def trace(priced_lines: pl.DataFrame, invoice_no: str, line_no: int) -> Lineage:
    """Where the priced line `invoice_no` / `line_no` came from. A line that is not in `priced_lines` raises
    LookupError: "<invoice_no> line <line_no> was not priced". Each line is expected once, as Module 3 leaves them; a
    line priced twice raises LookupError: "<invoice_no> line <line_no> was priced <n> times"."""
    found = priced_lines.filter((pl.col("invoice_no") == invoice_no) & (pl.col("line_no") == line_no))
    if found.height == 0:
        raise LookupError(f"{invoice_no} line {line_no} was not priced")
    if found.height > 1:
        raise LookupError(f"{invoice_no} line {line_no} was priced {found.height} times")
    return Lineage.model_validate(found.row(0, named=True))


if __name__ == "__main__":
    rule = load_rule()
    result = priced(load_lines(), load_shipments(), rule)
    print(result.select("invoice_no", "line_no", "difference_minor", "line_row", "shipment_row", "rule_version"))
    lineage = trace(result, "INV-7002", 1)
    print(
        f"INV-7002 line 1 differs by {lineage.difference_minor} pence: row {lineage.line_row} of "
        f"{lineage.line_file} ({lineage.line_contract}), row {lineage.shipment_row} of {lineage.shipment_file} "
        f"({lineage.shipment_contract}), priced by rate card {lineage.rule_version}."
    )
