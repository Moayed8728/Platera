"""Show whether the declared final tests may run yet (EVAL-002, protocol EVAL-1). Standard library only.

    python scripts/final_test_gate.py

The rules are in docs/evaluation/FINAL_TEST_PROTOCOL.md and the frozen values in final-test-protocol.json. The scorers
refuse to open a held-out set while a condition is open. This guards against mistakes; it cannot prove that the people
named in the file gave their acceptance.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROTOCOL = ROOT / "docs" / "evaluation" / "final-test-protocol.json"


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(protocol, study):
    """Identifies the exact rules and frozen values of one study. Any later change needs a new acceptance."""
    rules = {"protocol": protocol["protocol"], study: protocol[study]}
    return hashlib.sha256(json.dumps(rules, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def people_conditions(protocol, study):
    current = digest(protocol, study)
    signed = protocol["signatures"][study]
    problems = []
    for role in ("evaluationOwner", "projectLead"):
        entry = signed[role]
        if not (entry["acceptedOn"] and entry["record"]):
            problems.append(f"{entry['name']} has not accepted the protocol")
        elif entry["acceptedSha256"] != current:
            problems.append(f"{entry['name']} accepted a different version of the protocol")
    if not (signed["runAuthorizedOn"] and signed["runAuthorizationRecord"]):
        problems.append("the project lead has not authorised the Phase 5 run")
    return problems


def scorer_conditions(study):
    """The scoring code is part of what was accepted. It is read next to this file, wherever the data is."""
    return [f"{name} differs from the scoring code in the protocol" for name, value in study["scorerSha256"].items()
            if not (ROOT / name).is_file() or sha(ROOT / name) != value]


def unset(values, names):
    return [f"{name} is not frozen yet" for name in names if not values[name]]


def matching_conditions(protocol, root=ROOT):
    study = protocol["matching"]
    problems = unset(study, ("datasetDirectory", "splitSha256", "neuralDirectory", "neuralManifestSha256", "resultFile"))
    if study["datasetDirectory"]:
        folder = root / study["datasetDirectory"]
        if not (folder / "review.json").is_file() or not load(folder / "dataset.json")["status"].startswith("HUMAN_REVIEWED"):
            problems.append("the dataset is missing here or is not a human-reviewed release")
        elif study["splitSha256"]:
            splits = {name: entry["sha256"] for name, entry in load(folder / "splits.json")["splits"].items()}
            if splits != study["splitSha256"]:
                problems.append("the dataset splits differ from the frozen hashes")
    if study["neuralDirectory"] and study["neuralManifestSha256"]:
        folder = root / study["neuralDirectory"]
        if not (folder / "manifest.json").is_file() or sha(folder / "manifest.json") != study["neuralManifestSha256"]:
            problems.append("the neural models are missing here or differ from the frozen hash")
        else:
            report = load(folder / "report.json")
            if (sha(folder / "report.json") != load(folder / "manifest.json")["reportSha256"]
                    or report["splitSha256"] != study["splitSha256"] or report["testScored"] is not False):
                problems.append("the neural models were not trained on the frozen splits with the test closed")
    if study["resultFile"] and (root / study["resultFile"]).exists():
        problems.append("the test was already scored once")
    return problems + scorer_conditions(study) + people_conditions(protocol, "matching")


def image_conditions(protocol, root=ROOT):
    study = protocol["image"]
    problems = unset(study, ("modelDirectory", "manifestSha256", "oodManifest", "oodManifestSha256", "resultFile"))
    for path, value, label in (
            (f"{study['modelDirectory']}/{study['manifestFile']}", study["manifestSha256"], "the image model"),
            (study["oodManifest"], study["oodManifestSha256"], "the unknown-image set")):
        if value and (not (root / path).is_file() or sha(root / path) != value):
            problems.append(f"{label} differs from the frozen hash")
    problems += [f"Omar Elnamla has not personally confirmed: {text}"
                 for text, record in protocol["signatures"]["image"]["personalConfirmations"].items() if not record]
    if study["resultFile"] and (root / study["resultFile"]).exists():
        problems.append("the test was already scored once")
    return problems + scorer_conditions(study) + people_conditions(protocol, "image")


def main():
    protocol = load(PROTOCOL)
    for study, conditions in (("matching", matching_conditions), ("image", image_conditions)):
        problems = conditions(protocol)
        print(f"{study}: {'OPEN, may be scored once' if not problems else 'CLOSED'}  (sha256 to accept: {digest(protocol, study)})")
        for problem in problems:
            print(f"  - {problem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
