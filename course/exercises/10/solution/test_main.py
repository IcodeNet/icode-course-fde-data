"""Tests for step 1.1. Each test lands invented files into its own temporary folder: no network, no model."""

import hashlib
from datetime import UTC, datetime
from pathlib import Path

import pytest

import main
from main import HERE, MANIFEST, files_to_read, fingerprint, land, load_arrivals, read_manifest

FIRST = (HERE / "sent-1.csv").read_bytes()
CORRECTED = (HERE / "sent-2.csv").read_bytes()
MONDAY = datetime(2026, 11, 2, 8, 14, tzinfo=UTC)
TUESDAY = datetime(2026, 11, 3, 9, 2, tzinfo=UTC)
THURSDAY = datetime(2026, 11, 5, 16, 40, tzinfo=UTC)

# fingerprint: SHA-256 over the bytes exactly as they arrived.


def test_the_fingerprint_is_sha256_of_the_bytes():
    # The SHA-256 of "abc" is the first worked example that NIST (the US standards body) publishes for SHA-256.
    assert fingerprint(b"abc") == "sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_the_fingerprint_of_a_given_file_is_its_hash():
    assert fingerprint(FIRST) == "sha256:" + hashlib.sha256(FIRST).hexdigest()


def test_other_line_endings_are_other_bytes():
    windows = FIRST.replace(b"\n", b"\r\n")
    assert fingerprint(windows) != fingerprint(FIRST)


def test_other_quoting_is_other_bytes():
    quoted = FIRST.replace(b"INV-7001,1,", b'"INV-7001",1,')
    assert fingerprint(quoted) != fingerprint(FIRST)


def test_one_changed_amount_changes_the_fingerprint():
    assert fingerprint(CORRECTED) != fingerprint(FIRST)


# land: the same bytes once, a new name's first file as version 1, new bytes under a known name as a new version.


def test_a_new_file_is_stored_once_under_its_hash(tmp_path: Path):
    result = land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, MONDAY)
    digits = hashlib.sha256(FIRST).hexdigest()
    assert result.outcome == "new"
    assert result.entry.model_dump() == {
        "name": "acme-haulage-2026-10.csv",
        "source": "haulage-invoices",
        "sha256": "sha256:" + digits,
        "size": 681,
        "arrived_at": MONDAY,
        "version": 1,
        "stored_as": f"files/{digits}",
    }
    assert (tmp_path / "files" / digits).read_bytes() == FIRST
    assert read_manifest(tmp_path) == [result.entry]


def test_the_landing_area_is_made_when_it_does_not_exist_yet(tmp_path: Path):
    landing = tmp_path / "landing" / "acme-logistics"
    result = land(landing, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, MONDAY)
    assert (landing / result.entry.stored_as).read_bytes() == FIRST


def test_the_size_is_the_number_of_bytes(tmp_path: Path):
    assert land(tmp_path, "a.csv", "haulage-invoices", b"x,y\n1,2\n", MONDAY).entry.size == 8


def test_the_same_bytes_under_another_name_are_a_copy(tmp_path: Path):
    first = land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, MONDAY)
    again = land(tmp_path, "acme-haulage-2026-10-resent.csv", "haulage-invoices", FIRST, TUESDAY)
    assert again.outcome == "copy"
    assert again.entry == first.entry
    assert read_manifest(tmp_path) == [first.entry]
    assert len(list((tmp_path / "files").iterdir())) == 1


def test_the_same_bytes_under_the_same_name_are_a_copy(tmp_path: Path):
    first = land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, MONDAY)
    again = land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, TUESDAY)
    assert (again.outcome, again.entry) == ("copy", first.entry)
    assert read_manifest(tmp_path) == [first.entry]


def test_a_corrected_file_under_the_same_name_is_a_new_version(tmp_path: Path):
    land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, MONDAY)
    corrected = land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", CORRECTED, THURSDAY)
    digits = hashlib.sha256(CORRECTED).hexdigest()
    assert corrected.outcome == "new version"
    assert corrected.entry.version == 2
    assert corrected.entry.arrived_at == THURSDAY
    assert corrected.entry.stored_as == f"files/{digits}"
    assert (tmp_path / "files" / digits).read_bytes() == CORRECTED
    assert [entry.version for entry in read_manifest(tmp_path)] == [1, 2]


def test_a_third_version_counts_every_earlier_one(tmp_path: Path):
    for number, data in enumerate([b"v\n1\n", b"v\n2\n", b"v\n3\n"], start=1):
        result = land(tmp_path, "rates.csv", "haulage-invoices", data, MONDAY)
        assert result.entry.version == number


def test_the_same_name_from_another_source_is_its_own_version_1(tmp_path: Path):
    land(tmp_path, "2026-10.csv", "haulage-invoices", b"a\n1\n", MONDAY)
    other = land(tmp_path, "2026-10.csv", "northern-invoices", b"a\n2\n", TUESDAY)
    assert (other.outcome, other.entry.version) == ("new", 1)


def test_another_name_starts_at_version_1(tmp_path: Path):
    land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, MONDAY)
    other = land(tmp_path, "acme-haulage-2026-11.csv", "haulage-invoices", CORRECTED, THURSDAY)
    assert (other.outcome, other.entry.version) == ("new", 1)


def test_the_manifest_is_one_json_line_per_landed_file(tmp_path: Path):
    land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, MONDAY)
    land(tmp_path, "acme-haulage-2026-10-resent.csv", "haulage-invoices", FIRST, TUESDAY)
    land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", CORRECTED, THURSDAY)
    assert len((tmp_path / MANIFEST).read_text(encoding="utf-8").splitlines()) == 2


def test_the_manifest_survives_a_restart(tmp_path: Path):
    # A second run of the pipeline reads the manifest the first run wrote: nothing is kept in memory between them.
    land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, MONDAY)
    again = land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, THURSDAY)
    assert again.outcome == "copy"


def test_the_same_bytes_from_another_source_are_a_copy(tmp_path: Path):
    first = land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, MONDAY)
    again = land(tmp_path, "october.csv", "northern-invoices", FIRST, TUESDAY)
    assert (again.outcome, again.entry) == ("copy", first.entry)


def test_a_crash_while_the_manifest_is_written_leaves_the_old_manifest(tmp_path: Path):
    first = land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, MONDAY)
    # Half a line, as a crash in the middle of writing the next manifest leaves it.
    (tmp_path / (MANIFEST + ".tmp")).write_text('{"name": "acme-haul', encoding="utf-8")
    assert read_manifest(tmp_path) == [first.entry]
    corrected = land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", CORRECTED, THURSDAY)
    assert read_manifest(tmp_path) == [first.entry, corrected.entry]


def test_a_crash_before_the_manifest_is_replaced_is_repaired_by_landing_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    first = land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, MONDAY)

    def crash(source: object, target: object) -> None:
        raise OSError("the power went off")

    with monkeypatch.context() as patch:
        patch.setattr(main.os, "replace", crash)
        with pytest.raises(OSError):
            land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", CORRECTED, THURSDAY)
    # The bytes are stored, the manifest is the old one, and landing the file again adds its entry.
    assert read_manifest(tmp_path) == [first.entry]
    again = land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", CORRECTED, THURSDAY)
    assert (again.outcome, again.entry.version) == ("new version", 2)
    assert read_manifest(tmp_path) == [first.entry, again.entry]


# files_to_read: the highest version of each source and name.


def test_the_corrected_file_is_the_one_to_read(tmp_path: Path):
    land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", FIRST, MONDAY)
    corrected = land(tmp_path, "acme-haulage-2026-10.csv", "haulage-invoices", CORRECTED, THURSDAY)
    assert files_to_read(read_manifest(tmp_path)) == [corrected.entry]


def test_one_file_to_read_per_source_and_name_in_the_order_they_first_landed(tmp_path: Path):
    a1 = land(tmp_path, "a.csv", "haulage-invoices", b"a\n1\n", MONDAY).entry
    b1 = land(tmp_path, "b.csv", "haulage-invoices", b"b\n1\n", MONDAY).entry
    a2 = land(tmp_path, "a.csv", "haulage-invoices", b"a\n2\n", TUESDAY).entry
    n1 = land(tmp_path, "a.csv", "northern-invoices", b"n\n1\n", TUESDAY).entry
    assert files_to_read(read_manifest(tmp_path)) == [a2, b1, n1]
    assert a1.version == 1


def test_the_highest_version_wins_whatever_order_the_entries_come_in(tmp_path: Path):
    land(tmp_path, "a.csv", "haulage-invoices", b"a\n1\n", MONDAY)
    newer = land(tmp_path, "a.csv", "haulage-invoices", b"a\n2\n", TUESDAY).entry
    assert files_to_read(list(reversed(read_manifest(tmp_path)))) == [newer]


def test_no_entries_means_nothing_to_read():
    assert files_to_read([]) == []


# The given arrivals, end to end.


def test_the_octobers_arrivals_land_as_two_files_a_version_and_a_copy(tmp_path: Path):
    outcomes = [
        land(tmp_path, arrival.name, arrival.source, (HERE / arrival.bytes_in).read_bytes(), arrival.arrived_at).outcome
        for arrival in load_arrivals()
    ]
    assert outcomes == ["new", "new", "new version", "copy"]
    october, resent = files_to_read(read_manifest(tmp_path))
    assert (october.name, october.version) == ("acme-haulage-2026-10.csv", 2)
    assert (tmp_path / october.stored_as).read_bytes() == CORRECTED
    assert (resent.name, resent.version) == ("acme-haulage-2026-10-resent.csv", 1)
    assert (tmp_path / resent.stored_as).read_bytes() == (HERE / "sent-resent.csv").read_bytes()


@pytest.mark.parametrize("name", ["sent-1.csv", "sent-2.csv"])
def test_the_given_files_have_the_same_size(name: str):
    # The corrected file changes one amount and keeps the same length, so only the hash can tell the two apart.
    assert len((HERE / name).read_bytes()) == 681
