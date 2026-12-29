"""The course's data tells one story: Acme Haulage's October rate card (steps 2.4 and 2.5) prices the October invoice
lines of Modules 0 and 1, and the only differences are the ones the lessons name.

Step 0.2 says the finance team's check is not evidence yet, and why: copies, references that match nothing, euro
lines and late events. This test removes what step 0.2 finds, prices every line that is left with step 2.5's
`agreed_price`, and expects one difference only: INV-7002 line 1, which the carrier corrects in step 1.1's `sent-2.csv`.
"""

import csv
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

EXERCISES = Path(__file__).resolve().parents[1] / "course" / "exercises"


def step(folder: str) -> ModuleType:
    """A step's solution as its own module, so that two steps' main.py can be loaded side by side."""
    name = f"step_{folder}_main"
    spec = importlib.util.spec_from_file_location(name, EXERCISES / folder / "solution" / "main.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def differences_in_step_0_2() -> list[tuple[str, int, int]]:
    audit, pricing = step("02"), step("28")
    lines, shipments = audit.load_lines(), audit.load_shipments()
    copies = audit.repeated_lines(lines)
    kept = [line for line in lines if all(line is not copy for copy in copies)]
    unmatched = audit.unmatched_lines(kept, shipments)
    by_ref = {audit.normalise_ref(shipment.consignment_ref): shipment for shipment in shipments}
    card = pricing.load_card()
    found = []
    for line in kept:
        if any(line is other for other in unmatched):
            continue  # step 0.2's second finding: Module 3 joins these
        if line.currency != card.currency:
            continue  # step 0.2's third finding: converted first, as step 2.2 does
        if line.charge == "detention":
            continue  # proved or not by the delivery events of Module 5
        shipment = by_ref[audit.normalise_ref(line.consignment_ref)]
        priced = pricing.agreed_price(
            pricing.Line(
                carrier=line.carrier,
                invoice_no=line.invoice_no,
                line_no=line.line_no,
                consignment_ref=line.consignment_ref,
                charge=line.charge,
                quantity=1,
                chargeable_kg=shipment.weight_kg if line.charge in ("delivery", "fuel surcharge") else None,
                delivered_on=shipment.delivered_on,
                billed=line.amount,
                currency=line.currency,
            ),
            card,
        )
        if priced.difference.minor:
            found.append((line.invoice_no, line.line_no, priced.difference.minor))
    return found


def test_the_card_prices_step_0_2s_lines_with_one_difference_the_carrier_corrects():
    assert differences_in_step_0_2() == [("INV-7002", 1, 10000)]


def test_step_1_1s_corrected_file_bills_that_line_at_the_cards_price():
    with (EXERCISES / "10" / "solution" / "sent-2.csv").open(encoding="utf-8", newline="") as file:
        [row] = [row for row in csv.DictReader(file) if (row["invoice_no"], row["line_no"]) == ("INV-7002", "1")]
    assert row["amount"] == "1,104.50"
    assert step("28").tier_for(step("28").load_card(), 2400).price == "1104.50"


def rows(folder: str, name: str) -> list[dict[str, str]]:
    with (EXERCISES / folder / "solution" / name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


LINE = ("carrier", "invoice_no", "line_no", "consignment_ref", "charge", "amount", "currency")


def test_step_3_1_lands_step_0_2s_files_and_step_1_1s_correction():
    landed = rows("30", "landed.csv")
    invoices = rows("02", "invoices.csv")
    for name in ("acme-haulage-2026-10.csv", "acme-haulage-2026-10-resent.csv"):
        first = [tuple(row[f] for f in LINE) for row in landed if row["file"] == name and row["version"] == "1"]
        assert first == [tuple(row[f] for f in LINE) for row in invoices if row["source_file"] == name]
    version_1 = [row for row in landed if row["file"] == "acme-haulage-2026-10.csv" and row["version"] == "1"]
    version_2 = [row for row in landed if row["file"] == "acme-haulage-2026-10.csv" and row["version"] == "2"]
    changed = [
        (old, new)
        for old, new in zip(version_1, version_2, strict=True)
        if old != {**new, "version": "1", "landed_at": old["landed_at"]}
    ]
    [(old, new)] = changed
    assert (old["invoice_no"], old["line_no"]) == ("INV-7002", "1")
    assert [field for field in LINE if old[field] != new[field]] == ["amount"]
    [corrected] = [row for row in rows("10", "sent-2.csv") if (row["invoice_no"], row["line_no"]) == ("INV-7002", "1")]
    assert tuple(new[field] for field in LINE) == tuple(corrected[field] for field in LINE)


def test_module_3s_steps_hand_each_other_the_same_lines():
    kept = step("30").resolve(step("30").load_rows()).kept
    assert [tuple(str(getattr(row, f)) for f in LINE) for row in kept] == [
        tuple(row[f] for f in LINE) for row in rows("32", "lines.csv")
    ]
    assert rows("34", "lines.csv") == rows("32", "lines.csv")
    assert rows("34", "shipments.csv") == rows("02", "shipments.csv") == rows("36", "shipments.csv")
    joining = step("34")
    unmatched = joining.join_lines(joining.load_lines(), joining.load_shipments()).unmatched
    assert [tuple(str(row[f]) for f in LINE) for row in unmatched.iter_rows(named=True)] == [
        tuple(row[f] for f in LINE) for row in rows("36", "unmatched.csv")
    ]


def test_step_1_1_lands_the_same_files_as_steps_0_2_and_3_1():
    invoices, landed = rows("02", "invoices.csv"), rows("30", "landed.csv")

    def lines(source: list[dict[str, str]]) -> list[tuple[str, ...]]:
        return [tuple(row[field] for field in LINE) for row in source]

    october = [row for row in invoices if row["source_file"] == "acme-haulage-2026-10.csv"]
    resent = [row for row in invoices if row["source_file"] == "acme-haulage-2026-10-resent.csv"]
    version_2 = [row for row in landed if row["file"] == "acme-haulage-2026-10.csv" and row["version"] == "2"]
    assert lines(rows("10", "sent-1.csv")) == lines(october)
    assert lines(rows("10", "sent-resent.csv")) == lines(resent)
    assert lines(rows("10", "sent-2.csv")) == lines(version_2)


def test_step_1_1s_arrivals_land_when_step_3_1_says():
    import json

    arrivals = json.loads((EXERCISES / "10" / "solution" / "arrivals.json").read_text(encoding="utf-8"))["arrivals"]
    landed = {(row["file"], row["version"], row["landed_at"]) for row in rows("30", "landed.csv")}
    versions: dict[str, int] = {}
    expected = set()
    for arrival in arrivals[:3]:  # the fourth is a byte copy of the first, so it lands nothing
        versions[arrival["name"]] = versions.get(arrival["name"], 0) + 1
        expected.add((arrival["name"], str(versions[arrival["name"]]), arrival["arrived_at"]))
    assert expected <= landed
    assert arrivals[3]["bytes_in"] == arrivals[0]["bytes_in"]


def test_module_4s_steps_read_the_same_files_as_steps_4_1_4_2_and_2_4():
    import json

    for folder in ("44", "46", "48"):
        assert rows(folder, "lines.csv") == rows("40", "lines.csv")
        assert rows(folder, "shipment_updates.csv") == rows("42", "shipment_updates.csv")
        assert rows(folder, "rate_tiers.csv") == rows("44", "rate_tiers.csv")
    assert rows("44", "shipments.csv") == rows("48", "shipments.csv") == rows("02", "shipments.csv")
    card = json.loads((EXERCISES / "28" / "solution" / "rate_card.json").read_text(encoding="utf-8"))
    assert [
        (row["currency"], int(row["over_kg"]), int(row["up_to_kg"]) if row["up_to_kg"] else None, row["price"])
        for row in rows("44", "rate_tiers.csv")
    ] == [(card["currency"], tier["over_kg"], tier["up_to_kg"], tier["price"]) for tier in card["tiers"]]


def events(folder: str, name: str = "events.jsonl") -> list[dict[str, str]]:
    import json

    lines = (EXERCISES / folder / "solution" / name).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line]


def test_module_5s_events_hold_step_0_2s_events_with_their_postcodes():
    module_5 = {event["event_id"]: event for event in events("52")}
    for event in events("02"):
        assert {field: module_5[event["event_id"]][field] for field in event} == event
    for folder in ("54", "56", "58"):
        assert events(folder) == events("52")


def test_step_5_1s_topic_holds_module_5s_events_in_the_order_received_with_ev_003_twice():
    from datetime import datetime

    topic = events("50", "topic.jsonl")
    ids = [event["event_id"] for event in topic]
    assert ids.count("EV-003") == 2 and len(ids) == len(set(ids)) + 1
    by_id = {event["event_id"]: event for event in events("52")}
    assert {event["event_id"]: event for event in topic} == by_id
    received = [datetime.fromisoformat(event["received_time"]) for event in topic]
    assert received == sorted(received)


def test_step_5_4s_first_report_is_what_step_5_3_closes_october_with():
    import json
    from datetime import datetime

    watermarks = step("54")
    [report] = json.loads((EXERCISES / "56" / "solution" / "reported.json").read_text(encoding="utf-8"))["reports"]
    state = watermarks.status(
        watermarks.load_events(), datetime.fromisoformat(report["reported_at"]), watermarks.load_contract()
    )
    assert state.closed[report["month"]].model_dump() == {"counts": report["counts"], "event_ids": report["event_ids"]}
    # The moment it was reported is the moment October closes: its end in UK time plus the contract's 72 hours.
    assert state.watermark == watermarks.bounds("2026-10")[1]


def test_step_5_5s_detention_lines_and_terms_are_step_0_2s_and_step_2_5s():
    import json

    [inv_7002] = [row for row in rows("58", "detention_lines.csv") if row["invoice_no"] == "INV-7002"]
    [invoiced] = [
        row
        for row in rows("02", "invoices.csv")
        if (row["source_file"], row["invoice_no"], row["line_no"]) == ("acme-haulage-2026-10.csv", "INV-7002", "2")
    ]
    assert {field: inv_7002[field] for field in LINE} == {field: invoiced[field] for field in LINE}
    [shipment] = [row for row in rows("02", "shipments.csv") if row["consignment_ref"] == "ACM-104233"]
    assert inv_7002["delivered_on"] == shipment["delivered_on"]
    terms = json.loads((EXERCISES / "58" / "solution" / "detention_terms.json").read_text(encoding="utf-8"))
    card = json.loads((EXERCISES / "28" / "solution" / "rate_card.json").read_text(encoding="utf-8"))
    assert [terms[field] for field in ("carrier", "version", "currency")] == [
        card[field] for field in ("carrier", "version", "currency")
    ]
    assert terms["per_hour"] == card["fees"]["detention per hour"]


def test_module_6_reads_step_0_2s_first_october_file_step_0_2s_shipments_and_step_2_5s_card():
    import json

    invoices = [{field: row[field] for field in LINE} for row in rows("02", "invoices.csv")]
    first = [
        {field: row[field] for field in LINE}
        for row in rows("02", "invoices.csv")
        if row["source_file"] == "acme-haulage-2026-10.csv"
    ]
    assert rows("60", "acme-haulage-2026-10.csv") == first
    assert first and all(row in invoices for row in first)
    assert rows("60", "shipments.csv") == rows("02", "shipments.csv")
    card = (EXERCISES / "28" / "solution" / "rate_card.json").read_text(encoding="utf-8")
    assert json.loads((EXERCISES / "60" / "solution" / "rate_card.json").read_text(encoding="utf-8")) == json.loads(
        card
    )
    loads = json.loads((EXERCISES / "62" / "solution" / "loads.json").read_text(encoding="utf-8"))["loads"]
    assert loads[0]["rows"] == rows("60", "acme-haulage-2026-10.csv")


def test_step_6_4s_loads_and_checks_are_step_6_2s_with_decembers_second_version():
    import json

    def read(folder: str, name: str) -> dict[str, object]:
        return json.loads((EXERCISES / folder / "solution" / name).read_text(encoding="utf-8"))

    assert read("66", "checks.json") == read("62", "checks.json")
    recorded = {load["load"]: load["rows"] for load in read("62", "loads.json")["loads"]}  # type: ignore[index]
    landed = {load["load"]: load["rows"] for load in read("66", "loads.json")["loads"]}  # type: ignore[index]
    assert {name: rows for name, rows in landed.items() if name in recorded} == recorded
    assert set(landed) - set(recorded) == {"acme-haulage-2026-12 v2"}
