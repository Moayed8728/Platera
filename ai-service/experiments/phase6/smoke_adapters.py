"""Exercise frozen-method adapters on one synthetic text/TRAIN photo, never accuracy."""
import argparse
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from data import write
from predict import verified_bundle, matching, vision, nlp


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.exists():
        p.error("Refusing to overwrite evidence")
    verified_bundle(args.bundle)
    import torch
    torch.set_num_threads(4)
    root = Path(__file__).resolve().parents[3]
    member = json.loads(Path("C:/Platera-review/mendeley-v1-split-proposal/memberships.json").read_text())["train"][0]
    image = Path("C:/Platera-review/mendeley-v1") / (member["sha256"] + ".jpg")
    assert hashlib.sha256(image.read_bytes()).hexdigest() == member["sha256"]
    results = []
    inputs = {"matching": {"id": "synthetic-smoke", "text": "brokoli segar 250g"},
              "nlp": {"id": "synthetic-smoke", "text": "Bajet RM30 untuk dua orang; tanpa brokoli"},
              "vision": {"id": "train-smoke", "file": str(image)}}
    for study, constructor, methods in (
        ("matching", matching, ("exact", "alias", "rapidfuzz", "embedding", "logistic", "ann-20261229", "dnn-20261228",
                                "ann-20261229-risk2-v1", "dnn-20261228-risk2-v1")),
        ("vision", vision, ("colour-texture", "phase5-cnn-gate-v3", "custom-improved", "mobilenetv3", "efficientnet-b0")),
        ("nlp", nlp, ("phase5-english-parser", "english-malay-parser")),
    ):
        for method in methods:
            options = SimpleNamespace(method=method, device="cpu", cache=root / "artifacts/phase6/e5-cache")
            run = constructor(options, args.bundle)
            result = run(inputs[study])
            assert "answer" in result
            if study == "vision":
                from vision_data import CLASSES
                assert result["answer"] in (*CLASSES, "unknown") and result["forced"] in CLASSES
            if study == "nlp" and method == "english-malay-parser":
                assert result["answer"]["fields"]["excluded_ingredients"] == ["broccoli"]
            results.append({"study": study, "method": method, "passed": True})
            print(study, method, "adapter OK", flush=True)
            del run
    write(args.out, {"scope": "Adapter smoke only; one synthetic request and one original TRAIN photo; no accuracy claim or protected inputs",
          "productionActivation": "WITHHELD", "bundleManifestSha256": hashlib.sha256((args.bundle / "BUNDLE-MANIFEST.json").read_bytes()).hexdigest(),
          "checks": results, "passed": len(results)})


if __name__ == "__main__":
    main()
