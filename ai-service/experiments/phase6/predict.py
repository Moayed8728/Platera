"""Isolated blind-input adapter. No labels, training, API activation or scoring.

Only Elnamla runs this on fresh protected inputs AFTER the protocol's one-time
opening. Developers use synthetic/development inputs only. All output is private.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

from data import normalize
from candidates import SemanticCandidate, VisionCandidate, head_scores
from encoder import Encoder

ROOT = Path(__file__).resolve().parents[3]
sys.path.append(str(ROOT / "ai-service"))


def verified_bundle(bundle):
    manifest = json.loads((bundle / "BUNDLE-MANIFEST.json").read_text())
    if manifest["productionActivation"] != "WITHHELD":
        raise ValueError("Only isolated withheld candidates are supported")
    for name, digest in manifest["files"].items():
        path = (bundle / name).resolve()
        if not path.is_relative_to(bundle.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Frozen bundle integrity failure")
    return manifest


def matching(args, bundle):
    import numpy as np
    from rapidfuzz import fuzz
    catalog = json.loads((bundle / "catalog.json").read_text())
    methods = json.loads((bundle / "matching/report.json").read_text())["methods"]
    calibrated = json.loads((bundle / "calibration/report.json").read_text())["methods"]
    methods.update(calibrated)
    config = methods[args.method]
    encoder = None
    if args.method not in ("exact", "alias", "rapidfuzz"):
        encoder = Encoder(args.cache, args.device, 8, model_directory=bundle / "pretrained/e5")
    if args.method.startswith(("ann-", "dnn-")):
        path = bundle / ("calibration" if args.method in calibrated else "matching") / (args.method + ".json")
        neural = SemanticCandidate(path, hashlib.sha256(path.read_bytes()).hexdigest(), encoder, development=True)
        return lambda row: {"answer": neural.propose(row["text"], catalog)["candidateId"]}
    if args.method == "logistic":
        head = json.loads((bundle / "matching/logistic.json").read_text())
    from cache_embeddings import description
    c = encoder.encode([description(item) for item in catalog]) if encoder else None

    def predict(row):
        text = normalize(row["text"])
        if args.method == "exact":
            scores = np.array([float(text == normalize(item["name"])) for item in catalog])
        elif args.method in ("alias", "rapidfuzz"):
            scores = []
            for item in catalog:
                names = [normalize(v) for v in [item["name"], *item["aliases"]]]
                if args.method == "alias":
                    scores.append(float(any(" " + name + " " in " " + text + " " for name in names)) * max(len(v) for v in names) / 100)
                else:
                    scores.append(max(fuzz.WRatio(text, name) for name in names) / 100)
            scores = np.array(scores)
        else:
            q = encoder.encode_transient([row["text"]])
            if args.method == "embedding":
                scores = (q @ c.T)[0]
            else:
                from train_matching import feature_matrix
                x, _, _ = feature_matrix([row], catalog, q, c)
                z = ((x[0] - head["mean"]) / head["scale"]) @ np.array(head["coef"])[0] + head["intercept"][0]
                scores = np.exp(-np.logaddexp(0, -z))
        order = np.argsort(-scores, kind="stable")
        accepted = scores[order[0]] >= config["threshold"] and scores[order[0]] - scores[order[1]] >= config["margin"]
        return {"answer": catalog[int(order[0])]["id"] if accepted else None}
    return predict


def vision(args, bundle):
    import numpy as np
    import torch
    from train_vision import PRETRAINED, ImprovedCNN, image_batch
    from classical_vision import pixels, probability
    from vision_data import CLASSES
    report = json.loads((bundle / "vision/report.json").read_text())["methods"]
    if args.method == "colour-texture":
        artifact = json.loads((bundle / "classical/head.json").read_text())
        comparisons = json.loads((bundle / "classical/report.json").read_text())["rejectionComparisons"]
        threshold = next(r["threshold"] for r in comparisons if r["cap"] == .02)
        probabilities = lambda payload: probability(artifact, pixels(payload))
    elif args.method == "custom-improved":
        model = ImprovedCNN().to(args.device).eval()
        model.load_state_dict(torch.load(bundle / "vision/custom-improved.pt", weights_only=True, map_location=args.device))
        head = json.loads((bundle / "vision/custom-improved-head.json").read_text())
        config = report[args.method]
        threshold = next(r["threshold"] for r in config["rejectionComparisons"] if r["cap"] == .02 and r["method"] == "max-softmax")

        def probabilities(payload):
            array = pixels(payload)[None, ...]
            with torch.inference_mode():
                f = model.features(image_batch(array, np.array([0]), args.device, 128)).flatten(1).cpu().numpy()
            z = ((f - head["mean"]) / head["scale"]) @ np.array(head["weight"]).T + head["bias"]
            z = z[0] / config["temperature"]
            p = np.exp(z - z.max())
            return p / p.sum()
    elif args.method in PRETRAINED:
        config = report[args.method]
        architecture = PRETRAINED[args.method][0]
        name = args.method + "-head.json"
        threshold = next(r["threshold"] for r in config["rejectionComparisons"] if r["cap"] == .02 and r["method"] == "max-softmax")
        model = VisionCandidate(architecture, bundle / "pretrained" / args.method / "model.safetensors", config["pretrainedWeightsSha256"],
                                bundle / "vision" / name, hashlib.sha256((bundle / "vision" / name).read_bytes()).hexdigest(),
                                config["temperature"], threshold, development=True, device=args.device)
        return lambda row: convert(model.predict(Path(row["file"]).read_bytes()))
    elif args.method == "phase5-cnn-gate-v3":
        from ood_gate_v3_review import load_photo_calibrated_gate
        from cnn import decode
        model = load_photo_calibrated_gate(ROOT / "ai-service/models/cnn-ood-gate-v3")

        def old(row):
            payload = Path(row["file"]).read_bytes()
            features, indices, confidence = model.features(decode(payload).unsqueeze(0))
            accepted = model.scores(features)[0] > model.parameters["threshold"] and confidence[0] >= model.parameters["confidenceFloor"]
            forced = model.model.classes[int(indices[0])]
            return {"answer": forced if accepted else "unknown", "forced": forced}
        return old
    else:
        raise ValueError("Unknown frozen vision method")

    def run(row):
        p = probabilities(Path(row["file"]).read_bytes())
        best = int(p.argmax())
        return {"answer": CLASSES[best] if p[best] >= threshold else "unknown", "forced": CLASSES[best]}
    return run


def convert(value):
    return {"answer": value["label"] or "unknown", "forced": value["forcedLabel"]}


def image_input_rejected(row):
    """Malformed/oversized images are counted as explicit rejections, never omitted.

    Missing files and unexpected model/runtime failures still abort visibly.
    """
    from PIL import Image, UnidentifiedImageError
    from classical_vision import pixels
    path = Path(row["file"])
    if not 1 <= path.stat().st_size <= 5 * 1024 * 1024:
        return True
    try:
        pixels(path.read_bytes())
    except (ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        return True
    return False


def nlp(args, bundle):
    from app.snapshot import Ingredient
    from app.understanding import understand_request, _understand_english
    foods = json.loads((bundle / "nlp-knowledge.json").read_text())
    known = [Ingredient(id=f"30000000-0000-4000-8000-{number:012d}", name=name, aliases=[])
             for number, name in enumerate(sorted(foods), 1)]
    fn = understand_request if args.method == "english-malay-parser" else _understand_english if args.method == "phase5-english-parser" else None
    if fn is None:
        raise ValueError("Unknown NLP method")
    fields = ("budget", "servings", "preferred_ingredients", "required_ingredients", "excluded_ingredients", "dietary_requirements",
              "allergies", "meal_count", "preparation_minutes", "planning_days")

    def run(row):
        parsed = fn(row["text"], known)
        return {"answer": {"outcome": parsed.outcome,
                           "fields": {key: getattr(parsed, key) for key in fields if getattr(parsed, key) not in (None, [], "")}}}
    return run


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", choices=("matching", "vision", "nlp"), required=True)
    p.add_argument("--method", required=True)
    p.add_argument("--bundle", type=Path, required=True)
    p.add_argument("--inputs", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--cache", type=Path, required=True, help="PUBLIC catalog cache; no request text is cached")
    p.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    p.add_argument("--isolated", action="store_true", required=True)
    args = p.parse_args()
    if args.out.exists():
        p.error("Refusing to overwrite predictions")
    verified_bundle(args.bundle)
    import torch
    torch.set_num_threads(4)
    predict = {"matching": matching, "vision": vision, "nlp": nlp}[args.study](args, args.bundle)
    rows = [json.loads(line) for line in args.inputs.read_text(encoding="utf-8").splitlines() if line.strip()]
    allowed = {"id", "file"} if args.study == "vision" else {"id", "text"}
    if not rows or len(rows) > 10000 or any(set(row) != allowed for row in rows) or len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Bounded blind inputs with unique ids required; no labels accepted")
    results = []
    for row in rows:
        started = time.perf_counter()
        value = {"answer": "unknown", "forced": None, "error": "INPUT_REJECTED"} if args.study == "vision" and image_input_rejected(row) else predict(row)
        results.append({"id": row["id"], **value, "ms": (time.perf_counter() - started) * 1000})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as output:
        for value in results:
            output.write(json.dumps(value) + "\n")
    print(json.dumps({"method": args.method, "casesWritten": len(results), "productionActivation": "WITHHELD"}))


if __name__ == "__main__":
    main()
