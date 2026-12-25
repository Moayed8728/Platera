"""Load the frozen CNN v3 calibration artifact for offline review."""
import hashlib
import json
from pathlib import Path

from ood_gate import OodGate
from ood_gate_review import load_review_gate

ROOT = Path(__file__).resolve().parents[2]


def load_photo_calibrated_gate(directory: Path) -> OodGate:
    manifest = json.loads((directory / "ood-gate-v3-review-manifest.json").read_bytes())
    parsed = {}
    for name in ("gate.json", "report.json"):
        content = (directory / name).read_bytes()
        if hashlib.sha256(content).hexdigest() != manifest["evidenceSha256"][name]:
            raise ValueError("CNN v3 evidence checksum changed")
        parsed[name] = json.loads(content)
    original = load_review_gate(ROOT / "docs/evaluation/images/cnn-mendeley-known-v1",
                                ROOT / "ai-service/models/cnn-mendeley-known-v1")
    parameters, report = parsed["gate.json"], parsed["report.json"]
    frozen = {key: value for key, value in parameters.items() if key not in ("version", "confidenceFloor")}
    original_frozen = {key: value for key, value in original.parameters.items()
                       if key not in ("version", "confidenceFloor")}
    if (manifest["version"] != parameters["version"] or parameters["version"] != report["version"]
            or manifest["productionActivation"] != "WITHHELD" or report["productionActivation"] != "WITHHELD"
            or report["developmentScreenPassed"] is not True or not all(report["screen"].values())
            or report["protectedKnownTestScored"] is not False or report["protectedOodScored"] is not False
            or parameters["confidenceFloor"] != report["confidenceFloor"]
            or not 0.995 <= parameters["confidenceFloor"] <= 1.0
            or report["gateSha256"] != manifest["evidenceSha256"]["gate.json"]
            or manifest["checkpointSha256"] != parameters["checkpointSha256"]
            or frozen != original_frozen):
        raise ValueError("CNN v3 evidence and frozen base gate disagree")
    return OodGate(original.model, parameters)
