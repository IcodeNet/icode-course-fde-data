"""Tests for step 3.1. They read the invented landed rows beside main.py, and rows written in code."""

from datetime import UTC, datetime

from main import Money, Row, load_rows, mark_copies, resolve, to_frame

ROWS = load_rows()
MAIN, RESENT, CREDIT = "acme-haulage-2026-10.csv", "acme-haulage-2026-10-resent.csv", "acme-haulage-credit-2026-11.csv"


def row(
    position: int,
    file: str = MAIN,
    version: int = 1,
    invoice_no: str = "INV-1",
    line_no: int = 1,
    minor: int = 10000,
    currency: str = "GBP",
    charge: str = "delivery",
    ref: str = "ACM-1",
) -> Row:
    return Row(
        position=position,
        file=file,
        version=version,
        landed_at=datetime(2026, 11, 1, tzinfo=UTC),
        carrier="Acme Haulage",
        invoice_no=invoice_no,
        line_no=line_no,
        consignment_ref=ref,
        charge=charge,
        amount=f"{minor // 100}.{minor % 100:02d}",
        minor=minor,
        currency=currency,
    )


def where(rows: list[Row]) -> list[tuple[str, int, str, int]]:
    return [(r.invoice_no, r.line_no, r.file, r.version) for r in rows]


def gbp(minor: int) -> Money:
    return Money(minor=minor, currency="GBP")


# mark_copies


def test_a_copy_repeats_an_earlier_rows_key_and_content():
    marked = mark_copies(to_frame([row(1), row(2, file=RESENT)]))
    assert marked["copy"].to_list() == [False, True]


def test_the_first_row_is_the_original_and_the_later_one_the_copy():
    marked = mark_copies(to_frame([row(1, file=RESENT), row(2), row(3, file=RESENT)]))
    assert marked["copy"].to_list() == [False, True, True]


def test_marking_keeps_every_row_and_column_in_order():
    frame = to_frame(ROWS)
    marked = mark_copies(frame)
    assert marked.columns == [*frame.columns, "copy"]
    assert marked.drop("copy").equals(frame)


def test_the_re_sent_amount_written_without_its_comma_is_still_a_copy():
    # 1,204.50 in October's file and 1204.50 in the re-sent one: the same pence.
    marked = mark_copies(to_frame(ROWS))
    copies = [r for r, is_copy in zip(ROWS, marked["copy"].to_list(), strict=True) if is_copy]
    assert ("INV-7002", 1, RESENT, 1) in where(copies)


def test_the_same_digits_in_another_currency_are_not_a_copy():
    marked = mark_copies(to_frame([row(1, currency="EUR"), row(2, file=RESENT, currency="GBP")]))
    assert marked["copy"].to_list() == [False, False]


def test_another_amount_with_the_same_key_is_not_a_copy():
    marked = mark_copies(to_frame([row(1), row(2, version=2, minor=9000)]))
    assert marked["copy"].to_list() == [False, False]


def test_a_credit_note_for_the_same_consignment_and_charge_is_not_a_copy():
    lines = [row(1, ref="ACM-104236", charge="tail lift", minor=4500, line_no=2, invoice_no="INV-7004")]
    lines.append(row(2, file=CREDIT, ref="ACM-104236", charge="tail lift", minor=-4500, invoice_no="CN-7101"))
    assert mark_copies(to_frame(lines))["copy"].to_list() == [False, False]


# resolve: October's rows


def test_octobers_rows_hold_twelve_copies():
    result = resolve(ROWS)
    assert len(result.copies) == 12
    assert where(result.copies)[:2] == [("INV-7002", 1, RESENT, 1), ("INV-7002", 2, RESENT, 1)]
    assert all(copy.file == MAIN and copy.version == 2 for copy in result.copies[2:])


def test_version_2_corrects_inv_7002_line_1():
    [correction] = resolve(ROWS).corrections
    assert (correction.replaced.minor, correction.replaced.version) == (120450, 1)
    assert (correction.by.minor, correction.by.version) == (110450, 2)


def test_october_comes_to_thirteen_lines_in_the_order_they_first_landed():
    result = resolve(ROWS)
    assert [(r.invoice_no, r.line_no) for r in result.kept] == [
        ("INV-7001", 1),
        ("INV-7001", 2),
        ("INV-7001", 3),
        ("INV-7002", 1),
        ("INV-7002", 2),
        ("INV-7002", 3),
        ("INV-7003", 1),
        ("INV-7003", 2),
        ("INV-7003", 3),
        ("INV-7004", 1),
        ("INV-7004", 2),
        ("INV-7005", 1),
        ("CN-7101", 1),
    ]
    assert result.held == []


def test_the_corrected_amount_is_the_one_kept():
    kept = {(r.invoice_no, r.line_no): r for r in resolve(ROWS).kept}
    assert (kept["INV-7002", 1].minor, kept["INV-7002", 1].version) == (110450, 2)


def test_the_credit_note_is_kept_beside_the_line_it_credits():
    kept = {(r.invoice_no, r.line_no): r for r in resolve(ROWS).kept}
    assert kept["CN-7101", 1].minor == -4500 and kept["CN-7101", 1].document == "credit note"
    assert kept["INV-7004", 2].minor == 4500


def test_totals_are_kept_per_currency():
    assert resolve(ROWS).totals == [Money(minor=69760, currency="EUR"), gbp(362713)]


# resolve: the written rule


def test_a_later_file_with_the_old_amount_does_not_undo_a_correction():
    # A statement re-sends the line as first billed, after version 2 corrected it: it is a copy of version 1.
    result = resolve([row(1), row(2, version=2, minor=9000), row(3, file="statement.csv")])
    assert [(r.minor, r.version) for r in result.kept] == [(9000, 2)]
    assert where(result.copies) == [("INV-1", 1, "statement.csv", 1)]


def test_another_file_with_another_amount_is_held_for_a_person():
    result = resolve([row(1), row(2, file="statement.csv", minor=9000), row(3, invoice_no="INV-2")])
    assert [r.invoice_no for r in result.kept] == ["INV-2"]
    assert [(r.file, r.minor) for r in result.held] == [(MAIN, 10000), ("statement.csv", 9000)]
    assert result.corrections == []
    assert result.totals == [gbp(10000)]


def test_the_same_version_with_two_amounts_is_held():
    result = resolve([row(1), row(2, minor=9000)])
    assert result.kept == [] and len(result.held) == 2


def test_a_correction_after_a_disagreement_stays_held():
    result = resolve([row(1), row(2, file="statement.csv", minor=9000), row(3, version=2, minor=8000)])
    assert result.kept == [] and [r.position for r in result.held] == [1, 2, 3]


def test_a_correction_needs_a_higher_version_of_the_same_file():
    result = resolve([row(1, file="a.csv", version=2), row(2, file="b.csv", version=3, minor=9000)])
    assert result.kept == [] and result.corrections == []


def test_two_corrections_in_a_row_keep_the_last_version():
    result = resolve([row(1), row(2, version=2, minor=9000), row(3, version=3, minor=8000)])
    assert [(r.minor, r.version) for r in result.kept] == [(8000, 3)]
    assert [(c.replaced.version, c.by.version) for c in result.corrections] == [(1, 2), (2, 3)]


def test_nothing_landed_comes_to_nothing():
    result = resolve([])
    assert (result.kept, result.copies, result.held, result.totals) == ([], [], [], [])


def test_the_same_amount_for_another_consignment_is_held_not_dropped():
    result = resolve([row(1), row(2, file="statement.csv", ref="ACM-2")])
    assert result.copies == [] and result.kept == []
    assert [(r.file, r.consignment_ref) for r in result.held] == [(MAIN, "ACM-1"), ("statement.csv", "ACM-2")]


def test_the_same_amount_for_another_charge_is_held_not_dropped():
    result = resolve([row(1), row(2, file="statement.csv", charge="detention")])
    assert result.copies == [] and result.kept == []
    assert [r.charge for r in result.held] == ["delivery", "detention"]


def test_a_later_version_that_goes_back_to_an_earlier_amount_is_held():
    # Version 2 corrects the line; version 3 of the same file puts back version 1's amount: a correction undone.
    result = resolve([row(1), row(2, version=2, minor=9000), row(3, version=3)])
    assert result.kept == [] and result.copies == [] and result.corrections == []
    assert [(r.version, r.minor) for r in result.held] == [(1, 10000), (2, 9000), (3, 10000)]


def test_a_later_version_that_repeats_the_current_amount_is_a_copy():
    result = resolve([row(1), row(2, version=2, minor=9000), row(3, version=3, minor=9000)])
    assert [(r.minor, r.version) for r in result.kept] == [(9000, 2)]
    assert where(result.copies) == [("INV-1", 1, MAIN, 3)]


def test_a_held_line_has_no_correction_reported():
    result = resolve([row(1), row(2, version=2, minor=9000), row(3, file="statement.csv", minor=8000)])
    assert result.kept == [] and result.corrections == []
    assert [r.position for r in result.held] == [1, 2, 3]


def test_a_copy_of_a_held_row_is_not_held_twice():
    result = resolve([row(1), row(2, file="statement.csv", minor=9000), row(3, file=RESENT)])
    assert [r.position for r in result.held] == [1, 2]
    assert [r.position for r in result.copies] == [3]
