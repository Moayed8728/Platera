"""Copy verified development receipts and chart existing results; never train or score."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from data import write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--figures", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or args.figures.exists():
        parser.error("Refusing to overwrite publication")
    root = Path(__file__).resolve().parents[3]
    args.out.mkdir(parents=True)
    args.figures.mkdir(parents=True)
    receipts = {}
    for name in ("matching", "vision"):
        source = root / f"artifacts/phase6/{name}-run-v1"
        manifest = json.loads((source / "manifest.json").read_text())
        for file, expected in manifest["files"].items():
            if hashlib.sha256((source / file).read_bytes()).hexdigest() != expected:
                raise ValueError(f"Frozen {name} artifact mismatch: {file}")
        dest = args.out / name
        dest.mkdir()
        for file in ("report.json", "protocol.json", "manifest.json"):
            shutil.copyfile(source / file, dest / file)
        if name == "vision":
            shutil.copyfile(source / "data-manifest.json", dest / "data-manifest.json")
        else:
            shutil.copyfile(source / "predictions.json", dest / "predictions.json")
        receipts[name] = manifest
    # Charts are a rendering of saved receipts, never a new experiment.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    m = json.loads((args.out / "matching/report.json").read_text())["methods"]
    v = json.loads((args.out / "vision/report.json").read_text())["methods"]
    fig, ax = plt.subplots(figsize=(10, 5))
    names = list(m)
    bars = ax.barh(names, [100 * m[k]["nameAccuracy"] for k in names])
    ax.bar_label(bars, labels=[f'{m[k]["namesCorrect"]}/308' for k in names], padding=3)
    ax.set(xlim=(0, 110), xlabel="Development name accuracy (%)", title="Synthetic development only: full 48-item catalog")
    fig.tight_layout(); fig.savefig(args.figures / "matching-comparison.png", dpi=160); plt.close(fig)
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    for ax, name in zip(axes.flat, [k for k in m if "curve" in m[k]], strict=True):
        curve = m[name]["curve"]
        ax.plot([p["epoch"] for p in curve], [p["weightedTrainLoss"] for p in curve], label="Train")
        ax.plot([p["epoch"] for p in curve], [p["weightedValidationLoss"] for p in curve], label="Development validation")
        ax.axvline(m[name]["bestEpoch"], linestyle="--", color="grey")
        ax.set(title=name, xlabel="Epoch", ylabel="Weighted BCE"); ax.legend()
    fig.tight_layout(); fig.savefig(args.figures / "matching-curves.png", dpi=160); plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    names = list(v)
    axes[0].bar(names, [100 * v[k]["knownAccuracy"] for k in names]); axes[0].tick_params(axis="x", rotation=25)
    axes[0].set(ylim=(90, 100), ylabel="Known development accuracy (%)", title="1190 known development images")
    for cap in (.05, .02):
        rows = [next(r for r in v[k]["rejectionComparisons"] if r["cap"] == cap and r["method"] == "max-softmax") for k in names]
        axes[1].plot(names, [100 * r["knownCoverage"] for r in rows], marker="o", label=f"Calibrated OOD cap {cap:.0%}")
    axes[1].set(ylim=(0, 105), ylabel="Known coverage (%)", title="Same validation used to select thresholds")
    axes[1].tick_params(axis="x", rotation=25); axes[1].legend()
    fig.tight_layout(); fig.savefig(args.figures / "vision-accuracy-coverage.png", dpi=160); plt.close(fig)
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    for ax, name in zip(axes, [k for k in v if v[k].get("headTrainingCurve")], strict=True):
        curve = v[name]["headTrainingCurve"]
        ax.plot([p["epoch"] for p in curve], [p["trainLossIncludingOutlierExposure"] for p in curve], label="Train + OE")
        ax.plot([p["epoch"] for p in curve], [p["knownValidationLoss"] for p in curve], label="Known development")
        ax.set(title=name, xlabel="Epoch", ylabel="Cross entropy"); ax.legend()
    fig.tight_layout(); fig.savefig(args.figures / "vision-curves.png", dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(6, 5))
    image = ax.imshow(np.array(v["efficientnet-b0"]["knownConfusion"]), cmap="Blues")
    classes = json.loads((args.out / "vision/report.json").read_text())["classes"]
    ax.set(xticks=range(6), yticks=range(6), xticklabels=classes, yticklabels=classes,
           xlabel="Predicted", ylabel="Expected", title="EfficientNet: development confusion")
    ax.tick_params(axis="x", rotation=35)
    for i, row in enumerate(v["efficientnet-b0"]["knownConfusion"]):
        for j, value in enumerate(row):
            ax.text(j, i, str(value), ha="center", va="center", color="white" if value > 100 else "black")
    fig.colorbar(image, ax=ax); fig.tight_layout(); fig.savefig(args.figures / "vision-confusion.png", dpi=160); plt.close(fig)
    write(args.out / "publication-manifest.json", {"productionActivation": "WITHHELD", "academicApproval": "UNCONFIRMED",
          "files": {str(p.relative_to(args.out)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in sorted(args.out.rglob("*")) if p.is_file()},
          "figures": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(args.figures.iterdir())}})
    print("Verified saved artifacts; published receipts and 5 charts without rerunning experiments")


if __name__ == "__main__":
    main()
