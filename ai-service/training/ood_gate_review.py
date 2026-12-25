"""Load the CNN revision-2 candidate for offline independent review."""
import hashlib
import json
from pathlib import Path

from cnn import CameraClassifier
from ood_gate import OodGate

REVIEW_MANIFEST = "ood-gate-v2-review-manifest.json"


def load_review_gate(directory: Path, checkpoint_directory: Path) -> OodGate:
    metadata = json.loads((directory / REVIEW_MANIFEST).read_text(encoding="utf-8"))
    evidence = {}
    for name in ("ood-gate-v1.json", "ood-gate-v2-report.json"):
        content = (directory / name).read_bytes()
        if hashlib.sha256(content).hexdigest() != metadata["evidenceSha256"][name]:
            raise ValueError("CNN candidate evidence changed")
        evidence[name] = json.loads(content)
    parameters = evidence["ood-gate-v1.json"]
    report = evidence["ood-gate-v2-report.json"]
    checkpoint = checkpoint_directory / "cnn.pt"
    if (metadata["productionActivation"] != "WITHHELD"
            or metadata["modelVersion"] != report["version"]
            or metadata["confidenceFloor"] != report["confidenceFloor"]
            or metadata["evidenceSha256"]["ood-gate-v1.json"] != report["frozenGateSha256"]
            or len({metadata["checkpointSha256"], parameters["checkpointSha256"], report["checkpointSha256"],
                    hashlib.sha256(checkpoint.read_bytes()).hexdigest()}) != 1
            or report["developmentScreenPassed"] is not True
            or report["protectedKnownTestScored"] is not False or report["protectedOodScored"] is not False):
        raise ValueError("CNN candidate and review manifest disagree")
    checkpoint_manifest = (checkpoint_directory / "manifest.json").read_bytes()
    if hashlib.sha256(checkpoint_manifest).hexdigest() != metadata["checkpointManifestSha256"]:
        raise ValueError("CNN class order or preprocessing manifest changed")
    model = CameraClassifier.load(checkpoint_directory, "cpu")
    if not model.rejection_pending:
        raise ValueError("Expected the production checkpoint to default to abstention")
    return OodGate(model, {**parameters, "version": metadata["modelVersion"],
                           "confidenceFloor": metadata["confidenceFloor"]})
