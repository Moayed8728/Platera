"""Check saved public development metrics and hashes; never run model experiments."""
import importlib.util
from pathlib import Path


def test_phase6_receipts_reconcile():
    spec = importlib.util.spec_from_file_location("phase6_verify", Path(__file__).resolve().parents[1] / "verify_phase6_evidence.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    report = module.verify()
    assert report["matchingMethodsReconciled"] == 9
    assert report["visionMethodsReconciled"] == 4
    assert report["protectedScoringExecuted"] is False
