from argparse import Namespace
from collections import Counter
import csv
import gzip
import hashlib
import json
from zipfile import ZipFile

import pytest

import off_release
from off_release import (DEV_FLAGS, HOLD_FLAGS, STAGE_FIELDS, LegacyFingerprints, barcode, build_components,
                         choose_splits, group_id, raw_rows, retained_rows, targets, title_keys)


def fixture(title, code, flags=""):
    exact, folded, family = title_keys(title)
    return dict.fromkeys(STAGE_FIELDS, "") | {
        "product_name": title, "source_id": code, "gtin": barcode(code), "title_key": exact,
        "folded_key": folded, "family_key": family, "development_flags": flags}


def stage(tmp_path, rows):
    path = tmp_path / "staging.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=STAGE_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_complete_cross_source_keys_and_title_variants():
    index = LegacyFingerprints(approximate=True)
    code = "00012345678905"
    index.add("Open Beauty Facts", code, *title_keys("Organic Green Beans 200 g"))
    assert DEV_FLAGS[1] in index.hits("Open Food Facts", "0012345678905", barcode(code), *title_keys("Another title"))
    assert DEV_FLAGS[3] in index.hits("Open Food Facts", "other", "", *title_keys("Organic green beans 500g"))
    assert DEV_FLAGS[4] in index.hits("Open Food Facts", "other", "", *title_keys("Beans green organic"))
    index.add("Open Food Facts", "fresh", *title_keys("Organic fine sliced green garden beans"))
    assert index.hits("Open Food Facts", "new", "", *title_keys("Organic fine sliced green garden beanz")) == [DEV_FLAGS[-1]]


def test_holdout_index_has_digests_and_no_fuzzy_title_values():
    index = LegacyFingerprints()
    code, title = "00012345678905", "Fixture raw papaya"
    index.add("Open Food Facts", code, *title_keys(title))
    assert code not in index.products
    assert title.lower() not in index.exact
    assert index.blocks is None
    assert index.hits("Open Food Facts", code, barcode(code), *title_keys(title)) == list(HOLD_FLAGS)


def test_transitive_quarantine_for_new_rows(tmp_path):
    source = stage(tmp_path, [
        fixture("Ingredient ABC", "1", DEV_FLAGS[2]),
        fixture("Ingredient DEF", "1"),
        fixture("DEF ingredient 200g", "2"),
        fixture("Def Ingredient 300g", "3"),
        fixture("Different ingredient", "3"),
        fixture("Unrelated staple", "4"),
    ])
    graph, _ = build_components(source, None)
    records = list(retained_rows(source, graph))
    assert [reason for _, _, reason in records] == [1, 1, 1, 1, 1, 0]
    assert len({root for root, _, _ in records[:5]}) == 1


def test_global_id_and_title_deduplication(tmp_path):
    source = stage(tmp_path, [
        fixture("First title", "1"),
        fixture("First title", "2"),
        fixture("Other size 200g", "3"),
        fixture("Other size 300g", "3"),
        fixture("Other size 500g", "4"),
    ])
    graph, _ = build_components(source, None)
    records = list(retained_rows(source, graph))
    assert [reason for _, _, reason in records] == [0, 4, 0, 4, 0]
    assert records[2][0] == records[4][0]


def test_holdout_flag_propagates_from_duplicate_identity(tmp_path):
    source = stage(tmp_path, [fixture("Fixture sample id", "1"), fixture("Other product", "1")])
    index = LegacyFingerprints()
    index.add("Open Food Facts", "2", *title_keys("Other product"))
    graph, direct = build_components(source, index)
    assert [reason for _, _, reason in retained_rows(source, graph)] == [2, 2]
    assert direct["rows_with_direct_holdout_flags"] == 1


@pytest.mark.parametrize("counts", [[2]*15 + [1]*80, [1]*91, [100, 5]])
def test_assignments_keep_groups_and_account_for_quotas(counts):
    a, quota = choose_splits(counts, b"fixture")
    assert (a, quota) == choose_splits(counts, b"fixture")
    assert quota == targets(sum(counts))
    totals = [sum(n for n, selected in zip(counts, a) if i==selected) for i in range(3)]
    assert sum(totals) == sum(counts)
    if sum(n==1 for n in counts) > max(counts):
        assert totals == quota
    assert group_id(1, b"seed") != group_id(1, b"another seed")


def test_streaming_source_allowlist(tmp_path):
    path = tmp_path/"test-export.csv.gz"
    with gzip.open(path,"wb") as stream:
        stream.write(b"code\tproduct_name\tbrands\tquantity\tcategories_tags\tgeneric_name\tcountries_tags\tcreator\n")
        stream.write(b"0001\tFood Sample\tBrand\t200 g\ten:ingredients\tFood\ten:my\tnever-keep\n")
        stream.write(b"bad\tshort\n")
    stats = Counter()
    rows = list(raw_rows(path, stats))
    assert len(rows) == 1 and rows[0]["title_key"] == "food sample"
    assert "creator" not in rows[0]
    assert stats["malformed_physical_rows"] == 1


def test_reconstruct_verifies_chunk_order_and_existing_bytes(tmp_path, monkeypatch):
    chunks = [b"first", b"second"]
    for n, data in enumerate(chunks, 1):
        with ZipFile(tmp_path/f"PLATERA_legacy_development_part{n:02d}.zip","w") as archive:
            archive.writestr(f"legacy_development_part{n:02d}.bin", data)
    expected = b"".join(chunks)
    monkeypatch.setattr(off_release, "LEGACY_SHA", hashlib.sha256(expected).hexdigest())
    args = Namespace(parts=tmp_path, out=tmp_path/"assembled.zip")
    off_release.reconstruct(args)
    assert args.out.read_bytes() == expected
    off_release.reconstruct(args)
    args.out.write_bytes(b"other")
    with pytest.raises(ValueError, match="Existing archive digest mismatch"):
        off_release.reconstruct(args)


def test_archive_members_are_separated_and_provisional_without_holdout_metadata(tmp_path):
    source = stage(tmp_path, [
        fixture(f"Fictional Staple {n}", str(n+1), DEV_FLAGS[2] if n == 0 else "") for n in range(21)
    ])
    graph, _ = build_components(source, None)
    args = Namespace(out=tmp_path/"release", private_out=tmp_path/"private", private_seed=None)
    receipt = {"raw_source": {"usable_rows": 21}}
    off_release.write_archives(args, graph, source, receipt, {"legacy_test_row_metadata_indexed": 0})
    audit = json.loads((args.out/"split_audit.json").read_bytes())
    assert audit["status"] == "PROVISIONAL_LEGACY_HOLDOUT_SCREEN_PENDING"
    assert audit["split_counts"] == {"train": 14, "validation": 2, "test": 4}
    assert audit["dispositions"]["legacy_development_group"] == 1
    with ZipFile(args.out/"PLATERA_OpenFoodFacts_development.zip") as archive:
        assert set(archive.namelist()) == {"train.csv", "validation.csv", "split_audit.json", "README.txt"}
    with ZipFile(args.private_out/"PLATERA_OpenFoodFacts_PRIVATE_test.zip") as archive:
        assert set(archive.namelist()) == {"test.csv", "private_split_seed.txt", "split_audit.json", "README.txt"}
