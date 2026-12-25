"""The committed model evidence stays consistent, and the verifier notices when it does not."""
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import verify_model_evidence as evidence  # noqa: E402


def failures():
    return [name for checks in (evidence.matching_checks, evidence.cnn_checks) for name, passed in checks() if not passed]


def test_committed_evidence_is_consistent():
    assert failures() == []


@pytest.mark.parametrize("file, old, new, expected", [
    ("cnn-mendeley-known-v1/rejection-cpu-replay.json", '"unknownGroupsAccepted": 66', '"unknownGroupsAccepted": 6',
     "CPU replay"),
    ("cnn-mendeley-known-v1/report.json", '"testScored": false', '"testScored": true', "not scored"),
    ("cnn-mendeley-known-v1/report.json", '"accuracy": 0.97', '"accuracy": 0.99', "confusion matrix"),
    ("matching-v0.1/experiment/ann.json", "0", "1", "ann export checksum")])
def test_changed_evidence_is_reported(tmp_path, monkeypatch, file, old, new, expected):
    shutil.copytree(evidence.MODELS, tmp_path / "models")
    monkeypatch.setattr(evidence, "MODELS", tmp_path / "models")
    path = tmp_path / "models" / file
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")
    assert any(expected in name for name in failures())


def test_metrics_and_interval_match_worked_examples():
    confusion = {"a": {"a": 3, "b": 1}, "b": {"a": 1, "b": 5}}
    accuracy, macro = evidence.class_metrics(confusion, ["a", "b"])
    assert accuracy == pytest.approx(0.8) and macro == pytest.approx((0.75 + 10 / 12) / 2)
    low, high = evidence.wilson(5, 10)
    assert low == pytest.approx(0.2366, abs=1e-4) and high == pytest.approx(0.7634, abs=1e-4)
