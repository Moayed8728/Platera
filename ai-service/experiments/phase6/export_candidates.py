"""Prepare a LOCAL private handoff bundle, not a public model release or activation."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
from data import write
from encoder import MODEL, REVISION, WEIGHTS_SHA256
from train_vision import PRETRAINED


def copy_immutable(source, target):
    """Avoid another physical copy of large immutable pinned public weights."""
    try:
        os.link(Path(source).resolve(), target)
    except OSError:
        shutil.copyfile(source, target)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.exists():
        p.error("Refusing to overwrite a frozen bundle")
    from huggingface_hub import snapshot_download, hf_hub_download
    root = Path(__file__).resolve().parents[3]
    args.out.mkdir(parents=True)
    for kind, directory in (("matching", "matching-run-v1"), ("vision", "vision-run-v1"), ("classical", "classical-vision-v3"), ("calibration", "matching-calibration-v1")):
        folder = root / "artifacts/phase6" / directory
        manifest = json.loads((folder / "manifest.json").read_text())
        target = args.out / kind
        target.mkdir()
        for name, expected in manifest["files"].items():
            source = folder / name
            if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
                raise ValueError("Source artifact integrity failure: " + name)
            shutil.copyfile(source, target / name)
        shutil.copyfile(folder / "manifest.json", target / "manifest.json")
    # Copy already downloaded pinned public weights; do not download another model.
    snapshot = Path(snapshot_download(MODEL, revision=REVISION, token=False, local_files_only=True))
    dest = args.out / "pretrained/e5"
    dest.mkdir(parents=True)
    for source in snapshot.iterdir():
        if source.is_file() and source.suffix in (".json", ".txt", ".model", ".safetensors"):
            copy_immutable(source, dest / source.name)
    if hashlib.sha256((dest / "model.safetensors").read_bytes()).hexdigest() != WEIGHTS_SHA256:
        raise ValueError("Encoder weights differ")
    sources = {MODEL: {"revision": REVISION, "license": "MIT (publisher card)", "weightsSha256": WEIGHTS_SHA256}}
    vision = json.loads((args.out / "vision/report.json").read_text())["methods"]
    for name, (_, repo, revision) in PRETRAINED.items():
        source = hf_hub_download(repo, "model.safetensors", revision=revision, token=False, local_files_only=True)
        dest = args.out / "pretrained" / name
        dest.mkdir()
        copy_immutable(source, dest / "model.safetensors")
        if hashlib.sha256((dest / "model.safetensors").read_bytes()).hexdigest() != vision[name]["pretrainedWeightsSha256"]:
            raise ValueError("Backbone differs")
        sources[repo] = {"revision": revision, "license": "Apache-2.0 (publisher card)",
                         "weightsSha256": vision[name]["pretrainedWeightsSha256"]}
    # Preserve upstream notices/cards at the exact weights revisions for local review.
    notices = args.out / "upstream-notices"
    notices.mkdir()
    for index, (repo, info) in enumerate(sources.items()):
        card = hf_hub_download(repo, "README.md", revision=info["revision"], token=False)
        shutil.copyfile(card, notices / f"{index}-model-card.md")
    write(args.out / "sources.json", sources)
    write(args.out / "catalog.json", json.loads((root / "docs/evaluation/phase6/matching-development-v1/dataset.json").read_text())["catalog"])
    write(args.out / "nlp-knowledge.json", json.loads((root / "docs/evaluation/phase6/request-patterns-development.json").read_text())["foods"])
    shutil.copytree(root / "ai-service/experiments/phase6", args.out / "adapter", ignore=shutil.ignore_patterns(".venv", "__pycache__"))
    write(args.out / "BUNDLE-MANIFEST.json", {"productionActivation": "WITHHELD", "academicApproval": "UNCONFIRMED",
          "freshIndependentEvaluation": "REQUIRED", "scope": "Local development handoff only; no protected images, labels, user records or secrets",
          "sourceBase": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
          "sourceState": "Working tree at export; exact adapter files hashed below. Final commit supplied in handoff.",
          "files": {str(f.relative_to(args.out)).replace("\\", "/"): hashlib.sha256(f.read_bytes()).hexdigest()
                    for f in sorted(args.out.rglob("*")) if f.is_file()}})
    print(json.dumps({"bundle": str(args.out), "files": sum(1 for f in args.out.rglob("*") if f.is_file()),
                      "bytes": sum(f.stat().st_size for f in args.out.rglob("*") if f.is_file()), "productionActivation": "WITHHELD"}))


if __name__ == "__main__":
    main()
