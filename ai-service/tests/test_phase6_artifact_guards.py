"""Offline Phase 6 development boundaries; no optional ML dependencies/downloads."""
import copy
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

EXPERIMENTS = Path(__file__).resolve().parents[1] / "experiments/phase6"


def load(name):
    spec = importlib.util.spec_from_file_location("phase6_" + name, EXPERIMENTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_synthetic_dataset_reproducibility_and_leakage_rejection():
    module = load("data")
    data = module.build()
    assert data == module.build()
    assert module.validate(data)["rows"] == 1535
    assert {r["split"] for r in data["rows"]} == {"train", "validation"}
    broken = copy.deepcopy(data)
    broken["rows"].append(broken["rows"][0])
    with pytest.raises(ValueError, match="Duplicate"):
        module.validate(broken)
    broken = copy.deepcopy(data)
    broken["rows"][0]["split"] = "test"
    with pytest.raises(ValueError, match="Only disclosed"):
        module.validate(broken)
    broken = copy.deepcopy(data)
    first = next(r for r in broken["rows"] if r["label"] is not None)
    same = dict(first, text="new independent wording", split="validation" if first["split"] == "train" else "train")
    broken["rows"].append(same)
    with pytest.raises(ValueError, match="leakage"):
        module.validate(broken)


def test_numeric_head_checksums_finiteness_and_shapes(tmp_path):
    head = load("head").VerifiedHead
    data = {"featureVersion": "phase6-e5-lexical-v1", "productionActivation": "WITHHELD",
            "mean": [0.0], "scale": [1.0],
            "layers": [{"weight": [[1.0]], "bias": [0.0]}, {"weight": [[1.0]], "bias": [0.0]}]}
    path = tmp_path / "head.json"

    def save():
        path.write_text(json.dumps(data))
        return hashlib.sha256(path.read_bytes()).hexdigest()

    digest = save()
    assert head(path, digest).score([0]) == .5
    with pytest.raises(ValueError, match="Untrusted"):
        head(path, "0" * 64)
    with pytest.raises(ValueError, match="Invalid feature"):
        head(path, digest).score([float("nan")])
    data["scale"] = [0]
    with pytest.raises(ValueError, match="normalization"):
        head(path, save())
    data["scale"] = [1]
    data["layers"][0]["weight"] = [[float("inf")]]
    with pytest.raises(ValueError, match="Nonfinite"):
        head(path, save())


def test_candidate_default_refuses_before_importing_optional_ml(monkeypatch):
    monkeypatch.setitem(sys.modules, "head", load("head"))
    module = load("candidates")
    with pytest.raises(ValueError, match="WITHHELD"):
        module.SemanticCandidate("does-not-exist", "0" * 64, None)
    with pytest.raises(ValueError, match="WITHHELD"):
        module.VisionCandidate("invalid", "missing", "0", "missing", "0", 1, .99)
