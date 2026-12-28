"""Tests for step 3.4. They read the invented unmatched lines and shipments beside main.py, and lines written in
code."""

import pytest
from rapidfuzz import fuzz

import main
from main import Candidate, Line, candidates, decide, load_lines, load_refs, queue

REFS = load_refs()
LINES = {line.invoice_no: line for line in load_lines()}


def line(ref: str, amount: str = "45.00", charge: str = "tail lift", currency: str = "GBP") -> Line:
    return Line(
        carrier="Acme Haulage",
        invoice_no="INV-1",
        line_no=1,
        consignment_ref=ref,
        charge=charge,
        amount=amount,
        currency=currency,
    )


# candidates


def test_a_letter_o_for_a_zero_scores_88_9_against_the_real_reference():
    # One character differs out of 9: 2 edits (a delete and an insert) out of 18 characters, 1 - 2/18.
    assert candidates("ACM-1O4236", REFS) == [Candidate(ref="ACM-104236", score=88.9)]


def test_case_and_separators_do_not_change_the_score():
    assert candidates("acm 1o4236", REFS) == candidates("ACM-1O4236", REFS)


def test_a_reference_two_characters_away_is_below_the_threshold():
    assert candidates("ACM-104299", REFS) == []


def test_an_exact_reference_scores_100_and_comes_first():
    found = candidates("ACM-104236", REFS)
    assert found[0] == Candidate(ref="ACM-104236", score=100.0)
    assert [c.ref for c in found[1:]] == [
        "ACM-104231",
        "ACM-104232",
        "ACM-104233",
        "ACM-104234",
        "ACM-104235",
        "ACM-104237",
    ]


def test_candidates_with_the_same_score_come_in_the_order_of_their_reference():
    shuffled = ["ACM-104237", "ACM-104231", "ACM-104235"]
    assert [c.ref for c in candidates("ACM-10423", shuffled)] == ["ACM-104231", "ACM-104235", "ACM-104237"]


def test_the_best_candidate_comes_first_whatever_the_order_of_the_references():
    found = candidates("ACM-1O4231", ["ACM-104238", "ACM-104231"])
    assert [(c.ref, c.score) for c in found] == [("ACM-104231", 88.9)]
    found = candidates("ACM-104231", ["ACM-104238", "ACM-104231"])
    assert [(c.ref, c.score) for c in found] == [("ACM-104231", 100.0), ("ACM-104238", 88.9)]


# decide: October's two lines


def test_acm_104299_has_no_candidate_and_goes_to_a_person():
    review = decide(LINES["INV-7003"], REFS)
    assert (review.decision, review.matched_to) == ("for a person", None)
    assert review.reason == "no reference scores 85.0 or more"


def test_a_near_match_on_a_large_charge_goes_to_a_person():
    review = decide(LINES["INV-7004"], REFS)
    assert (review.decision, review.matched_to) == ("for a person", None)
    assert review.candidates == [Candidate(ref="ACM-104236", score=88.9)]
    assert review.reason == "£330.00 is at or above the £100.00 limit for an automatic match"


# decide: the rules


def test_a_near_match_on_a_small_charge_is_matched_automatically():
    review = decide(line("ACM-1O4236"), REFS)
    assert (review.decision, review.matched_to) == ("matched automatically", "ACM-104236")
    assert review.reason == "ACM-104236 scores 88.9, the only best match"


def test_a_line_exactly_at_the_limit_goes_to_a_person():
    assert decide(line("ACM-1O4236", amount="100.00"), REFS).decision == "for a person"
    assert decide(line("ACM-1O4236", amount="99.99"), REFS).decision == "matched automatically"


def test_a_large_credit_goes_to_a_person_too():
    review = decide(line("ACM-1O4236", amount="-150.00"), REFS)
    assert review.decision == "for a person"
    assert review.reason == "-£150.00 is at or above the £100.00 limit for an automatic match"


def test_a_tie_is_never_settled_by_order():
    review = decide(line("ACM-10423", amount="12.00"), REFS)
    assert (review.decision, review.matched_to) == ("for a person", None)
    tied = "ACM-104231, ACM-104232, ACM-104233, ACM-104234, ACM-104235, ACM-104236, ACM-104237"
    assert review.reason == f"{tied} share the best score, 94.1"


def test_a_tie_between_two_is_reported_whatever_the_order_of_the_references():
    review = decide(line("ACM-1O4238", amount="12.00"), ["ACM-104239", "ACM-104238", "ACM-104237"])
    assert review.decision == "matched automatically" and review.matched_to == "ACM-104238"
    review = decide(line("ACM-10423", amount="12.00"), ["ACM-104235", "ACM-104231"])
    assert review.reason == "ACM-104231, ACM-104235 share the best score, 94.1"


@pytest.mark.parametrize("refs", [["ACM-104236", "acm 104236"], ["acm 104236", "ACM-104236"]])
def test_two_spellings_of_a_reference_are_scored_apart_and_tie(refs):
    review = decide(line("ACM-1O4236"), refs)
    assert (review.decision, review.matched_to) == ("for a person", None)
    assert review.candidates == [Candidate(ref="ACM-104236", score=88.9), Candidate(ref="acm 104236", score=88.9)]
    assert review.reason == "ACM-104236, acm 104236 share the best score, 88.9"


def test_a_tie_is_reported_before_the_money_limit():
    review = decide(line("ACM-10423", amount="500.00"), REFS)
    assert review.reason.endswith("share the best score, 94.1")


# queue


def test_the_queue_holds_octobers_two_lines_as_a_table():
    table = queue([decide(item, REFS) for item in LINES.values()])
    assert table.columns == ["carrier", "invoice_no", "line_no", "written", "amount", "best", "reason"]
    assert table.select("carrier", "invoice_no", "written", "amount", "best").rows() == [
        ("Acme Haulage", "INV-7003", "ACM-104299", "£515.00", "none"),
        ("Acme Haulage", "INV-7004", "ACM-1O4236", "£330.00", "ACM-104236 (88.9)"),
    ]


def test_the_queue_keeps_two_carriers_lines_with_the_same_invoice_number_apart():
    other = line("ACM-10423", amount="12.00").model_copy(update={"carrier": "Acme Northern Freight"})
    table = queue([decide(line("ACM-10423", amount="12.00"), REFS), decide(other, REFS)])
    assert table.select("carrier", "invoice_no", "line_no").rows() == [
        ("Acme Haulage", "INV-1", 1),
        ("Acme Northern Freight", "INV-1", 1),
    ]


def test_a_line_matched_automatically_is_not_in_the_queue():
    assert queue([decide(line("ACM-1O4236"), REFS)]).height == 0


@pytest.mark.parametrize("ref", ["ACM-1O4236", "ACM-10423", "ACM-104299"])
def test_every_review_keeps_its_candidates_as_evidence(ref):
    review = decide(line(ref, amount="500.00"), REFS)
    assert review.candidates == candidates(ref, REFS)


def test_a_reference_scoring_exactly_the_threshold_is_a_candidate(monkeypatch):
    monkeypatch.setattr(main, "THRESHOLD", fuzz.ratio("ACM1O4236", "ACM104236"))
    assert candidates("ACM-1O4236", REFS) == [Candidate(ref="ACM-104236", score=88.9)]


def test_a_euro_line_is_held_to_the_euro_limit():
    review = decide(line("ACM-1O4236", amount="100.00", currency="EUR"), REFS)
    assert review.decision == "for a person"
    assert review.reason == "€100.00 is at or above the €100.00 limit for an automatic match"
    assert decide(line("ACM-1O4236", amount="99.99", currency="EUR"), REFS).decision == "matched automatically"
    assert decide(line("ACM-1O4236", amount="-150.00", currency="EUR"), REFS).decision == "for a person"


def test_an_empty_reference_has_no_candidates():
    assert candidates("", REFS) == []
    assert candidates(" - ", ["", "ACM-104236"]) == []
    assert candidates("ACM-104236", ["", "ACM-104236"]) == [Candidate(ref="ACM-104236", score=100.0)]
    assert decide(line(""), ["", "ACM-104236"]).decision == "for a person"
