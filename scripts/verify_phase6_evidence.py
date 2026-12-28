"""Verify published Phase 6 development receipts without optional ML or scoring."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify(root=ROOT):
    evidence = root / "docs/evaluation/phase6"
    published = evidence / "results-v1"
    manifest = json.loads((published / "publication-manifest.json").read_text())
    checked = 0
    for directory, files in ((published, manifest["files"]), (root / "docs/evidence/phase6", manifest["figures"])):
        for name, digest in files.items():
            target = (directory / name).resolve()
            if not target.is_relative_to(directory.resolve()) or hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise ValueError("Published evidence differs: " + name)
            checked += 1
    data = evidence / "matching-development-v1/dataset.json"
    dm = json.loads(data.with_name("manifest.json").read_text())
    assert hashlib.sha256(data.read_bytes()).hexdigest() == dm["datasetSha256"]
    assert dm["productionActivation"] == "WITHHELD"
    matching = json.loads((published / "matching/report.json").read_text())
    predictions = json.loads((published / "matching/predictions.json").read_text())
    assert matching["datasetSha256"] == dm["datasetSha256"]
    truth = predictions["expected"]
    for name, rows in predictions["predicted"].items():
        method = matching["methods"][name]
        assert len(rows) == len(truth) == method["names"]
        assert sum(a == b for a, b in zip(rows, truth, strict=True)) == method["namesCorrect"]
        assert abs(method["nameAccuracy"] - method["namesCorrect"] / len(rows)) < 1e-12
    vision = json.loads((published / "vision/report.json").read_text())
    for method in vision["methods"].values():
        matrix = method["knownConfusion"]
        total = sum(sum(row) for row in matrix)
        assert total == 1190
        assert abs(method["knownAccuracy"] - sum(row[i] for i, row in enumerate(matrix)) / total) < 1e-12
        for rejection in method["rejectionComparisons"]:
            assert rejection["unknownTotal"] == 619
            assert rejection["unknownAccepted"] <= int(619 * rejection["cap"])
            assert rejection["knownAccepted"] <= total
            assert rejection["correctWhenAccepted"] <= rejection["knownAccepted"]
    for report in (matching, vision):
        assert report["productionActivation"] == "WITHHELD"
    supplemental = evidence / "supplement-v1"
    extra = json.loads((supplemental / "manifest.json").read_text())
    for name, digest in extra["files"].items():
        target = (supplemental / name).resolve()
        assert target.is_relative_to(supplemental.resolve())
        assert hashlib.sha256(target.read_bytes()).hexdigest() == digest
        checked += 1
    conservative = json.loads((supplemental / "matching-calibration/report.json").read_text())
    for method in conservative["methods"].values():
        assert method["weightsChanged"] is False
        assert method["unknownAccepted"] <= int(method["unknownTotal"] * .02)
    classical = json.loads((supplemental / "classical-vision/report.json").read_text())
    assert classical["converged"] is True
    assert max(classical["actualIterations"]) < classical["maxIterations"]
    original = json.loads((evidence / "original-matching-development-v1.json").read_text())
    assert original["productionActivation"] == "WITHHELD"
    for method in original["methods"].values():
        assert method["weightsChanged"] is False and method["thresholdsChanged"] is False
        assert method["names"] == 308
        assert method["namesCorrect"] == method["knownCorrect"] + method["unknownTotal"] - method["unknownAccepted"]
        assert abs(method["nameAccuracy"] - method["namesCorrect"] / method["names"]) < 1e-12
    return {"hashedPublishedFiles": checked, "matchingMethodsReconciled": len(matching["methods"]),
            "visionMethodsReconciled": len(vision["methods"]), "protectedScoringExecuted": False}


if __name__ == "__main__":
    print(json.dumps(verify()))
