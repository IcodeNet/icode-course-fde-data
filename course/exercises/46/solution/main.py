"""Step 4.4: tests and a contract in dbt, so a bad load stops before the mart and every unmatched line is named.

Step 4.3 builds the tables; nothing checks them. dbt's data tests are SELECTs that look for rows that break a rule:
`unique`, `not_null`, `accepted_values` and `relationships` (every line's key is a shipment's). A test that fails with
severity `error` stops every model after it; with severity `warn` it is reported and the build goes on. A model
contract states each column's name and type, and dbt refuses to build a model whose query does not give exactly
those. This step writes the tests of the lines and the contract of the shipments, as the YAML that dbt reads. Every
file is invented. Run it with `python main.py`.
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
SOURCES = ("lines", "shipment_updates", "rate_tiers")
# The dbt command that `npm run setup` installs, in the same folder as this Python.
DBT = Path(sys.executable).with_name("dbt.exe" if sys.platform == "win32" else "dbt")

# Step 4.3's models, given. `stg_lines` adds `line_key`, step 0.2's key of a line written as one value: the carrier,
# the invoice number and the line number (`"Acme Haulage"/"INV-7001"/1`), because dbt's built-in `unique` test checks
# one column. The carrier is part of the key, because two carriers may both send an invoice INV-7001. Each part is
# normalised first, as step 0.1 compares key values: the spaces around the text removed, and the line number read as
# a whole number, so " 1" and "1" give the same key and a line sent twice cannot slip past `unique`. Each text part is
# written as JSON text (`to_json`): in double quotes, with any quote inside it escaped, so a "/" inside a carrier's
# name or an invoice number (`INV/2026/001`) is never taken for the "/" between the parts. A part that is empty or
# only spaces becomes NULL (`nullif`), and `||` with a NULL gives NULL, so that line has no key and `not_null` stops
# the build. An amount that
# step 2.1 refuses (commas that are not between groups of three digits, or a third decimal place) stops the build, as
# in step 4.3.
STG_LINES = """
select
    to_json(nullif(trim(carrier), '')) || '/' || to_json(nullif(trim(invoice_no), '')) || '/'
        || cast(cast(line_no as integer) as varchar) as line_key,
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

STG_RATE_TIERS = """
select
    currency,
    cast(over_kg as integer) as over_kg,
    cast(up_to_kg as integer) as up_to_kg,
    cast(cast(price as decimal(12, 2)) * 100 as bigint) as price_minor
from {{ source('acme', 'rate_tiers') }}
"""

SHIPMENTS = """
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

PRICED_LINES = """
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


def line_tests() -> dict[str, Any]:
    """The tests of the model `stg_lines`, as the YAML entry dbt reads (a dict, written out as YAML by `schema()`):

    - `line_key` is `unique` and `not_null`: a line sent twice, or a line with no key, stops the build;
    - `currency` has `accepted_values` GBP and EUR, the currencies of the contracts: any other stops the build;
    - `ref_key` is `not_null` and has a `relationships` test to the model `shipments`' `consignment_ref`, both with
      severity `warn`: a line with no shipment is reported and goes to a person (step 3.4), and the build goes on.

    Test arguments go under `arguments`, and the severity under `config`.
    """
    return {
        "name": "stg_lines",
        "columns": [
            {"name": "line_key", "data_tests": ["unique", "not_null"]},
            {"name": "currency", "data_tests": [{"accepted_values": {"arguments": {"values": ["GBP", "EUR"]}}}]},
            {
                "name": "ref_key",
                "data_tests": [
                    {"not_null": {"config": {"severity": "warn"}}},
                    {
                        "relationships": {
                            "arguments": {"to": "ref('shipments')", "field": "consignment_ref"},
                            "config": {"severity": "warn"},
                        }
                    },
                ],
            },
        ],
    }


def shipments_contract() -> dict[str, Any]:
    """The contract and tests of the model `shipments`, as the YAML entry dbt reads: the contract is enforced, and it
    names each column with its type: consignment_ref varchar, customer varchar, weight_kg integer, delivered_on date.
    `consignment_ref` is `unique` and `not_null`, so a shipment with two rows stops the build before a join can
    count a line's money twice (step 3.3)."""
    return {
        "name": "shipments",
        "config": {"contract": {"enforced": True}},
        "columns": [
            {"name": "consignment_ref", "data_type": "varchar", "data_tests": ["unique", "not_null"]},
            {"name": "customer", "data_type": "varchar"},
            {"name": "weight_kg", "data_type": "integer"},
            {"name": "delivered_on", "data_type": "date"},
        ],
    }


def models() -> dict[str, str]:
    """Every model of the project, by name. Given."""
    return {
        "stg_lines": STG_LINES,
        "stg_shipment_updates": STG_SHIPMENT_UPDATES,
        "stg_rate_tiers": STG_RATE_TIERS,
        "shipments": SHIPMENTS,
        "priced_lines": PRICED_LINES,
    }


def sources_yml(data: Path) -> str:
    """The project's sources, each CSV file in `data` read with every column as text, as in step 4.3. Given."""
    folder = data.as_posix().replace("'", "''")  # SQL text in single quotes: each apostrophe doubled
    location = f"read_csv('{folder}/{{name}}.csv', all_varchar = true)"
    sources = [{"name": "acme", "meta": {"external_location": location}, "tables": [{"name": n} for n in SOURCES]}]
    return json.dumps({"version": 2, "sources": sources}, indent=2)


def schema() -> str:
    """The tests and the contract, as the YAML file dbt reads. YAML accepts JSON, so it is written as JSON. Given."""
    return json.dumps({"version": 2, "models": [line_tests(), shipments_contract()]}, indent=2)


@dataclass(frozen=True)
class Build:
    """What one `dbt build` did: the folder it ran in, whether every model was built and every test passed or only
    warned, and what dbt printed."""

    folder: Path
    ok: bool
    output: str


def environment(folder: Path) -> dict[str, str]:
    """What dbt is told through its environment: where the DuckDB file goes, and to send no usage statistics. Given."""
    return {"ACME_DUCKDB_PATH": str(folder / "acme.duckdb"), "DO_NOT_TRACK": "1"}


def build(folder: Path, project: dict[str, str] | None = None, data: Path = HERE) -> Build:
    """Write the dbt project into `folder` (dbt_project.yml, the sources, the tests and contract from `schema()`, and
    one .sql file per model), then run `dbt build` there, which builds each model and then runs its tests. Given."""
    (folder / "models").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "dbt_project.yml", folder / "dbt_project.yml")
    (folder / "models" / "sources.yml").write_text(sources_yml(data), encoding="utf-8")
    (folder / "models" / "schema.yml").write_text(schema(), encoding="utf-8")
    for name, sql in (models() if project is None else project).items():
        (folder / "models" / f"{name}.sql").write_text(sql, encoding="utf-8")
    command = [str(DBT), "build", "--project-dir", str(folder), "--profiles-dir", str(HERE)]
    result = subprocess.run(
        command, cwd=folder, capture_output=True, text=True, env={**os.environ, **environment(folder)}, check=False
    )
    return Build(folder=folder, ok=result.returncode == 0, output=result.stdout + result.stderr)


@dataclass(frozen=True)
class Outcome:
    """One test's result: which test (`unique`, `relationships`, ...), on which model and column, its status (`pass`,
    `warn`, `fail`, or `skipped` when a model it tests was not built), how many rows broke the rule, and the table
    that keeps those rows (`None` when the test did not run)."""

    test: str
    model: str
    column: str
    status: str
    failures: int | None
    relation: str | None


def results(folder: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The manifest's nodes and the run results that dbt wrote in `folder/target`. Given."""
    target = folder / "target"
    nodes: dict[str, Any] = json.loads((target / "manifest.json").read_text(encoding="utf-8"))["nodes"]
    run: list[dict[str, Any]] = json.loads((target / "run_results.json").read_text(encoding="utf-8"))["results"]
    return nodes, run


def outcomes(folder: Path) -> list[Outcome]:
    """Every test's outcome, sorted by model, column and test. Given."""
    nodes, run = results(folder)
    found = []
    for result in run:
        node = nodes[result["unique_id"]]
        if node["resource_type"] != "test":
            continue
        model = node["attached_node"].split(".")[-1]
        ran = result["status"] in ("pass", "warn", "fail")
        relation = node.get("relation_name") if ran else None
        found.append(
            Outcome(
                node["test_metadata"]["name"],
                model,
                node["column_name"],
                result["status"],
                result["failures"],
                relation,
            )
        )
    return sorted(found, key=lambda outcome: (outcome.model, outcome.column, outcome.test))


def model_status(folder: Path) -> dict[str, str]:
    """Each model's status: `success`, `error` (refused, by its contract for example) or `skipped` (not built,
    because a model or a test before it failed). Given."""
    nodes, run = results(folder)
    return {
        nodes[r["unique_id"]]["name"]: r["status"] for r in run if nodes[r["unique_id"]]["resource_type"] == "model"
    }


def failing_rows(folder: Path, outcome: Outcome) -> list[tuple[Any, ...]]:
    """The rows a test found, from the table dbt keeps them in (`+store_failures` in dbt_project.yml). Given."""
    if outcome.relation is None:
        return []
    with duckdb.connect(str(folder / "acme.duckdb"), read_only=True) as con:
        return con.execute(f"select * from {outcome.relation} order by all").fetchall()


def warned_lines(folder: Path, outcome: Outcome) -> list[tuple[str, str, int, str | None]]:
    """The invoice lines behind a test on `stg_lines.ref_key`, each as (carrier, invoice_no, line_no, consignment_ref),
    so a person sees which line of which carrier's invoice to settle. The `not_null` test keeps whole rows. The
    `relationships` test keeps only the keys it found (one row per line, in a column named `from_field`), so the
    lines are read back from `stg_lines` by key. Given."""
    if outcome.relation is None:
        return []
    if outcome.test == "relationships":
        rows = f"select * from stg_lines where ref_key in (select from_field from {outcome.relation})"
    else:
        rows = f"select * from {outcome.relation}"
    with duckdb.connect(str(folder / "acme.duckdb"), read_only=True) as con:
        found = con.execute(f"select carrier, invoice_no, line_no, consignment_ref from ({rows}) order by all")
        return [(carrier, invoice_no, line_no, ref) for carrier, invoice_no, line_no, ref in found.fetchall()]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        done = build(folder)
        print(done.output[-1200:])
        print("Models:", ", ".join(f"{name} {status}" for name, status in model_status(folder).items()))
        for outcome in outcomes(folder):
            print(f"    {outcome.status:5} {outcome.test} on {outcome.model}.{outcome.column}")
            if outcome.failures and (outcome.model, outcome.column) == ("stg_lines", "ref_key"):
                for carrier, invoice_no, line_no, ref in warned_lines(folder, outcome):
                    print(f"          {carrier} {invoice_no} line {line_no}: {ref!r}")
            elif outcome.failures:
                print(f"          {failing_rows(folder, outcome)}")
