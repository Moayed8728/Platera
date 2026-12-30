"""Measure the released provisional roster for development only. Never opens a protected study."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch

from multiclass_corpus import SUPPORTED, checked_path, decode, fingerprint, hash_bytes, hash_file, read_json, write_json
from multiclass_dataset1_review import baseline_models
from multiclass_evaluate import paired_result
from multiclass_external_audit import FROZEN_RECEIPTS, PROPOSAL_SCOPE, against_previous, cohort, screen_generated, within_external
from multiclass_external_score import COHORTS, collect_once, frozen_config, rate, score_baselines, summarize, thresholds, truth_for


PROPOSAL_SHA = "d0ce490d053fc48ccad4b067a1aa9d3abd5575274964968ebfe4152bfae68fe3"
EXPECTED_COUNTS = {"A": 2753, "C": 400, "D": 128, "E": 39}
PURPOSE = "DEVELOPER_LED_EXTERNAL"


def released_proposal(path, authorization, digest):
    proposal = read_json(path)
    if (digest != PROPOSAL_SHA or hash_file(path) != digest or proposal.get("scope") != PROPOSAL_SCOPE
            or proposal.get("status") != "REVIEW_REQUIRED"
            or authorization.get("projectLead") != "Moayed Mohamed"
            or authorization.get("purpose") != PURPOSE or authorization.get("manifestSha256") != digest
            or authorization.get("independentAcceptanceEligible") is not False
            or not authorization.get("authorizationSource")):
        raise ValueError("Use the exact released provisional roster and its documented developer-run authorization")
    rows = proposal["rows"]
    if (Counter(row["source"] for row in rows) != EXPECTED_COUNTS or proposal["counts"] != EXPECTED_COUNTS
            or len({row["id"] for row in rows}) != len(rows) or len({row["sha256"] for row in rows}) != len(rows)
            or {row["category"] for row in rows} != set(COHORTS)
            or {row["label"] for row in rows if row["category"] == "supported"} != set(SUPPORTED)):
        raise ValueError("Released roster counts, unique inputs or categories have changed")
    return proposal


def verify_rows(rows, expected, references, classes):
    taxonomy = set(classes)
    fingerprints = {row["id"]: row for row in expected}

    def current(row):
        path = Path(row["file"])
        checked_path(path, path.parent)
        payload = path.read_bytes()
        recorded = fingerprints[row["id"]]
        rgb = decode(payload)
        values = fingerprint(rgb)
        values["colour"] = list(values["colour"])
        if (hash_bytes(payload) != row["sha256"] or row["sha256"] != recorded["sha256"]
                or cohort(row, taxonomy) != row["category"]
                or rgb.size != (row["width"], row["height"])
                or any(recorded.get(key) != value for key, value in values.items())):
            raise ValueError(f"Released image bytes, fingerprints or taxonomy differ for {row['id']}")
        return {k: row[k] for k in ("id", "source", "sha256", "label", "category", "width", "height")} | values

    with ThreadPoolExecutor(max_workers=8) as workers:
        checked = list(workers.map(current, rows))
    against_previous(checked, references)
    generated = screen_generated(checked)
    within_external(checked)
    exceptions = Counter(row["disposition"] for row in checked if "disposition" in row)
    if exceptions:
        raise ValueError(f"Released roster has unresolved fingerprint findings: {dict(exceptions)}")
    return generated


def supported_detail(mask, prediction, accepted, targets, classes):
    details = {}
    for label in SUPPORTED:
        local = mask & (targets == classes.index(label))
        correct = local & (targets == prediction)
        covered = local & accepted
        details[label] = {"recognition": rate(correct.sum(), local.sum()), "coverage": rate(covered.sum(), local.sum()),
                          "acceptedAccuracy": rate((correct & accepted).sum(), covered.sum())}
    return details


def run(args):
    authorization = read_json(args.authorization)
    proposal = released_proposal(args.proposal, authorization, args.manifest_sha256)
    existing_open = args.proposal.with_name(f"external-opened-{args.manifest_sha256}.json")
    if existing_open.exists():
        raise ValueError("An already opened independent roster is outside this developer study")
    if not torch.cuda.is_available():
        raise ValueError("Frozen evaluation requires CUDA")
    torch.set_num_threads(4)
    classes = proposal["classes"]
    rows = proposal["rows"]
    models = {name: frozen_config(args.frozen, name, proposal["candidateReceipts"][name]) for name in FROZEN_RECEIPTS}
    if any(report["classes"] != classes or config["classes"] != classes for _, config, report in models.values()):
        raise ValueError("Frozen class mapping differs from the released roster")
    fingerprints = read_json(args.fingerprints)
    if (fingerprints["proposalSha256"] != args.manifest_sha256
            or hash_file(args.references) != proposal["referenceIndexSha256"]):
        raise ValueError("Fingerprint evidence is for a different proposal or reference index")
    references = read_json(args.references)
    controls = verify_rows(rows, fingerprints["rows"], references["rows"], classes)
    print(f"Verified {len(rows):,} decoded images, {len(references['rows']):,} historical digests and "
          f"{controls['previousGeneratedControls']:,} generated controls", flush=True)
    baselines = baseline_models(args.baseline_bundle)
    targets = truth_for(rows, classes)
    sources = np.array([row["source"] for row in rows])
    categories = np.array([row["category"] for row in rows])
    known = categories == "supported"
    masks = {"combined": np.ones(len(rows), dtype=bool),
             **{f"source-{key}": sources == key for key in sorted(set(sources))},
             **{f"cohort-{key}": categories == key for key in COHORTS}}
    args.out.mkdir(parents=True, exist_ok=False)
    exposure = {"purpose": PURPOSE, "manifestSha256": args.manifest_sha256, "independentAcceptanceEligible": False,
                "openedAtUtc": datetime.now(timezone.utc).isoformat(), "authorizationSha256": hash_file(args.authorization),
                "rows": len(rows), "fingerprintRosterSha256": hash_file(args.fingerprints), "activation": "WITHHELD"}
    write_json(args.out / "developer-exposure.json", exposure)
    write_json(args.out / "authorizing-record.json", authorization)
    print("Computing approved baseline decisions", flush=True)
    baselines = score_baselines(rows, baselines)
    print("Baseline measurements complete", flush=True)
    baseline_summary = {name: {scope: rate((decisions & mask).sum(), mask.sum()) for scope, mask in masks.items()}
                        for name, decisions in baselines.items()}
    candidates, paired_inputs = {}, {}
    for name, (folder, config, report) in models.items():
        arrays = collect_once(rows, folder, config, report)
        _, prediction, accepted, _ = arrays
        paired_inputs[name] = (prediction == targets, accepted & (prediction == targets), ~accepted)
        result = {}
        for scope, mask in masks.items():
            result[scope] = summarize(mask, arrays, categories, sources, targets, classes, baselines)
            result[scope]["supportedByIngredient"] = supported_detail(mask, prediction, accepted, targets, classes)
        candidates[name] = {"weightsSha256": report["weightsSha256"], "results": result,
                            "numericCriteria": thresholds(result["combined"])}
    a, b = paired_inputs["dino-adapted"], paired_inputs["efficientnet-b0"]
    comparisons = {}
    for scope, mask in masks.items():
        comparisons[scope] = {}
        for key, left, right, subset in (
            ("forcedTrainedClassDecisions", a[0], b[0], mask & (targets >= 0)),
            ("acceptedSupportedDecisions", a[1], b[1], mask & known),
            ("unsupportedRejections", a[2], b[2], mask & ~known),
        ):
            if subset.any():
                comparisons[scope][key] = paired_result(left, right, subset) | {"scope": key}
    write_json(args.out / "external-aggregate.json", exposure | {
        "proposalSha256": args.manifest_sha256, "counts": proposal["counts"], "classes": classes,
        "cohortCounts": Counter(categories.tolist()), "candidateReceipts": proposal["candidateReceipts"],
        "candidates": candidates, "headToHead": comparisons["combined"], "headToHeadByScope": comparisons,
        "comparisonDirection": "DINOv2-S Adapted versus EfficientNet-B0",
        "baselineCorrectDecisions": baseline_summary, "gpu": torch.cuda.get_device_name(),
        "audit": {"referenceDigests": len(references["rows"]), "referenceCoverage": references["coverage"],
                  "proceduralControls": controls, "decodedAndFingerprintVerified": len(rows),
                  "sourceLabelReview": "Provisional publisher labels and taxonomy checked; independent semantic review incomplete"},
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("proposal", "authorization", "fingerprints", "references", "frozen", "baseline-bundle", "out"):
        parser.add_argument("--" + option, required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    run(parser.parse_args())
