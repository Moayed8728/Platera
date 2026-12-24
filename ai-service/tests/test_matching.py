import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest

from app.matching import FEATURE_COUNT, FEATURE_VERSION, ModelUnavailable, NeuralMatcher, pair_features


BUNDLE = Path(__file__).parents[1] / "models/matching-v0.1/experiment"


@pytest.fixture(params=["ann", "dnn"])
def trained(request):
    manifest = json.loads((BUNDLE / "manifest.json").read_text())
    entry = manifest["models"][request.param]
    return NeuralMatcher.load(BUNDLE / entry["json"], entry["sha256"])


def test_trained_artifact_checksums_and_evidence():
    manifest = json.loads((BUNDLE / "manifest.json").read_text())
    report = json.loads((BUNDLE / "report.json").read_text())
    assert hashlib.sha256((BUNDLE / "report.json").read_bytes()).hexdigest() == manifest["reportSha256"]
    assert report["testScored"] is False
    assert report["preliminary"] is True
    for name, entry in manifest["models"].items():
        assert hashlib.sha256((BUNDLE / entry["checkpoint"]).read_bytes()).hexdigest() == entry["checkpointSha256"]
        details = report["models"][name]
        assert details["maxExportProbabilityError"] < 0.00001
        assert details["trainingCurve"]
        assert details["bestEpoch"] <= len(details["trainingCurve"])


def test_cpu_export_loads_without_training_library(trained):
    score = trained.score("broccoli florets", "broccoli")
    assert 0 <= score <= 1
    assert trained.score("broccoli florets", "broccoli") == score


def test_neural_proposal_always_requires_symbolic_validation(trained):
    proposal = replace(trained, threshold=0.00001, minimum_margin=0).propose("broccoli", [("broccoli-id", "broccoli")])
    assert proposal.outcome == "CANDIDATE_REQUIRES_VALIDATION"
    assert proposal.requires_symbolic_validation


def test_equal_candidates_are_uncertain(trained):
    proposal = trained.propose("broccoli", [("one", "broccoli"), ("two", "broccoli")])
    assert proposal.outcome == "UNCERTAIN"
    assert proposal.candidate_id is None


def test_empty_candidates_explicit(trained):
    assert trained.propose("broccoli", []).outcome == "NO_CANDIDATES"


@pytest.mark.parametrize("mention", ["", " ", "x" * 501, None])
def test_input_bounds(trained, mention):
    with pytest.raises(ValueError):
        trained.score(mention, "broccoli")


def test_candidate_bounds(trained):
    with pytest.raises(ValueError):
        trained.propose("broccoli", [("same", "broccoli"), ("same", "cauliflower")])
    with pytest.raises(ValueError):
        trained.propose("broccoli", [(str(i), "broccoli") for i in range(101)])


def test_missing_and_modified_exports_fail_explicitly(tmp_path):
    with pytest.raises(ModelUnavailable):
        NeuralMatcher.load(tmp_path / "missing.json", "0" * 64)
    path = tmp_path / "bad.json"
    path.write_text("{}")
    with pytest.raises(ModelUnavailable):
        NeuralMatcher.load(path, "0" * 64)
    with pytest.raises(ModelUnavailable):
        NeuralMatcher.load(path, hashlib.sha256(path.read_bytes()).hexdigest())


@pytest.mark.parametrize("field,value", [
    ("featureVersion", "unknown"), ("threshold", -1), ("minimumMargin", 2),
    ("scale", [0] * FEATURE_COUNT), ("mean", [float("nan")] * FEATURE_COUNT),
    ("layers", []),
])
def test_invalid_numeric_export_cannot_load(field, value, tmp_path):
    original = json.loads((BUNDLE / "ann.json").read_text())
    original[field] = value
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(original))
    with pytest.raises(ModelUnavailable):
        NeuralMatcher.load(path, hashlib.sha256(path.read_bytes()).hexdigest())


def test_features_are_relational_not_dataset_ids():
    expected = pair_features("fresh broccoli 250 g", "broccoli")
    assert len(expected) == FEATURE_COUNT
    assert expected[:3] == [0.0, 1.0, 0.25]
    assert FEATURE_VERSION == "relational-11-extra-hash512-v1"
    assert expected == pair_features("fresh broccoli 250 g", "broccoli")
