"""What the lessons say about the libraries, checked against the pinned versions.

Step 1.2's table of what Polars and pandas guess, and its note on Polars' decimal cast, are claims about other
people's code. A new release can change them, so these tests read the step's own invented file with the pinned
packages and fail when a claim stops being true.
"""

import hashlib
import io
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from pathlib import Path

import pandas as pd
import polars as pl
import pytest

FILE = Path(__file__).resolve().parents[1] / "course" / "exercises" / "12" / "solution" / "northern-2026-10.csv"


def test_polars_guesses_digits_as_numbers_and_drops_their_leading_zeros():
    frame = pl.read_csv(FILE)
    assert frame.schema["invoice_no"] == pl.Int64()
    assert frame["invoice_no"].to_list()[0] == 7012
    assert frame["account_no"].to_list()[0] == 731


def test_polars_guesses_an_exponent_as_a_weight_and_keeps_na_as_text():
    frame = pl.read_csv(FILE)
    assert frame["weight_kg"].to_list()[6] == 1500.0
    assert frame["weight_kg"].to_list()[3] is None
    assert frame["service"].to_list()[0] == "NA"


def test_pandas_guesses_digits_as_numbers_and_reads_na_as_missing():
    frame = pd.read_csv(FILE)
    assert frame["invoice_no"].tolist()[0] == 7012
    assert frame["account_no"].tolist()[0] == 731
    assert frame["weight_kg"].tolist()[6] == 1500.0
    assert frame["service"].isna().tolist() == [True, True, False, False, False, False, True]


@pytest.mark.parametrize("word", ["NA", "N/A", "null", "NULL", "None", "nan"])
def test_pandas_reads_each_word_on_its_list_as_missing(word: str):
    assert pd.read_csv(io.StringIO(f"service\n{word}\n"), dtype=str)["service"].isna().tolist() == [True]


def test_polars_decimal_cast_rounds_and_reads_an_exponent_without_a_word():
    cast = pl.Series(["41.255", "1e3"]).cast(pl.Decimal(12, 2), strict=False).to_list()
    assert cast == [Decimal("41.26"), Decimal("1000.00")]


def test_sha256_of_abc_is_the_published_example():
    expected = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert hashlib.sha256(b"abc").hexdigest() == expected


def test_polars_reads_a_quoted_empty_field_as_empty_text_unless_told_it_is_missing():
    text = 'a,b\n"",\n'
    assert pl.read_csv(io.StringIO(text), infer_schema=False).row(0) == ("", None)
    assert pl.read_csv(io.StringIO(text), infer_schema=False, null_values=[""]).row(0) == (None, None)


def test_pandas_skips_a_blank_line_unless_told_not_to_and_polars_keeps_it():
    text = "a,b\n1,2\n\n3,4\n"
    assert len(pd.read_csv(io.StringIO(text), dtype=str)) == 2
    assert len(pd.read_csv(io.StringIO(text), dtype=str, skip_blank_lines=False)) == 3
    assert pl.read_csv(io.StringIO(text), infer_schema=False).row(1) == (None, None)


def test_polars_renames_a_repeated_column_name():
    assert pl.read_csv(io.StringIO("a,amount,amount\n1,2,3\n"), infer_schema=False).columns == [
        "a",
        "amount",
        "amount_duplicated_0",
    ]


def test_a_float_loses_a_penny_and_decimal_does_not():
    # Step 2.1's example.
    assert float("4.35") * 100 == 434.99999999999994
    assert int(float("4.35") * 100) == 434
    assert Decimal("4.35") * 100 == 435


def test_pythons_round_sends_a_half_to_the_even_neighbour():
    assert (round(2.5), round(3.5), round(-2.5)) == (2, 4, -2)


@pytest.mark.parametrize(("exact", "half_up", "half_even"), [("2.5", 3, 2), ("3.5", 4, 4), ("-2.5", -3, -2)])
def test_decimal_half_up_goes_away_from_zero_and_half_even_to_the_even_neighbour(
    exact: str, half_up: int, half_even: int
):
    assert int(Decimal(exact).quantize(Decimal(1), rounding=ROUND_HALF_UP)) == half_up
    assert int(Decimal(exact).quantize(Decimal(1), rounding=ROUND_HALF_EVEN)) == half_even


# Module 3: what steps 3.1, 3.3 and 3.4 say about Polars and RapidFuzz.


def test_polars_is_first_distinct_on_a_struct_marks_the_first_row_of_each_set_of_values():
    frame = pl.DataFrame({"key": [1, 1, 2, 1], "pence": [5, 5, 5, 6]})
    assert frame.select(pl.struct("key", "pence").is_first_distinct()).to_series().to_list() == [
        True,
        False,
        True,
        True,
    ]


def test_a_polars_join_never_matches_a_null_key_and_an_anti_join_keeps_it():
    left = pl.DataFrame({"ref": ["A", None]}, schema={"ref": pl.String})
    right = pl.DataFrame({"ref": ["A", None], "weight": [1, 2]}, schema={"ref": pl.String, "weight": pl.Int64})
    assert left.join(right, on="ref", how="inner").height == 1
    assert left.join(right, on="ref", how="anti").get_column("ref").to_list() == [None]


def test_a_polars_join_repeats_a_line_once_per_matching_row_by_default():
    left = pl.DataFrame({"ref": ["A"], "pence": [110450]})
    right = pl.DataFrame({"ref": ["A", "A"], "pallet": [1, 2]})
    assert left.join(right, on="ref").get_column("pence").sum() == 220900


def test_polars_validate_m1_refuses_a_repeated_key_on_the_right_without_naming_it():
    left = pl.DataFrame({"ref": ["A"]})
    right = pl.DataFrame({"ref": ["A", "A"]})
    with pytest.raises(pl.exceptions.ComputeError) as error:
        left.join(right, on="ref", validate="m:1")
    assert str(error.value).startswith("join keys did not fulfill m:1 validation")


def test_rapidfuzz_ratio_is_the_normalised_indel_similarity():
    from rapidfuzz import fuzz
    from rapidfuzz.distance import Indel

    assert Indel.distance("ACM1O4236", "ACM104236") == 2
    assert fuzz.ratio("ACM1O4236", "ACM104236") == pytest.approx(100 * (1 - 2 / 18))
    assert round(fuzz.ratio("ACM104299", "ACM104231"), 1) == 77.8


def test_rapidfuzz_extract_orders_equal_scores_by_their_place_in_the_list():
    from rapidfuzz import fuzz, process

    found = process.extract("ACM10423", ["ACM104237", "ACM104231"], scorer=fuzz.ratio, limit=None)
    assert [choice for choice, _, _ in found] == ["ACM104237", "ACM104231"]
