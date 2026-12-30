"""One-time external vision scoring, after recorded independent roster approval."""

import argparse
from collections import Counter
from importlib.metadata import version
import json
from math import sqrt
from pathlib import Path
from time import perf_counter

import numpy as np
import torch

from multiclass_corpus import SUPPORTED, decode, hash_bytes, hash_file, label, model_pixels, read_json, write_json
from multiclass_dataset1_review import ROOT, baseline_models
from multiclass_evaluate import application_acceptance, model_from, paired_result, scores
from multiclass_external_audit import FROZEN_RECEIPTS, PROPOSAL_SCOPE
from multiclass_train import evaluate, pixels_to_tensor


COHORTS = ("supported", "trained-unsupported-produce", "unseen-produce", "unfamiliar-food", "non-food")
HISTORICAL_CHECKS = ("phase5UnknownPerceptual", "earlierPhase6Independent836")


def checked_approval(proposal, approval, digest):
    lead = approval.get("projectLeadAuthorization") or {}
    review_ok = (
        approval.get("reviewer") == "Omar Elnamla"
        and approval.get("approvedProposalSha256") == digest
        and lead.get("name") == "Moayed Mohamed"
        and lead.get("approvedProposalSha256") == digest
        and bool(str(lead.get("authorizationRecord") or "").strip())
        and all(approval.get(field) is True for field in ("labelsReviewed", "exclusionsReviewed", "provenanceReviewed",
                                                         "methodologyApproved", "oneRunAuthorized"))
        and bool(str(approval.get("approvalRecord") or "").strip())
        and all(str(approval.get("historicalOverlapEvidence", {}).get(key) or "").strip() for key in HISTORICAL_CHECKS)
    )
    if (not review_ok or proposal.get("status") != "REVIEW_REQUIRED"
            or proposal.get("scope") != PROPOSAL_SCOPE):
        raise ValueError("Independent review, lead authorization of the exact external proposal and both historical checks are required")
    rows = proposal["rows"]
    if (len({row["id"] for row in rows}) != len(rows) or len({row["sha256"] for row in rows}) != len(rows)
            or Counter(row["source"] for row in rows) != proposal["counts"]
            or {row["category"] for row in rows} != set(COHORTS)):
        raise ValueError("The reviewed roster must have unique images, correct source counts and all evaluation cohorts")
    photo_quotas = read_json(ROOT / "docs/evaluation/phase6/protocol.json")["studies"]["vision"]["quotas"]
    label_quotas = {label(name): minimum for name, minimum in photo_quotas["label"].items()}
    counts = Counter(row["label"] if row["category"] == "supported" else "unknown" for row in rows)
    if counts.keys() - {"unknown"} != set(SUPPORTED) or any(counts[name] < minimum for name, minimum in label_quotas.items()):
        raise ValueError("The roster must meet the Phase 6 photo minimum for every supported ingredient and unknown photos")
    receipts = proposal["candidateReceipts"]
    if {k: v["receiptSha256"] for k, v in receipts.items()} != FROZEN_RECEIPTS:
        raise ValueError("The proposal does not identify both frozen candidate receipts")
    return rows


def seal(args):
    proposal = read_json(args.proposal)
    approval = read_json(args.approval)
    digest = hash_file(args.proposal)
    checked_approval(proposal, approval, digest)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.out, proposal | {
        "status": "READY",
        "review": {"approvedProposalSha256": digest, "approvalSha256": hash_file(args.approval),
                   "reviewer": approval["reviewer"], "approvalRecord": approval["approvalRecord"],
                   "projectLeadAuthorization": approval["projectLeadAuthorization"]},
    })
    print(f"Sealed external manifest SHA-256 {hash_file(args.out)}", flush=True)


def rate(success, total):
    success, total = int(success), int(total)
    if not total:
        return {"count": success, "of": 0, "rate": None, "wilson95": None}
    estimate = success / total
    z = 1.959963984540054
    denom = 1 + z*z/total
    centre = (estimate + z*z/(2*total)) / denom
    half = z*sqrt((estimate*(1-estimate) + z*z/(4*total))/total) / denom
    return {"count": success, "of": total, "rate": estimate,
            "wilson95": [max(0., centre-half), min(1., centre+half)]}


def truth_for(rows, classes):
    supported = set(SUPPORTED)
    trained = set(classes)
    output = []
    for row in rows:
        name, category = row["label"], row["category"]
        if category == "supported" and name in supported:
            output.append(classes.index(name))
        elif category == "trained-unsupported-produce" and name in trained - supported:
            output.append(classes.index(name))
        elif category in COHORTS[2:] and name not in trained:
            output.append(-1)
        else:
            raise ValueError(f"Reviewed category and frozen taxonomy disagree for {row['id']}")
    return np.array(output)


def frozen_config(root, name, receipt_meta):
    folder = root / name
    receipt = read_json(folder / "receipt.json")
    if (hash_file(folder / "receipt.json") != FROZEN_RECEIPTS[name]
            or receipt.get("activation") != "WITHHELD"
            or not all(hash_file(folder / member) == digest for member, digest in receipt["files"].items())
            or receipt_meta["weightsSha256"] != receipt["files"]["checkpoint.safetensors"]):
        raise ValueError(f"Frozen candidate changed: {name}")
    config = read_json(folder / "calibration.json")
    report = read_json(folder / "report.json")
    if (config["inferenceDeviceType"] != "cuda" or config["autocast"] != "float16"
            or any(version(k) != v for k, v in config["runtime"].items())):
        raise ValueError("Scoring requires the original frozen CUDA runtime versions")
    return folder, config, report


def collect_once(rows, folder, config, report):
    device = torch.device("cuda")
    model = model_from(folder / "checkpoint.safetensors", report, device)
    logits, features, latency = [], [], []
    with torch.inference_mode():
        for i, row in enumerate(rows, 1):
            payload = Path(row["file"]).read_bytes()
            if hash_bytes(payload) != row["sha256"]:
                raise ValueError(f"External reviewed bytes changed for {row['id']}")
            torch.cuda.synchronize()
            start = perf_counter()
            tensor = pixels_to_tensor(model_pixels(decode(payload))[None].copy(), device, model.size)
            with torch.autocast("cuda"):
                distribution, embed = model(tensor)
            logits.append(distribution[0].float().cpu().numpy())
            features.append(torch.nn.functional.normalize(embed.float(), dim=1)[0].cpu().numpy())
            torch.cuda.synchronize()
            latency.append(1000*(perf_counter()-start))
            if i % 500 == 0:
                print(f"{report['candidate']}: {i}/{len(rows)}", flush=True)
    logits = np.array(logits)
    prediction, confidence = scores(logits, np.array(features), config["temperature"], np.asarray(config["prototypes"]))
    accepted = application_acceptance(prediction, confidence[config["score"]], report["classes"], config["threshold"])
    return logits, prediction, accepted, np.array(latency)


def score_baselines(rows, baseline):
    from predict import image_input_rejected

    hits = {name: [] for name in baseline}
    for row in rows:
        path = Path(row["file"])
        if hash_file(path) != row["sha256"]:
            raise ValueError(f"External reviewed bytes changed for {row['id']}")
        item = {"file": str(path)}
        rejected = image_input_rejected(item)
        for name, method in baseline.items():
            answer = "unknown" if rejected else method(item)["answer"]
            target = row["label"] if row["category"] == "supported" else "unknown"
            hits[name].append(label(answer) == target)
    return {name: np.array(values, dtype=bool) for name, values in hits.items()}


def summarize(part, arrays, categories, sources, targets, classes, baselines):
    logits, prediction, accepted, timings = arrays
    supported = categories == "supported"
    known = part & supported
    closed = part & (targets >= 0)
    correct = (prediction == targets) & accepted
    closed_metrics = evaluate(logits[closed], targets[closed], sources[closed], classes) if closed.any() else None
    if closed_metrics:
        confusion = closed_metrics["confusion"]
        for i, name in enumerate(classes):
            closed_metrics["perClass"][name]["accuracyInterval"] = rate(confusion[i][i], sum(confusion[i]))
        closed_metrics["accuracyInterval"] = rate((closed & (prediction == targets)).sum(), closed.sum())
    paired = {name: paired_result(correct, values, known) for name, values in baselines.items()} if known.any() else {}
    best_count = max((metrics["baselineKnownCorrect"] for metrics in paired.values()), default=None)
    best = [name for name, metric in paired.items() if metric["baselineKnownCorrect"] == best_count]
    return {
        "images": int(part.sum()), "multiclass": closed_metrics,
        "sixClassRecognition": rate((known & (prediction == targets)).sum(), known.sum()),
        "acceptedSupportedAccuracy": rate((known & correct).sum(), (known & accepted).sum()),
        "supportedCoverage": rate((known & accepted).sum(), known.sum()),
        "unsupportedCombinedFalseAcceptance": rate((part & ~supported & accepted).sum(), (part & ~supported).sum()),
        "falseAcceptanceByCohort": {key: rate((part & (categories == key) & accepted).sum(),
                                              (part & (categories == key)).sum()) for key in COHORTS[1:]},
        "latencyMs": {"p50": float(np.percentile(timings[part], 50)), "p95": float(np.percentile(timings[part], 95))},
        "pairedBaselines": paired, "bestSimpleMethods": best,
        "significantImprovementOverBestSimple": all(paired[n]["significantImprovement"] for n in best) if best else None,
    }


def thresholds(combined):
    def decide(value, limit, minimum):
        return None if value is None else value >= limit if minimum else value <= limit

    return {
        "V1-false-acceptance-at-most-5-percent":
            decide(combined["unsupportedCombinedFalseAcceptance"]["rate"], .05, False),
        "V2-supported-coverage-at-least-70-percent": decide(combined["supportedCoverage"]["rate"], .70, True),
        "V3-accepted-accuracy-at-least-95-percent": decide(combined["acceptedSupportedAccuracy"]["rate"], .95, True),
        "V4-significantly-beats-best-approved-baseline": combined["significantImprovementOverBestSimple"],
    }


def run(args):
    ready = read_json(args.manifest)
    digest = hash_file(args.manifest)
    approval = read_json(args.approval)
    source = read_json(args.proposal)
    approved_digest = hash_file(args.proposal)
    reviewed = ready.get("review", {})
    if (digest != args.manifest_sha256 or ready.get("status") != "READY"
            or reviewed.get("approvalSha256") != hash_file(args.approval)
            or reviewed.get("approvedProposalSha256") != approved_digest
            or ready != (source | {"status": "READY", "review": reviewed})):
        raise ValueError("The sealed roster, original proposal and recorded approval must agree")
    rows = checked_approval(source, approval, approved_digest)
    if not torch.cuda.is_available():
        raise ValueError("The frozen assessment uses CUDA")
    models = {name: frozen_config(args.frozen, name, source["candidateReceipts"][name])
              for name in FROZEN_RECEIPTS}
    classes = ready["classes"]
    if any(report["classes"] != classes or config["classes"] != classes for _, config, report in models.values()):
        raise ValueError("External and frozen taxonomy orders differ")
    targets = truth_for(rows, classes)
    categories = np.array([row["category"] for row in rows])
    sources = np.array([row["source"] for row in rows])
    for row in rows:
        local = Path(row["file"])
        if local.is_symlink() or local.resolve(strict=True) != local.absolute() or hash_file(local) != row["sha256"]:
            raise ValueError(f"Approved image digest or location changed for {row['id']}")
    baseline = baseline_models(args.baseline_bundle)
    torch.set_num_threads(4)
    masks = {
        "combined": np.ones(len(rows), dtype=bool),
        **{f"source-{key}": sources == key for key in sorted(set(sources))},
        **{f"cohort-{key}": categories == key for key in COHORTS},
    }
    opened = {"status": "OPENED", "manifestSha256": digest, "approvalSha256": hash_file(args.approval),
              "activation": "WITHHELD", "candidates": FROZEN_RECEIPTS}
    args.out.mkdir(parents=True, exist_ok=False)
    # Lock the approved source as well as the output directory. A partial
    # evaluation must be independently reviewed before another attempt.
    marker = args.proposal.with_name(f"external-opened-{approved_digest}.json")
    with marker.open("x", encoding="utf-8") as stream:
        json.dump(opened, stream, sort_keys=True, indent=2)
    write_json(args.out / "opened-once.json", opened)
    baseline = score_baselines(rows, baseline)
    write_json(args.out / "baseline-decisions.json", {"manifestSha256": digest,
                                                       "methods": {k:v.tolist() for k,v in baseline.items()}})
    scores_by_model, paired_inputs = {}, {}
    for name, (folder, config, report) in models.items():
        arrays = collect_once(rows, folder, config, report)
        result = {key:summarize(mask, arrays, categories, sources, targets, classes, baseline)
                  for key,mask in masks.items()}
        _, prediction, accepted, _ = arrays
        paired_inputs[name] = (prediction == targets, (prediction == targets) & accepted)
        scores_by_model[name] = {"weightsSha256": report["weightsSha256"], "results": result,
                                 "numericCriteria": thresholds(result["combined"])}
        write_json(args.out / f"{name}.json", scores_by_model[name] | {"manifestSha256": digest})
    dino, efficient = paired_inputs["dino-adapted"], paired_inputs["efficientnet-b0"]
    comparisons = {}
    for scope, mask in masks.items():
        supported, trained = mask & (categories == "supported"), mask & (targets >= 0)
        comparison = {"direction": "DINOv2-S Adapted versus EfficientNet-B0"}
        if supported.any():
            comparison["acceptedSupportedDecisions"] = paired_result(dino[1], efficient[1], supported)
        if trained.any():
            comparison["forcedTrainedClassDecisions"] = paired_result(dino[0], efficient[0], trained)
            comparison["forcedTrainedClassDecisions"]["scope"] = "same eligible trained-class photos"
        comparisons[scope] = comparison
    write_json(args.out / "external-aggregate.json", {
        "activation": "WITHHELD", "manifestSha256": digest, "classes": classes, "counts": ready["counts"],
        "proposalSha256": approved_digest, "approvalSha256": hash_file(args.approval),
        "cohortCounts": Counter(categories.tolist()), "candidateReceipts": ready["candidateReceipts"],
        "candidates": scores_by_model, "headToHead": comparisons["combined"],
        "headToHeadByScope": comparisons, "gpu": torch.cuda.get_device_name(),
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    approval = commands.add_parser("seal-independent-review")
    approval.set_defaults(function=seal)
    scoring = commands.add_parser("evaluate-once")
    scoring.add_argument("--authorized", action="store_true", required=True)
    scoring.add_argument("--manifest", type=Path, required=True)
    scoring.add_argument("--manifest-sha256", required=True)
    scoring.add_argument("--frozen", type=Path, required=True)
    scoring.add_argument("--baseline-bundle", type=Path, required=True)
    scoring.set_defaults(function=run)
    for command in (approval, scoring):
        command.add_argument("--proposal", type=Path, required=True)
        command.add_argument("--approval", type=Path, required=True)
        command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Preserve existing approval and one-time evaluation evidence")
    args.function(args)


if __name__ == "__main__":
    main()
