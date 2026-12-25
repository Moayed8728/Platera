"""CPU and tamper regression checks for the reviewed v3 candidate loader."""
import io
from pathlib import Path
import shutil
import tempfile
import unittest

from PIL import Image

from ood_gate_v3_review import load_photo_calibrated_gate, ROOT


class ReviewCandidateChecks(unittest.TestCase):
    def test_load_and_abstention_on_generated_bytes(self):
        candidate = load_photo_calibrated_gate(ROOT / "ai-service/models/cnn-ood-gate-v3")
        payload = io.BytesIO()
        Image.new("RGB", (128, 128), (53, 91, 96)).save(payload, "PNG")
        self.assertIsNone(candidate.predict(payload.getvalue()).label)
        self.assertIsNone(candidate.model.predict(payload.getvalue()).label)

    def test_final_scorer_loads_v3_without_opening_any_photo(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        from cnn_final_evaluation import load_model
        model, predict, force = load_model(ROOT / "ai-service/models/cnn-ood-gate-v3",
                                          {"manifestFile": "ood-gate-v3-review-manifest.json"})
        payload = io.BytesIO()
        Image.new("RGB", (128, 128), (53, 91, 96)).save(payload, "PNG")
        self.assertEqual(model.version, "cog-006-ood-gate-v3")
        self.assertIsNone(predict(payload.getvalue()))
        self.assertIn(force(payload.getvalue()), model.classes)

    def test_modified_evidence_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder)
            for name in ("gate.json", "report.json", "ood-gate-v3-review-manifest.json"):
                shutil.copy(ROOT / "ai-service/models/cnn-ood-gate-v3" / name, destination / name)
            with (destination / "gate.json").open("ab") as stream:
                stream.write(b" ")
            with self.assertRaisesRegex(ValueError, "checksum"):
                load_photo_calibrated_gate(destination)


if __name__ == "__main__":
    unittest.main()
