"""Seal an independently approved Dataset 1 roster and pair the approved baselines."""

import argparse
from collections import Counter
from pathlib import Path
import sys
from types import SimpleNamespace

import torch

from multiclass_corpus import SUPPORTED, checked_path, hash_file, label, read_json, write_json
from multiclass_evaluate import read_reviewed_test


ROOT = Path(__file__).resolve().parents[3]
BASELINES = ("phase5-cnn-gate-v3", "colour-texture")


def seal_review(args):
    proposal = read_json(args.proposal)
    approval = read_json(args.approval)
    digest = hash_file(args.proposal)
    if (proposal.get("status") != "REVIEW_REQUIRED" or approval.get("reviewer") != "Omar Elnamla"
            or approval.get("approvedProposalSha256") != digest or not approval.get("approvalRecord")):
        raise ValueError("An actual independent approval record for this proposal checksum is required")
    rows = proposal["rows"]
    counts = Counter(r["source"] for r in rows)
    if (set(counts) != {"dataset-1"} or counts != proposal["counts"]
            or len({r["file"] for r in rows}) != len(rows) or len({r["sha256"] for r in rows}) != len(rows)):
        raise ValueError("The reviewed Dataset 1 roster must have consistent counts and unique inputs")
    write_json(args.out, proposal | {
        "status": "READY",
        "review": {
            "reviewer": approval["reviewer"], "approvalRecord": approval["approvalRecord"],
            "approvedProposalSha256": digest, "approvalFileSha256": hash_file(args.approval),
        },
    })
    print(f"Reviewed Dataset 1 receipt SHA-256 {hash_file(args.out)}")


def baseline_models(bundle):
    from predict import vision

    protocol = read_json(ROOT / "docs/evaluation/phase6/protocol.json")
    # Filter before inspecting checksums. Other studies are unrelated.
    vision_study = protocol["studies"]["vision"]
    entries = {r["name"]: r for r in vision_study["candidates"] if r["name"] in BASELINES}
    if set(entries) != set(BASELINES):
        raise ValueError("The approved camera comparison methods are missing")
    for entry in entries.values():
        for name, digest in entry["artifactSha256"].items():
            path = (ROOT if name.startswith("ai-service/") else bundle) / name
            if hash_file(path) != digest:
                raise ValueError(f"Approved baseline digest differs for {name}")
    report = read_json(bundle / "classical/report.json")
    threshold = next(row["threshold"] for row in report["rejectionComparisons"] if row["cap"] == .02)
    if threshold != entries["colour-texture"]["settings"]["threshold"]:
        raise ValueError("The approved colour and texture rejection threshold differs")
    sys.path.append(str(ROOT / "ai-service/training"))
    return {name: vision(SimpleNamespace(method=name, device="cpu"), bundle) for name in BASELINES}


def pair_baselines(args):
    from predict import image_input_rejected

    corpus_digest = hash_file(args.development_manifest)
    manifest = read_reviewed_test(args.manifest, args.manifest_sha256, corpus_digest, dataset1_only=True)
    root = args.dataset_1.resolve(strict=True)
    models = baseline_models(args.bundle)
    results = {name: [] for name in models}
    args.out.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(4)
    for row in manifest["rows"]:
        path = checked_path(root / row["file"], root)
        if hash_file(path) != row["sha256"]:
            raise ValueError("A protected image changed after review")
        item = {"file": str(path)}
        rejected = image_input_rejected(item)
        for name, predict in models.items():
            answer = "unknown" if rejected else predict(item)["answer"]
            expected = row["label"] if row["label"] in SUPPORTED else "unknown"
            results[name].append(label(answer) == expected)
    for name, observations in results.items():
        write_json(args.out / f"{name}.json", {
            "method": name, "testManifestSha256": args.manifest_sha256, "applicationCorrect": observations,
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    seal = commands.add_parser("seal-independent-review")
    seal.add_argument("--proposal", type=Path, required=True)
    seal.add_argument("--approval", type=Path, required=True)
    seal.set_defaults(function=seal_review)
    baselines = commands.add_parser("pair-approved-baselines")
    baselines.add_argument("--authorized", action="store_true", required=True)
    baselines.add_argument("--manifest", type=Path, required=True)
    baselines.add_argument("--manifest-sha256", required=True)
    baselines.add_argument("--development-manifest", type=Path, required=True)
    baselines.add_argument("--dataset-1", type=Path, required=True)
    baselines.add_argument("--bundle", type=Path, required=True)
    baselines.set_defaults(function=pair_baselines)
    for command in (seal, baselines):
        command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Preserve existing review and scoring receipts")
    args.function(args)


if __name__ == "__main__":
    main()
