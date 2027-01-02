"""Verify selected frozen artifacts and run fixed synthetic integration probes only."""

import argparse
import hashlib
from importlib.metadata import version
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageDraw
from threadpoolctl import threadpool_limits
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE / "combined"), str(HERE / "recovery"), str(ROOT / "ai-service")]
from app.parser_selection import LIVE_PARSER, PARSERS
from app.snapshot import Ingredient
from app.understanding_v8 import VERSION, understand_request
from combined_data import digest
from contextual_acceptance import accepted
import contextual_acceptance_study as matching
from resource_guard import Guard


def checked(path, expected):
    if digest(path) != expected:
        raise ValueError(f"Frozen checksum mismatch: {path.name}")
    return path


def local_file(directory, name):
    path = (directory / name).resolve(strict=True)
    if not path.is_relative_to(directory.resolve()):
        raise ValueError(f"Path outside frozen bundle: {name}")
    return path


def matching_smoke(review, output, spec):
    base = review / "phase6-combined-matching-v1"
    policy_path = review / "phase6-recall-optimization-v1/calibration-final/frozen-recall-policy.json"
    bundle, config, policy, identity = matching.verified(base, policy_path)
    if (identity["fallback_manifest_sha256"] != spec["bundleManifestSha256"]
            or identity["policy_sha256"] != spec["recallPolicySha256"]
            or config["encoder"]["files"]["model.safetensors"] != spec["encoderWeightsSha256"]):
        raise ValueError("Matching package differs from the integration lock")
    path = ROOT / "docs/evidence/phase6-contextual-acceptance/freeze.json"
    frozen = json.loads(checked(path, spec["contextReceiptSha256"]).read_bytes())
    for key, value in identity.items():
        if frozen[key] != value:
            raise ValueError(f"Matching source or weights differ: {key}")
    for name, expected in frozen["input_sha256"].items():
        checked(local_file(HERE / "combined", name), expected)

    probes = [
        {"group": "alias", "concept": "broccoli", "decision": "MATCH", "text": "plain broccoli"},
        {"group": "alternatives", "concept": "", "decision": "ASK", "text": "brown rice or basmati rice"},
        {"group": "role", "concept": "", "decision": "NO_MATCH", "text": "dishwasher detergent with garlic scent"},
    ]
    output.mkdir()
    args = SimpleNamespace(out=output, device=frozen["device"])
    result = {}
    # Exercise the existing frozen study path with three new local controls only.
    with patch.object(matching, "controls", return_value=probes):
        for name, _, gold, _, size, ids, baseline, _, allowed, values, parents, original in matching.infer(
                args, "smoke", bundle, config, policy):
            candidate = frozen["models"][name]
            selected = spec["models"][name]
            if identity["weights_sha256"][name] != selected["weightsSha256"] or candidate["selected"] != selected["selection"]:
                raise ValueError(f"Unexpected matching candidate: {name}")
            op = candidate["candidates"][candidate["selected"]]
            score = matching.scores(candidate["fitted_score_parameters"], values, parents, original)[op["scorer"]]
            pred = accepted(baseline, ids, allowed, score, op["threshold"], size, op["mode"])
            # Calibration may decline even a correctly ranked alias. Both hard
            # guards and the proposal identity must survive the complete path.
            if (not np.isfinite(score).all() or ids[0] != gold[0] or pred[0] not in {gold[0], size}
                    or not np.array_equal(pred[1:], gold[1:])):
                raise ValueError(f"Matching smoke decisions differ: {name}")
            decisions = ["MATCH" if code < size else "NO_MATCH" if code == size else "ASK" for code in pred]
            result[name] = {"decisionSequence": decisions, "selectedPolicy": candidate["selected"],
                            "weightsSha256": selected["weightsSha256"]}
    if set(result) != set(spec["models"]):
        raise ValueError("A matching head did not run")
    return result


def vision_smoke(root, output, specs):
    bundles = {}
    for name, spec in specs.items():
        bundle = root / name
        receipt = json.loads(checked(bundle / "receipt.json", spec["receiptSha256"]).read_bytes())
        if receipt["activation"] != "WITHHELD" or receipt["selectedModel"] != name or len(set(receipt["classes"])) != 51:
            raise ValueError(f"Invalid vision candidate scope: {name}")
        for filename, expected in receipt["files"].items():
            checked(local_file(bundle, filename), expected)
        if (receipt["files"]["checkpoint.safetensors"] != spec["weightsSha256"]
                or receipt["files"]["calibration.json"] != spec["calibrationSha256"]):
            raise ValueError(f"Unexpected vision checkpoint or calibration: {name}")
        bundles[name] = (bundle, receipt)

    frozen_source, source_receipt = bundles["dino-adapted"]
    shared = ("multiclass_corpus.py", "multiclass_train.py", "multiclass_evaluate.py")
    if any(receipt["files"][file] != source_receipt["files"][file] for _, receipt in bundles.values() for file in shared):
        raise ValueError("Vision candidate runtimes are not identical")
    sys.path.insert(0, str(frozen_source))
    from multiclass_corpus import SUPPORTED, decode, model_pixels
    from multiclass_evaluate import application_acceptance, model_from, scores
    from multiclass_train import pixels_to_tensor

    sample = Image.new("RGB", (91, 47), "#294066")
    ImageDraw.Draw(sample).rectangle((24, 10, 71, 31), outline="#f3d762", width=3)
    encoded = io.BytesIO()
    sample.save(encoded, format="PNG")
    pixels = model_pixels(decode(encoded.getvalue()))[None].copy()
    device = torch.device("cuda")
    result = {}
    with Guard(output / "vision-resource.jsonl", None, None, True, platform_mode=True) as guard, torch.inference_mode():
        for name, (bundle, frozen) in bundles.items():
            guard.check()
            config = json.loads((bundle / "calibration.json").read_bytes())
            report = json.loads((bundle / "report.json").read_bytes())
            if (frozen["classes"] != report["classes"] or config["inferenceDeviceType"] != device.type
                    or any(version(lib) != expected for lib, expected in config["runtime"].items())):
                raise ValueError(f"Unexpected vision classes, precision or dependencies: {name}")
            net = model_from(bundle / "checkpoint.safetensors", report, device)
            tensor = pixels_to_tensor(pixels, device, net.size)
            with torch.autocast(device.type):
                logits, features = net(tensor)
            normalized = torch.nn.functional.normalize(features.float(), dim=1).cpu().numpy()
            logits = logits.float().cpu().numpy()
            ids, values = scores(logits, normalized, config["temperature"], np.asarray(config["prototypes"]))
            classes = report["classes"]
            answer = application_acceptance(ids, values[config["score"]], classes, config["threshold"])
            high_score = np.full(len(classes), np.inf)
            gate = application_acceptance(np.arange(len(classes)), high_score, classes, config["threshold"])
            if (logits.shape != (1, 51) or not np.isfinite(logits).all() or not np.isfinite(normalized).all()
                    or not np.isfinite(values[config["score"]]).all()
                    or {classes[i] for i in np.flatnonzero(gate)} != set(SUPPORTED)
                    or (answer[0] and classes[ids[0]] not in SUPPORTED)):
                raise ValueError(f"Vision preprocessing or supported-class gate failed: {name}")
            result[name] = {"receiptSha256": specs[name]["receiptSha256"], "logitCount": int(logits.shape[1]),
                            "applicationClassCount": int(gate.sum()), "syntheticImageAccepted": bool(answer[0])}
            del net, tensor
    return result


def nlp_smoke(review, spec, release_parser):
    package = review / f"phase6-nlp-v8/reviewer-package/PLATERA-{VERSION}-reviewer.zip"
    checked(package, spec["archiveSha256"])
    checked(ROOT / "ai-service/app/understanding_v8.py", spec["sourceSha256"])
    with ZipFile(package) as archive:
        manifest = archive.read("candidate-manifest.json")
        if hashlib.sha256(manifest).hexdigest() != spec["manifestSha256"]:
            raise ValueError("NLP reviewer manifest differs")
        content = json.loads(manifest)
        if set(archive.namelist()) != set(content["sha256"]) | {"candidate-manifest.json"}:
            raise ValueError("Unexpected NLP reviewer package contents")
        for name, expected in content["sha256"].items():
            if hashlib.sha256(archive.read(name)).hexdigest() != expected:
                raise ValueError(f"NLP packaged file differs: {name}")
    foods = [Ingredient(id=UUID(int=1), name="milk", aliases=["susu"])]
    parsed = understand_request("Please recommend lunch; bajet RM33,25 for two diners; without susu.", foods)
    if (spec["candidate"] != VERSION or content["candidate"] != VERSION or LIVE_PARSER != release_parser
            or VERSION in PARSERS or (parsed.outcome, parsed.budget, parsed.servings, parsed.meal_types,
                                     parsed.excluded_ingredients) != ("PARSED", "33.25", 2, ["lunch"], ["milk"])):
        raise ValueError("Unexpected NLP interpretation or active registry")
    return {"candidate": VERSION, "releaseParser": LIVE_PARSER, "reviewerArchiveSha256": spec["archiveSha256"],
            "syntheticRequestOutcome": parsed.outcome}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--review-root", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    lock = ROOT / "docs/evaluation/phase6/final-candidate-lock.json"
    contents = json.loads(lock.read_bytes())
    if contents["status"] != "WITHHELD":
        raise ValueError("This verification only permits offline experimental candidates")
    args.out.mkdir()
    torch.set_num_threads(4)
    with threadpool_limits(limits=4):
        result = {"scope": "Synthetic compatibility only", "status": "PASS", "lockSha256": digest(lock),
                  "matching": matching_smoke(args.review_root, args.out / "matching", contents["matching"]),
                  "vision": vision_smoke(ROOT / "artifacts/phase6-multiclass/frozen-v1", args.out, contents["vision"]),
                  "nlp": nlp_smoke(args.review_root, contents["nlp"], contents["releaseParser"])}
    (args.out / "candidate-smoke.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("All five frozen candidates passed synthetic compatibility checks.")


if __name__ == "__main__":
    main()
