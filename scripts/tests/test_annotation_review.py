"""Annotation progress, comparison and release. Every sheet here is simulated; none is a human annotation."""
import copy
import csv
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "ai-service" / "review"))
import annotation_review as ar  # noqa: E402
import evaluation_data as ed  # noqa: E402
import prepare_annotation  # noqa: E402

DATASET = json.loads((ed.DEFAULT_DIR / "dataset.json").read_text(encoding="utf-8"))
BY_TEXT = {row["text"]: ed.opaque_id(row["id"]) for row in ed.items(DATASET)}


def sheet(name, changes=(), uncertain=()):
    labels = dict(ed.current_labels(DATASET)["labels"])
    labels.update({BY_TEXT[text]: label for text, label in dict(changes).items()})
    return {"annotator": name, "dataset": DATASET["dataset"], "version": DATASET["version"], "labels": labels,
            "notes": {BY_TEXT[text]: {"uncertain": True, "text": "simulated doubt"} for text in uncertain},
            "humanAcceptanceAndBlindness": "SIMULATED"}


def attestation():
    value = ar.blank_attestation()
    for index, role in enumerate(("annotatorA", "annotatorB", "adjudicator")):
        value[role].update(name=f"Simulated person {index}", completedOn="2026-12-30")
    for role in ("annotatorA", "annotatorB"):
        value[role].update(sawDatasetLabelsBefore=role == "annotatorA", sawModelOutputsBefore=False,
                           usedAiToChooseLabels=False)
    value["annotatorB"]["acceptedRoleOn"] = "2026-12-28"
    return value


def decide(rows, decisions):
    rows = copy.deepcopy(rows)
    for row in rows:
        decision, kind = decisions[row["mention"]]
        row.update(decision=decision, kind=kind, rationale="simulated", adjudicator="Simulated person 2",
                   date="2026-12-30")
    return rows


A = {"ketchup": None, "garlic bread": "garlic"}
B = {"ketchup": None, "mutton shoulder": None}
DECISIONS = {"ketchup": ("null", "category-difference"), "garlic bread": ("null", ""),
             "mutton shoulder": ("lamb-shoulder", ""), "onion": ("shallot", "")}


def test_status_counts_finished_rows_and_explains_problems(tmp_path):
    package = tmp_path / "annotator-A"
    prepare_annotation.prepare(DATASET, package, "A")
    lines, problems = ar.status(package)
    assert lines[-1] == "Total: 0/212 finished" and len(problems) == 212

    batch = package / "batch-01.csv"
    rows = ar.read_csv(batch, ar.SHEET_FIELDS)
    for row in rows:
        row.update(label="null", uncertain="no")
    rows[0]["label"] = "unicorn"
    rows[1]["uncertain"] = "yes"
    rows[2]["mention"] = "edited"
    with batch.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, ar.SHEET_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    lines, problems = ar.status(package)
    assert lines[0] == "batch-01.csv: 27/30 finished"
    assert "not in vocabulary" in problems[0] and "explain" in problems[1] and "was changed" in problems[2]
    assert ar.main(["status", str(package)]) == 1

    batch.write_text("id;mention;label;uncertain;notes\n", encoding="utf-8")
    assert ar.main(["status", str(package)]) == 1


def test_compare_reports_agreement_with_and_without_items_the_guidelines_give_away():
    report, rows = ar.compare(sheet("A", A), sheet("B", B, uncertain=["onion"]), DATASET)
    before = report["beforeAdjudication"]
    assert before["allItems"]["items"] == 212 and before["allItems"]["agreed"] == 210
    assert before["excludingItemsNamedInGuidelines"]["items"] == 212 - report["itemsNamedInGuidelines"]
    assert report["itemsNamedInGuidelines"] > 0
    assert BY_TEXT["chicken nuggets"] in ar.named_in_guidelines(DATASET)
    assert before["alsoExcludingExactVocabularyNames"]["items"] < before["excludingItemsNamedInGuidelines"]["items"]
    assert {row["mention"]: row["reason"] for row in rows} == {
        "ketchup": "BOTH_DIFFER_FROM_DATASET", "garlic bread": "DISAGREE", "mutton shoulder": "DISAGREE",
        "onion": "UNCERTAIN"}
    assert all(row["decision"] == "" for row in rows)


def test_the_ai_draft_and_unsuitable_sheets_are_refused():
    with pytest.raises(ValueError, match="AI-assisted draft"):
        ar.compare(ed.current_labels(DATASET), sheet("B"), DATASET)
    with pytest.raises(ValueError, match="different annotators"):
        ar.compare(sheet("A"), sheet("A"), DATASET)
    incomplete = sheet("B")
    incomplete["labels"].popitem()
    with pytest.raises(ValueError, match="incomplete"):
        ar.compare(sheet("A"), incomplete, DATASET)
    with pytest.raises(ValueError, match="another dataset version"):
        ar.compare(sheet("A"), {**sheet("B"), "version": "0.1.0"}, DATASET)


def test_release_applies_decisions_and_keeps_split_membership(tmp_path, capsys):
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    first.write_text(ed.render(sheet("A", A)), encoding="utf-8")
    second.write_text(ed.render(sheet("B", B, uncertain=["onion"])), encoding="utf-8")
    review, out = tmp_path / "review", tmp_path / "v0.3"
    assert ar.main(["compare", str(first), str(second), "--out", str(review)]) == 0
    command = ["release", "--review", str(review), "--version", "0.3.0", "--out", str(out)]
    assert ar.main(command) == 1 and "attestation" in capsys.readouterr().err.lower()
    assert not out.exists()

    (review / "attestation.json").write_text(ed.render(attestation()), encoding="utf-8")
    assert ar.main(command) == 1 and "needs a decision" in capsys.readouterr().err
    rows = decide(ar.read_csv(review / "adjudication.csv", ar.DECISION_FIELDS), DECISIONS)
    with (review / "adjudication.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, ar.DECISION_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    assert ar.main(command) == 0

    released = json.loads((out / "dataset.json").read_text(encoding="utf-8"))
    labels = {row["text"]: row for row in ed.items(released)}
    assert len(labels) == 212 and released["version"] == "0.3.0"
    assert labels["ketchup"]["label"] is None and labels["ketchup"]["decoyFor"] == "tomato-sauce"
    assert labels["onion"]["label"] == "shallot" and labels["onion"]["uncertain"] == "simulated"
    assert labels["mutton shoulder"]["label"] == "lamb-shoulder" and labels["garlic bread"]["label"] is None
    old = ed.build_manifest(DATASET)["splits"]
    new = json.loads((out / "splits.json").read_text(encoding="utf-8"))["splits"]
    assert all(old[split]["families"] == new[split]["families"] for split in ed.SPLITS)
    changes = json.loads((out / "review.json").read_text(encoding="utf-8"))["labelChanges"]
    assert {row["mention"] for row in changes} == {"ketchup", "onion"}
    assert ed.main(["--dir", str(out), "check"]) == 0
    assert ar.main(command) == 1  # never overwrites a version


@pytest.mark.parametrize("change, message", [
    (lambda a: a["annotatorA"].update(usedAiToChooseLabels=True), "not a human annotation"),
    (lambda a: a["annotatorB"].update(acceptedRoleOn=""), "accepted the role"),
    (lambda a: a["annotatorB"].update(sawModelOutputsBefore=None), "true/false"),
    (lambda a: a["annotatorA"].update(completedOn="soon"), "completion date"),
    (lambda a: a["adjudicator"].update(name="simulated PERSON 0"), "three different people")])
def test_release_needs_a_complete_attestation_from_three_people(change, message):
    first, second = sheet("A", A), sheet("B", B, uncertain=["onion"])
    rows = decide(ar.compare(first, second, DATASET)[1], DECISIONS)
    value = attestation()
    change(value)
    with pytest.raises(ValueError, match=message):
        ar.release(DATASET, first, second, rows, value, "0.3.0")


def test_release_refuses_altered_rows_missing_kinds_and_vocabulary_changes():
    first, second = sheet("A", A), sheet("B", B, uncertain=["onion"])
    rows = decide(ar.compare(first, second, DATASET)[1], DECISIONS)
    with pytest.raises(ValueError, match="does not match"):
        ar.release(DATASET, first, second, rows[1:], attestation(), "0.3.0")
    with pytest.raises(ValueError, match="new version"):
        ar.release(DATASET, first, second, rows, attestation(), "0.2.0")
    for row in rows:
        row["kind"] = ""
    with pytest.raises(ValueError, match="set kind"):
        ar.release(DATASET, first, second, rows, attestation(), "0.3.0")
    with pytest.raises(ValueError, match="vocabulary name"):
        ar.relabel(DATASET, {BY_TEXT["garlic"]: (None, "misleading-name", None)})


def test_a_fixed_assignment_must_place_every_group():
    assignment = ed.assign_groups(DATASET)
    assert ed.assign_groups({**DATASET, "assignment": assignment}) == assignment
    assignment.pop("rice")
    with pytest.raises(ValueError):
        ed.assign_groups({**DATASET, "assignment": assignment})


def test_a_browser_download_is_checked_and_becomes_a_comparable_sheet(tmp_path, capsys):
    answers = sheet("omar-qaid")
    download = {**{key: answers[key] for key in ("annotator", "dataset", "version", "labels")},
                "notes": {BY_TEXT["onion"]: "simulated doubt", BY_TEXT["ketchup"]: "  "}}
    missing = {key: label for key, label in download["labels"].items() if key != BY_TEXT["onion"]}
    path, out = tmp_path / "labels.json", tmp_path / "B.json"
    path.write_text(ed.render({**download, "labels": missing}), encoding="utf-8")
    assert ar.main(["status", str(path)]) == 1
    printed = capsys.readouterr().out
    assert "Total: 211/212" in printed and "(onion): no label yet" in printed
    assert ar.main(["import", str(path), "--out", str(out)]) == 1 and not out.exists()

    path.write_text(ed.render(download), encoding="utf-8")
    assert ar.main(["status", str(path)]) == 0
    assert ar.main(["import", str(path), "--out", str(out)]) == 0
    complete = json.loads(out.read_text(encoding="utf-8"))
    assert complete["notes"] == {BY_TEXT["onion"]: {"uncertain": True, "text": "simulated doubt"}}
    _, rows = ar.compare(sheet("omar-elnamla"), complete, DATASET)
    assert [(row["mention"], row["reason"]) for row in rows] == [("onion", "UNCERTAIN")]
    assert ar.main(["import", str(path), "--out", str(out)]) == 1

    path.write_text(ed.render({**download, "version": "0.1.0"}), encoding="utf-8")
    assert ar.main(["status", str(path)]) == 1
