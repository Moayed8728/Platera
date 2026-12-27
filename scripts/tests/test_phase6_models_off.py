"""The live service runs without any neural model until the project lead's written decision says otherwise."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERVICE = ROOT / "ai-service"
REASON = "A model may only go live after it met every rule of docs/evaluation/phase6/PROTOCOL.md and the project lead decided so in writing."


def test_the_running_service_loads_no_model_code():
    code = ("import json, sys; from app.main import create_app; create_app(); "
            "print(json.dumps([n for n in sys.modules if n.split('.')[0] in ('torch', 'torchvision', 'onnxruntime', 'transformers', 'tensorflow') "
            "or n == 'app.matching']))")
    found = subprocess.run([sys.executable, "-c", code], cwd=SERVICE, capture_output=True, text=True, timeout=60, check=True,
                           env={**__import__("os").environ, "COGNITIVE_SERVICE_TOKEN": "local-test-token-for-phase-six-checks"})
    assert json.loads(found.stdout.splitlines()[-1]) == [], REASON


def test_no_live_module_refers_to_the_matcher_or_a_model_file():
    for path in (SERVICE / "app").glob("*.py"):
        if path.name != "matching.py":
            assert not re.search(r"app\.matching|NeuralMatcher|\.pt\b|\.onnx\b|safetensors", path.read_text(encoding="utf-8")), f"{path.name}: {REASON}"


def test_the_service_image_contains_no_model_files():
    copied = [line for line in (SERVICE / "Dockerfile").read_text(encoding="utf-8").splitlines() if line.startswith("COPY")]
    assert copied and not any(re.search(r"models|training|artifacts|\s\.\s", line) for line in copied), REASON


def test_every_recorded_decision_still_keeps_its_model_off():
    results = json.loads((ROOT / "docs/evaluation/phase5/final-results.json").read_text(encoding="utf-8"))
    assert {name: item["recommendation"] for name, item in results["decisions"].items()} == dict.fromkeys(("ann", "dnn", "cnn"), "KEEP_OFF")
