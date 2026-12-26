"""Frozen artifact smoke tests using only synthetic input and committed metadata."""

import hashlib
import json
from pathlib import Path

import pytest

from app.matching import NeuralMatcher


MODELS = Path(__file__).resolve().parents[1] / "models"


@pytest.mark.parametrize("family", ["ann", "dnn"])
def test_matching_export_can_propose_but_requires_symbolic_validation(family):
    root = MODELS / "matching-v0.1/experiment"
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    entry = manifest["models"][family]
    model = NeuralMatcher.load(root / entry["json"], entry["sha256"])
    proposal = model.propose("tomato", [("test-tomato", "tomato")])
    assert manifest["productionActivation"].startswith("WITHHELD")
    assert proposal.requires_symbolic_validation is True
    assert 0 <= proposal.score <= 1


def test_cnn_v3_manifest_links_checkpoint_and_gate_without_opening_any_photo():
    root = MODELS / "cnn-ood-gate-v3"
    candidate = json.loads((root / "ood-gate-v3-review-manifest.json").read_text(encoding="utf-8"))
    assert candidate["productionActivation"] == "WITHHELD"
    assert 0 < candidate["confidenceFloor"] <= 1
    checkpoint = root / candidate["originalCheckpointDirectory"] / "cnn.pt"
    assert hashlib.sha256(checkpoint.read_bytes()).hexdigest() == candidate["checkpointSha256"]
    for name, checksum in candidate["evidenceSha256"].items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == checksum
