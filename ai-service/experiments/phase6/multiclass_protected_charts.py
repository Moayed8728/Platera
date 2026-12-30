"""Render the two shortlisted candidates from frozen and reviewed aggregate receipts."""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import MultipleLocator, PercentFormatter

from multiclass_corpus import hash_file, read_json


CANDIDATES = (
    ("dino-adapted", "DINOv2-S Adapted", "#126087",
     "9cf085dc97bb2dcd448aa50581908bdb7b6c2f28573b0e2e0e6914f584e786aa"),
    ("efficientnet-b0", "EfficientNet-B0", "#a14823",
     "203d9f37cce6e044d4913514cfae6944ed6698ba2fa2ca7f47fa0f81f8616a3e"),
)


def load_runs(root, result_dir):
    runs, scored_digests = [], set()
    for candidate, name, color, digest in CANDIDATES:
        folder = root / candidate
        receipt = read_json(folder / "receipt.json")
        if hash_file(folder / "receipt.json") != digest or hash_file(folder / "report.json") != receipt["files"]["report.json"]:
            raise ValueError(f"Frozen training evidence differs for {candidate}")
        run = read_json(folder / "report.json")
        scored = None
        if result_dir:
            evidence = read_json(result_dir / f"{candidate}.json")
            if (evidence["candidate"] != candidate or evidence["candidateWeightsSha256"] != run["weightsSha256"]
                    or set(evidence["results"]) != {"dataset-1"}):
                raise ValueError("The test annotation must be from the same frozen models and Dataset 1-only study")
            scored_digests.add(evidence["testManifestSha256"])
            scored = evidence["results"]["dataset-1"]["multiclass"]
        runs.append((name, color, run, scored))
    if len(scored_digests) > 1:
        raise ValueError("Compare candidates scored on the same reviewed manifest")
    return runs


def draw(runs, metric, page, title, output, pdf):
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11, "pdf.fonttype": 42,
        "text.color": "#182738", "axes.labelcolor": "#2d4456", "axes.spines.top": False,
        "axes.spines.right": False, "axes.spines.left": False, "grid.color": "#dce5ec", "axes.axisbelow": True,
    })
    fig, ax = plt.subplots(figsize=(11.7, 8.3))
    fig.subplots_adjust(left=.105, right=.94, top=.775, bottom=.24)
    fig.text(.075, .95, "PLATERA / DATASET 1 PROTECTED VISION STUDY", fontsize=9, weight="bold", color="#486478")
    fig.text(.075, .89, title, fontsize=25, weight="bold")
    fig.text(.075, .845, "Two frozen candidates · both selected at epoch 10", fontsize=11, color="#435c70")
    accuracy = metric == "Accuracy"
    factor = 100 if accuracy else 1
    for name, color, run, _ in runs:
        epochs = [row["epoch"] for row in run["history"]]
        selected = next(row for row in run["history"] if row["epoch"] == run["bestEpoch"])
        for split, line, marker in (("train", "-", "o"), ("validation", "--", "s")):
            key = split + metric
            ax.plot(epochs, [row[key] * factor for row in run["history"]], label=f"{name} · {split.title()}",
                    color=color, linestyle=line, marker=marker, markersize=4, lw=2)
            ax.scatter(selected["epoch"], selected[key] * factor, facecolors="white", edgecolors=color,
                       marker=marker, s=80, lw=1.7, zorder=4)
    ax.axvspan(7.5, 10.42, color="#edf3f7", zorder=0)
    for epoch in {run["bestEpoch"] for _, _, run, _ in runs}:
        ax.axvline(epoch, linestyle=":", color="#526a7b")
    ax.text(7.65, .94, "Partial fine-tuning", transform=ax.get_xaxis_transform(), fontsize=9, color="#405b70")
    ax.set(xlabel="Epoch", xlim=(.8, 10.42), ylabel="Accuracy (%)" if accuracy else "Loss")
    ax.xaxis.set_major_locator(MultipleLocator(1))
    if accuracy:
        ax.set_ylim(74, 100)
        ax.yaxis.set_major_formatter(PercentFormatter(100))
    else:
        ax.set_ylim(bottom=0)
    ax.grid(axis="y")
    ax.legend(ncol=2, loc="upper left", bbox_to_anchor=(0, -.13), frameon=False, borderaxespad=0, fontsize=9)
    if all(scored for _, _, _, scored in runs):
        values = [f"{name} {scored['accuracy']:.2%}" if accuracy else f"{name} {scored['loss']:.4f}"
                  for name, _, _, scored in runs]
        note = f"Protected Dataset 1 {'accuracy' if accuracy else 'cross-entropy'}  ·  " + "  ·  ".join(values)
    else:
        note = "Protected Dataset 1 results pending independent manifest approval. Dataset 2 excluded."
    fig.text(.075, .086, note, fontsize=9.5, color="#405a6d")
    footer = "Frozen development reports · 51 trained classes"
    if not accuracy:
        footer += " · Training uses weighted smoothed cross-entropy. Validation uses ordinary cross-entropy."
    fig.text(.075, .040, footer, fontsize=8.5, color="#597082")
    fig.text(.94, .040, f"{page:02d} / 02", ha="right", fontsize=8.5, color="#597082")
    fig.savefig(output, dpi=320, facecolor="white")
    pdf.savefig(fig, facecolor="white")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-root", type=Path, required=True)
    parser.add_argument("--scoring-results", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    runs = load_runs(args.frozen_root, args.scoring_results)
    args.out.mkdir(parents=True, exist_ok=False)
    pdf = args.out / "platera-dataset1-vision-graphs.pdf"
    with PdfPages(pdf, metadata={"Title": "PLATERA | Dataset 1 vision candidates"}) as document:
        draw(runs, "Loss", 1, "Training and validation loss", args.out / "01-loss.png", document)
        draw(runs, "Accuracy", 2, "Training and validation accuracy", args.out / "02-accuracy.png", document)
    print(pdf.resolve())


if __name__ == "__main__":
    main()
