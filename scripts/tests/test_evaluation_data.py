"""Split, leakage and label audits for the EVAL-002 matching dataset."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import evaluation_data as ed  # noqa: E402


@pytest.fixture(scope="module")
def built():
    return ed.outputs(ed.DEFAULT_DIR)


def rebuild(dataset):
    manifest = ed.build_manifest(dataset)
    return manifest, ed.build_pairs(dataset, manifest)


@pytest.mark.parametrize("version", ["v0.1", "v0.2"])
def test_committed_files_match_a_fresh_reproducible_build(version):
    directory = ed.MATCHING_DIR / version
    files = ed.outputs(directory)[3]
    for name, content in files.items():
        assert (directory / name).read_text(encoding="utf-8") == content, name
    assert ed.outputs(directory)[3] == files
    dataset, manifest, pairs, _ = ed.outputs(directory)
    assert ed.audit(dataset, manifest, pairs)[0] == []


def test_frozen_dataset_passes_every_audit(built):
    dataset, manifest, pairs, _ = built
    errors, _ = ed.audit(dataset, manifest, pairs)
    assert errors == []


def test_groups_and_mentions_are_disjoint_across_splits(built):
    dataset, manifest, _, _ = built
    groups = [gid for split in ed.SPLITS for key in ("families", "unknownGroups") for gid in manifest["splits"][split][key]]
    assert len(groups) == len(set(groups)) == len(dataset["families"]) + len(dataset["unknownGroups"])
    mentions = [mid for split in ed.SPLITS for mid in manifest["splits"][split]["mentionIds"]]
    assert len(mentions) == len(set(mentions)) == len(ed.items(dataset))


def test_every_split_has_unknowns_and_hard_negatives(built):
    _, manifest, pairs, _ = built
    for split in ed.SPLITS:
        assert manifest["splits"][split]["unknownCount"] > 0
        assert any(pair["negativeType"] == "hard" for pair in pairs[split])


def test_split_hash_changes_when_a_label_changes(built):
    dataset, manifest, _, _ = built
    changed = copy.deepcopy(dataset)
    ingredient = changed["families"][0]["ingredients"][0]
    ingredient["mentions"][0][0] = "chicken breast meat"
    assert ed.build_manifest(changed)["sourceSha256"] != manifest["sourceSha256"]


def test_audit_reports_near_duplicate_leakage_across_splits(built):
    dataset, manifest, _, _ = built
    leaked = copy.deepcopy(dataset)
    test_family = manifest["splits"]["test"]["families"][0]
    train_family = manifest["splits"]["train"]["families"][0]
    train_text = next(f for f in leaked["families"] if f["id"] == train_family)["ingredients"][0]["mentions"][0][0]
    target = next(f for f in leaked["families"] if f["id"] == test_family)["ingredients"][0]
    target["mentions"].append([train_text + "s", "plural"])
    errors, _ = ed.audit(leaked, *rebuild(leaked))
    assert any("Near-duplicate across splits" in error for error in errors)


def test_audit_reports_label_conflicts(built):
    dataset, _, _, _ = built
    conflicted = copy.deepcopy(dataset)
    first, second = conflicted["families"][0]["ingredients"][:2]
    second["mentions"].append([first["mentions"][0][0].upper(), "alias"])
    errors, _ = ed.audit(conflicted, *rebuild(conflicted))
    assert any("Label conflict" in error for error in errors)


def test_audit_reports_a_group_divided_between_splits(built):
    dataset, manifest, pairs, _ = built
    divided = copy.deepcopy(manifest)
    moved = divided["splits"]["train"]["mentionIds"].pop()
    divided["splits"]["test"]["mentionIds"].append(moved)
    errors, _ = ed.audit(dataset, divided, pairs)
    assert any("spans splits" in error for error in errors)


def test_test_pairs_are_withheld_from_export_by_default(capsys):
    with pytest.raises(SystemExit):
        ed.main(["export", "--splits", "train,test"])
    assert "held out" in capsys.readouterr().err
    assert ed.main(["export", "--splits", "train,validation"]) == 0
    exported = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert exported and {row["split"] for row in exported} == {"train", "validation"}


def test_blind_sheet_hides_labels_and_matches_annotator_a_keys(built):
    dataset, _, _, _ = built
    sheet = ed.blind_sheet(dataset, "B")
    reference = ed.current_labels(dataset)
    assert sheet["labels"] == {}
    assert {row["id"] for row in sheet["mentions"]} == set(reference["labels"])
    ingredient_ids = set(ed.canonicals(dataset))
    for row in sheet["mentions"]:
        assert not any(cid in row["id"] for cid in ingredient_ids) and set(row) == {"id", "text"}
    perfect = {key: value for key, value in reference["labels"].items()}
    assert ed.agreement(reference["labels"], perfect)["rawAgreement"] == 1.0


def test_agreement_reports_raw_agreement_and_kappa():
    first = {"m1": "a", "m2": "a", "m3": "b", "m4": None}
    second = {"m1": "a", "m2": "b", "m3": "b", "m4": None}
    result = ed.agreement(first, second)
    assert result["agreed"] == 3 and result["disagreements"] == ["m2"]
    assert result["rawAgreement"] == pytest.approx(0.75)
    # expected = (0.5*0.25) + (0.25*0.5) + (0.25*0.25) = 0.3125
    assert result["cohenKappa"] == pytest.approx((0.75 - 0.3125) / (1 - 0.3125))
    assert ed.agreement(first, first)["cohenKappa"] == pytest.approx(1.0)
    with pytest.raises(ValueError):
        ed.agreement(first, {"m1": "a"})


def test_decoys_are_null_labelled_misleading_negatives_in_every_split(built):
    dataset, manifest, pairs, _ = built
    decoys = {row["id"]: row for row in ed.items(dataset) if row.get("decoyFor")}
    assert decoys and {row["kind"] for row in decoys.values()} == set(ed.DECOY_KINDS)
    for split in ed.SPLITS:
        assert manifest["splits"][split]["decoyCount"] > 0
        misleading = [pair for pair in pairs[split] if pair["negativeType"] == "misleading"]
        assert len(misleading) == manifest["splits"][split]["decoyCount"]
        for pair in misleading:
            assert pair["label"] == 0 and pair["candidateId"] == decoys[pair["mentionId"]]["decoyFor"]
        assert not any(pair["label"] for pair in pairs[split] if pair["mentionId"] in decoys)


def test_uncertain_labels_are_listed_in_the_manifest(built):
    dataset, manifest, _, _ = built
    uncertain = {row["id"] for row in ed.items(dataset) if row.get("uncertain")}
    listed = {mid for split in ed.SPLITS for mid in manifest["splits"][split]["uncertainMentionIds"]}
    assert uncertain and listed == uncertain


def test_audit_rejects_a_decoy_that_imitates_another_family(built):
    dataset, _, _, _ = built
    broken = copy.deepcopy(dataset)
    family = next(f for f in broken["families"] if f.get("decoys"))
    other = next(i["id"] for f in broken["families"] if f["id"] != family["id"] for i in f["ingredients"])
    family["decoys"][0][2] = other
    errors, _ = ed.audit(broken, *rebuild(broken))
    assert any("must imitate an ingredient of its own family" in error for error in errors)
