"""Publish aggregate pilot evidence without redistributing source material."""
import argparse
import json
from collections import Counter
from pathlib import Path

from splits import hash_file, write_json


def read(path):
    return json.loads(path.read_bytes())


def publish(root, out, figure):
    reports, inventories = {}, {}
    for name in ("matching-run-v1", "matching-run-v2", "vision-run-v2", "vision-run-v3"):
        location = root / name
        reports[name] = read(location / "report.json")
        inventories[name] = {path.name: hash_file(path) for path in sorted(location.iterdir()) if path.is_file()
                             and path.suffix in {".json", ".safetensors"}}
    reports["vision-reference"] = read(root / "vision-reference.json")
    reports["nlp-v7"] = read(root / "nlp-v7-final.json")
    datasets = {}
    for number in (1, 2):
        path = root / f"matching-data-v{number}.json"
        value = read(path)
        datasets[path.name] = {"sha256": hash_file(path), **{key: value[key] for key in
            ("sizes", "labelsBySplit", "languagesBySplit", "sourceIndexSha256", "conceptManifestSha256", "previousDatasetSha256")
            if key in value}, "origins": dict(Counter(row["origin"] for row in value["rows"])),
            "brandOrFamilyGroups": len({row["group"] for row in value["rows"]})}
    manifest = root / "photos-v2/manifest.json"
    partition = read(root / "vision-run-v2/partition.json")
    datasets["photos-v2"] = {"manifestSha256": hash_file(manifest),
        "acquired": dict(Counter(row["label"] for row in read(manifest)["files"])),
        "authorsAfterDuplicateFilter": len({row["group"] for row in partition["rows"]}),
        "retained": {split: dict(Counter(row["label"] for row in partition["rows"] if row["split"] == split))
                     for split in ("train", "select", "calibrate", "benchmark")}}
    write_json(out, {"status": "DEVELOPMENT_EXPERIMENTS_ONLY; NO SUBMISSION OR ACTIVATION",
                     "datasets": datasets, "artifactSha256": inventories, "reports": reports})
    chart(reports, figure)


def chart(reports, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
    match = reports["matching-run-v2"]["methods"]
    for name in ("linear", "ann", "dnn"):
        curve = match[name]["curve"]
        axes[0, 0].plot([r["epoch"] for r in curve], [r["selectionLoss"] for r in curve], label=name)
    axes[0, 0].set(title="Matching model selection", xlabel="Epoch", ylabel="Listwise loss")
    axes[0, 0].legend()
    methods = list(match)
    axes[0, 1].bar(methods, [100 * match[m]["benchmark"]["knownCorrect"] /
                             match[m]["benchmark"]["known"] for m in methods])
    axes[0, 1].set(title="Matching known-title recall", ylabel="Recall (%)", ylim=(0, 100))
    axes[0, 1].tick_params(axis="x", labelrotation=22)
    photo = reports["vision-run-v2"]["methods"]
    for name, data in photo.items():
        curve = data["curve"]
        axes[1, 0].plot([r["epoch"] for r in curve], [r["classBalancedSelectionLoss"] for r in curve], label=name)
    axes[1, 0].set(title="Photo model selection at 128 px", xlabel="Epoch", ylabel="Class-balanced loss")
    axes[1, 0].legend()
    for name, data in photo.items():
        values = data["benchmark"]["energy+prototype"]
        axes[1, 1].scatter(100 * values["unknownAccepted"] / values["unknown"],
                           100 * values["knownAccepted"] / values["known"], label=name)
    axes[1, 1].axvline(2, color="grey", linestyle=":")
    axes[1, 1].axhline(85, color="grey", linestyle=":")
    axes[1, 1].set(title="Photo gate on 38 known and 48 unknowns", xlabel="Unknown acceptance (%)",
                   ylabel="Known coverage (%)", xlim=(-1, 100), ylim=(0, 100))
    axes[1, 1].legend()
    figure.suptitle("PLATERA recovery pilots • weak source labels")
    figure.savefig(path, dpi=140)
    plt.close(figure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--figure", type=Path, required=True)
    args = parser.parse_args()
    publish(args.root, args.out, args.figure)
