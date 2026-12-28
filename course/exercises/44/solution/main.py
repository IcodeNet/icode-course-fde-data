"""Step 4.3: the same tables as a dbt project on DuckDB: staging models per source, then a mart, in `ref` order.

A customer's data team keeps its SQL in dbt: one file per table (a model), each a SELECT, built in the order the
models name each other with `ref`. Staging models read the sources and type each column once; the mart reads only
staging models, so a fix made in staging reaches every table after it. This step writes three models: the lines typed
(as step 4.1 does), the shipments built from their updates (as step 4.2 does), and the lines priced by the rate card's
weight tiers and matched to their shipments. dbt runs here as its own program, on this computer, with no network and
no profile in your home folder. Every file is invented. Run it with `python main.py`.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb

HERE = Path(__file__).parent
# The three sources, each a CSV file beside main.py: step 4.1's lines, step 4.2's shipment updates, and the weight
# tiers of Acme Haulage's October rate card (steps 2.4 and 2.5), one row per tier.
SOURCES = ("lines", "shipment_updates", "rate_tiers")
# The dbt command that `npm run setup` installs, in the same folder as this Python.
DBT = Path(sys.executable).with_name("dbt.exe" if sys.platform == "win32" else "dbt")

# Given staging models. Each reads one source, every column as text (the source's `external_location` below), and
# casts each column that is not text on purpose, as Module 1 does.
STG_SHIPMENT_UPDATES = """
select
    consignment_ref,
    cast(update_no as integer) as update_no,
    cast(updated_at as timestamptz) as updated_at,
    status,
    customer,
    cast(weight_kg as integer) as weight_kg,
    cast(delivered_on as date) as delivered_on
from {{ source('acme', 'shipment_updates') }}
"""

# A tier covers weights over `over_kg` and up to and including `up_to_kg`; the last tier has no upper bound (NULL).
STG_RATE_TIERS = """
select
    currency,
    cast(over_kg as integer) as over_kg,
    cast(up_to_kg as integer) as up_to_kg,
    cast(cast(price as decimal(12, 2)) * 100 as bigint) as price_minor
from {{ source('acme', 'rate_tiers') }}
"""


def stg_lines_sql() -> str:
    """The staging model of the invoice lines, read from the source `lines` with `source()`: one row per line, with
    `line_no` as a whole number and the amount as exact pence in `billed_minor`.

    Read the amount as step 2.1 does. First check the text as the carrier wrote it against step 2.1's rule: an
    optional minus, digits with a comma only between groups of three (`1,204.50`) or no commas at all (`1204.50`),
    and at most two decimal places. Only an amount that matches has its commas removed and is cast. Check before you
    remove the commas: `4,35` (a decimal comma, four euros thirty-five) would otherwise become 43500 pence, and
    `1,04.50` would become 10450. A cast to `decimal(12, 2)` alone would also round `41.255` to 4126 pence without a
    word. Refuse every amount that does not match with DuckDB's `error('...')`, which stops the build with the
    message, and name the amount in the message.

    Columns: carrier, invoice_no, line_no, consignment_ref, ref_key, charge, currency, billed_minor.
    """
    return """
select
    carrier,
    invoice_no,
    cast(line_no as integer) as line_no,
    consignment_ref,
    ref_key,
    charge,
    currency,
    case
        when amount is null then null
        when regexp_full_match(amount, '-?([0-9]{1,3}(,[0-9]{3})+|[0-9]+)([.][0-9]{1,2})?')
            then cast(cast(replace(amount, ',', '') as decimal(12, 2)) * 100 as bigint)
        else error('the amount ' || amount || ' is not an amount step 2.1 can read')
    end as billed_minor
from {{ source('acme', 'lines') }}
"""


def shipments_sql() -> str:
    """The model `shipments`: the latest update of each consignment, read from the staging model
    `stg_shipment_updates` with `ref()`, by step 4.2's written rule (the latest `updated_at`, then the higher
    `update_no`), with `nulls last` written out, so an update with no time is never the latest on any database.
    The latest update is kept whole, never the largest value of each column.

    Columns: consignment_ref, customer, weight_kg, delivered_on.
    """
    return """
select consignment_ref, customer, weight_kg, delivered_on
from (
    select
        *,
        row_number() over (
            partition by consignment_ref order by updated_at desc nulls last, update_no desc nulls last
        ) as n
    from {{ ref('stg_shipment_updates') }}
)
where n = 1
"""


def priced_lines_sql() -> str:
    """The mart `priced_lines`: every line of `stg_lines`, matched or not, with its shipment's weight and, for a
    delivery line in the rate card's currency, the price of its weight tier. Read only from models, with `ref()`.

    Columns: carrier, invoice_no, line_no, consignment_ref, charge, currency, billed_minor, matched (true when a
    shipment has the line's `ref_key`), weight_kg, agreed_minor and difference_minor (billed minus agreed). A line
    with no shipment has NULL in all three of weight_kg, agreed_minor and difference_minor. A matched line for
    another charge or in another currency keeps its shipment's weight_kg, and only agreed_minor and difference_minor
    are NULL.
    """
    return """
select
    l.carrier,
    l.invoice_no,
    l.line_no,
    l.consignment_ref,
    l.charge,
    l.currency,
    l.billed_minor,
    s.consignment_ref is not null as matched,
    s.weight_kg,
    t.price_minor as agreed_minor,
    l.billed_minor - t.price_minor as difference_minor
from {{ ref('stg_lines') }} as l
left join {{ ref('shipments') }} as s
    on l.ref_key = s.consignment_ref
left join {{ ref('stg_rate_tiers') }} as t
    on l.charge = 'delivery'
    and l.currency = t.currency
    and s.weight_kg > t.over_kg
    and (s.weight_kg <= t.up_to_kg or t.up_to_kg is null)
"""


def models() -> dict[str, str]:
    """Every model of the project, by name: the given staging models and the three you write. Given."""
    return {
        "stg_lines": stg_lines_sql(),
        "stg_shipment_updates": STG_SHIPMENT_UPDATES,
        "stg_rate_tiers": STG_RATE_TIERS,
        "shipments": shipments_sql(),
        "priced_lines": priced_lines_sql(),
    }


def sources_yml(data: Path) -> str:
    """The project's sources: each CSV file in `data`, read by DuckDB with every column as text. dbt-duckdb reads a
    source from its `external_location`, with `{name}` replaced by the table's name. YAML accepts JSON, so it is
    written as JSON. Given."""
    # The folder goes into SQL text in single quotes, so each apostrophe in it is doubled, as SQL writes one.
    folder = data.as_posix().replace("'", "''")
    location = f"read_csv('{folder}/{{name}}.csv', all_varchar = true)"
    sources = [{"name": "acme", "meta": {"external_location": location}, "tables": [{"name": n} for n in SOURCES]}]
    return json.dumps({"version": 2, "sources": sources}, indent=2)


@dataclass(frozen=True)
class Build:
    """What one `dbt build` did: the folder it ran in, whether every model was built, and what dbt printed."""

    folder: Path
    ok: bool
    output: str


def environment(folder: Path) -> dict[str, str]:
    """What dbt is told through its environment: where the DuckDB file goes, and to send no usage statistics. Given."""
    return {"ACME_DUCKDB_PATH": str(folder / "acme.duckdb"), "DO_NOT_TRACK": "1"}


def build(folder: Path, project: dict[str, str] | None = None, data: Path = HERE) -> Build:
    """Write the dbt project into `folder` (dbt_project.yml, the sources and one .sql file per model), then run
    `dbt build` there as its own program. The tables go into `folder/acme.duckdb`. Given.

    `project` is the models to write (all of `models()` by default), and `data` the folder of the source files. dbt
    reads its profile from this step's folder (--profiles-dir), never from your home folder, and sends nothing.
    """
    (folder / "models").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "dbt_project.yml", folder / "dbt_project.yml")
    (folder / "models" / "sources.yml").write_text(sources_yml(data), encoding="utf-8")
    for name, sql in (models() if project is None else project).items():
        (folder / "models" / f"{name}.sql").write_text(sql, encoding="utf-8")
    command = [str(DBT), "build", "--project-dir", str(folder), "--profiles-dir", str(HERE)]
    result = subprocess.run(
        command, cwd=folder, capture_output=True, text=True, env={**os.environ, **environment(folder)}, check=False
    )
    return Build(folder=folder, ok=result.returncode == 0, output=result.stdout + result.stderr)


def query(folder: Path, sql: str) -> list[tuple[Any, ...]]:
    """Run `sql` on the tables dbt built in `folder`, read only, and return the rows. Given."""
    with duckdb.connect(str(folder / "acme.duckdb"), read_only=True) as con:
        return con.execute(sql).fetchall()


def run_order(folder: Path) -> list[str]:
    """The models in the order dbt built them, from the run results it wrote in `folder/target`. Given."""
    results = json.loads((folder / "target" / "run_results.json").read_text(encoding="utf-8"))["results"]
    return [result["unique_id"].split(".")[-1] for result in results if result["unique_id"].startswith("model.")]


def depends_on(folder: Path, model: str) -> list[str]:
    """What a model reads, from the project's manifest: `model.<project>.<name>` for each `ref` and
    `source.<project>.<source>.<table>` for each `source`. Given."""
    manifest = json.loads((folder / "target" / "manifest.json").read_text(encoding="utf-8"))
    nodes: list[str] = manifest["nodes"][f"model.acme_freight.{model}"]["depends_on"]["nodes"]
    return sorted(nodes)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        done = build(folder)
        print(done.output[-1500:])
        if done.ok:
            print("Built, in this order:", ", ".join(run_order(folder)))
            print("priced_lines reads:", ", ".join(depends_on(folder, "priced_lines")))
            rows = query(
                folder,
                "select invoice_no, line_no, charge, currency, billed_minor, matched, weight_kg, agreed_minor,"
                " difference_minor from priced_lines order by invoice_no, line_no",
            )
            for invoice_no, line_no, charge, currency, billed, matched, weight, agreed, difference in rows:
                found = f"{weight} kg" if matched else "no shipment"
                price = "" if agreed is None else f"agreed {agreed}, difference {difference}"
                print(f"    {invoice_no} line {line_no} {charge:15} {billed:>7} {currency}  {found:12} {price}")
