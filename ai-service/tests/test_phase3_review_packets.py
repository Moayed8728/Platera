import csv
import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from review.audit_cnn_metadata import summarize
from review.prepare_annotation import FIELDS, collect, prepare
from review.propose_cnn_splits import propose


def test_metadata_detects_published_split_leakage_without_image_access():
    folders = [{"id": "a", "name": "Dataset"}, {"id": "b", "name": "Train data", "parent_id": "a"},
               {"id": "c", "name": "Test data", "parent_id": "a"},
               {"id": "d", "name": "Potato", "parent_id": "b"}, {"id": "e", "name": "Potato", "parent_id": "c"}]
    files = [{"id": str(i), "folder_id": folder, "filename": "image.jpg", "size": 5, "status": "COMPLETED",
              "content_details": {"size": 5, "sha256_hash": "a" * 64, "content_type": "image/jpeg"}}
             for i, folder in enumerate(("d", "e"))]
    dataset = {"id": "chv7dmvtfm", "version": 1, "name": "Fixture", "size": 10, "files": files,
               "data_licence": {"short_name": "CC BY 4.0"}}
    result = summarize(dataset, folders)
    assert result["fileEntries"] == 2 and result["excessIdenticalEntries"] == 1
    assert result["duplicateGroupsAcrossPublishedTrainTest"] == 1
    assert result["imageBytesDownloaded"] == 0 and result["compressedArchiveBytes"] is None
    dataset["size"] = 11
    with pytest.raises(ValueError, match="total"):
        summarize(dataset, folders)


def test_annotation_batches_are_unlabelled_and_collector_rejects_unfinished(tmp_path):
    dataset = {"dataset": "fixture", "version": "test", "families": [{"id": "f", "ingredients": [
        {"id": "broccoli", "canonical": "broccoli", "mentions": [["brokoli", "alias"]]}]}],
        "unknownGroups": [{"id": "u", "mentions": [["dish soap", "unknown"]]}]}
    output = tmp_path / "packet"
    report = prepare(dataset, output, batch_size=1)
    template = json.loads((output / "blind-template.json").read_text())
    assert report["mentions"] == 2 and report["batches"] == 2
    assert not template["labels"] and not template["notes"]
    assert all(set(row) == {"id", "text"} for row in template["mentions"])
    batches = sorted(output.glob("batch-*.csv"))
    with pytest.raises(ValueError, match="unfinished"):
        collect(template, batches)
    # Synthetic test double only, never independent human annotation evidence.
    for batch in batches:
        with batch.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        rows[0].update(label="null", uncertain="no")
        with batch.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, FIELDS)
            writer.writeheader()
            writer.writerows(rows)
    result = collect(template, batches)
    assert len(result["labels"]) == 2 and set(result["labels"].values()) == {None}
    with pytest.raises(ValueError, match="Incomplete"):
        collect(template, batches[:1])
    with pytest.raises(ValueError, match="duplicate"):
        collect(template, batches + batches)
    with pytest.raises(ValueError, match="overwrite"):
        prepare(dataset, output)


def test_review_schema_requires_confirmation_and_forbids_image_safety_claims():
    root = Path(__file__).resolve().parents[2]
    schema = json.loads((root / "docs/contracts/phase3-review.schema.json").read_text())
    fixture = json.loads((root / "docs/contracts/fixtures/phase3-review.json").read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    validator.validate(fixture)
    for modify in (
        lambda f: f["proposedRecognition"].update(requiresConfirmation=False),
        lambda f: f["proposedRecognition"].update(quantity="250"),
        lambda f: f["proposedRecognition"].update(allergenFree=True),
        lambda f: f["unknownRecognition"].update(ingredientId=f["confirmation"]["ingredientId"]),
        lambda f: f["confirmation"].update(quantity="0"),
        lambda f: f["confirmation"].update(quantity="0.5", unit="EACH"),
        lambda f: f["confirmation"].update(userConfirmed=False),
        lambda f: f["confirmation"].update(ownerId="forged"),
    ):
        invalid = copy.deepcopy(fixture)
        modify(invalid)
        assert list(validator.iter_errors(invalid))
    # Null and reviewed empty are representable distinctly; neither is inferred from an image.
    reviewed = copy.deepcopy(fixture)
    reviewed["safetyFact"]["completeAllergens"] = []
    validator.validate(reviewed)


def test_proposed_image_partitions_keep_transitive_components_and_quarantine_mixed_labels():
    rows = [dict(sha256=str(index), label=label, similarityComponent=index, pixelHash=str(index))
            for index, label in enumerate(("carrot", "carrot", "carrot", "garlic", "ginger", "carrot"))]
    # 0 → 1 → 2 is transitive at distance six. 3 and 4 are a cross-class collision.
    hashes = dict(zip(map(str, range(6)), (0, 63, 4095, (1 << 64) - 1, (1 << 64) - 2, (1 << 32) - 1)))
    summary, splits, quarantine = propose(rows, hashes, "synthetic-check")
    assert {row["sha256"] for row in quarantine} == {"3", "4"}
    assert any({"0", "1", "2"} <= {row["sha256"] for row in group} for group in splits.values())
    assert summary["trainingAuthorized"] is False
    assert propose(list(reversed(rows)), hashes, "synthetic-check") == (summary, splits, quarantine)
