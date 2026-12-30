"""Run lightweight lexical references or render completed matching evidence."""

import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import PercentFormatter
import numpy as np

from semantic_ranker import lexical_bank
from semantic_train import compare, compatible_manifest
from splits import SPLITS, hash_file, write_json


def lexical_reference(data, digest):
    x, sparse, _ = lexical_bank([r["text"] for r in data["rows"]], data["catalog"])
    indices = {s: np.array([i for i, row in enumerate(data["rows"]) if row["split"] == s]) for s in SPLITS}
    return compare(data, {"datasetSha256": digest, "scope": "CPU lexical references only"},
                   {}, {"aliases": x[:, :, 5], "rapidfuzz": x[:, :, 0], "sparse": sparse}, indices)


def render(results, out):
    with (out / "benchmark-metrics.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        methods = results["methods"]
        keys = [key for key, value in next(iter(methods.values()))["benchmark"].items()
                if isinstance(value, (int, float))]
        writer.writerow(["method", "scope", *keys])
        for name, values in methods.items():
            for scope, metrics in [("all", values["benchmark"]), *values["byLanguage"].items(),
                                   *values["bySource"].items(), *values["byKind"].items()]:
                writer.writerow([name, scope, *(metrics[key] for key in keys)])
    with (out / "outcome-metrics.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("method", "outcome", "precision", "recall", "f1", "support"))
        for name, values in methods.items():
            for label, metrics in values["benchmark"]["classes"].items():
                writer.writerow([name, label, *(metrics[key] for key in ("precision", "recall", "f1", "support"))])
    with PdfPages(out / "PLATERA-SEMANTIC-RECOVERY.pdf",
                  metadata={"Title": "PLATERA | Phase 6 semantic matching development evidence"}) as pdf:
        plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False})
        figure, ax = plt.subplots(figsize=(10, 6))
        figure.subplots_adjust(top=.76, bottom=.22, left=.11, right=.96)
        figure.text(.10, .90, "Phase 6 ingredient matching", fontsize=23, weight="bold")
        headline = "Current development benchmark" if results.get("training") else "CPU lexical references on the new development benchmark"
        figure.text(.10, .83, headline, fontsize=10, color="#34566d")
        styles = (("accuracy", "Exact answer accuracy", "#164d74"),
                  ("macroDecisionF1", "Outcome macro F1", "#937018"),
                  ("macroExactLabelF1", "Exact-label macro F1", "#26776c"))
        for i, (field, label, color) in enumerate(styles):
            ax.bar(np.arange(len(methods)) + (i - 1) * .23,
                   [method["benchmark"][field] for method in methods.values()], .22, color=color, label=label)
        ax.set_xticks(np.arange(len(methods)), list(methods), rotation=18, ha="right")
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.set_ylim(0, 1)
        ax.legend(frameon=False, loc="upper right", fontsize=9)
        ax.grid(axis="y", alpha=.2)
        count = next(iter(methods.values()))["benchmark"]["total"]
        figure.text(.10, .06, f"{count} development benchmark titles. Protected results are recorded in a separate study.")
        save(figure, pdf, out / "benchmark-comparison.png")
        figure, axis = plt.subplots(figsize=(10, 6))
        figure.subplots_adjust(top=.73, bottom=.17, left=.11, right=.95)
        figure.text(.10, .90, "Supported recognition and rejection", fontsize=20, weight="bold")
        values = [r["benchmark"] for r in methods.values()]
        axis.bar(np.arange(len(values))-.16, [x["supportedCorrect"]/x["supported"] for x in values],
                 .31, color="#164d74", label="Correct supported ingredients")
        axis.bar(np.arange(len(values))+.16, [x["unsupportedAccepted"]/x["unsupported"] for x in values],
                 .31, color="#a84824", label="Unsupported false acceptance")
        axis.set_xticks(np.arange(len(methods)), list(methods), rotation=18, ha="right")
        axis.set_ylim(0, 1)
        axis.yaxis.set_major_formatter(PercentFormatter(1))
        axis.legend(frameon=False)
        axis.grid(axis="y", alpha=.2)
        save(figure, pdf, out / "recognition-and-false-acceptance.png")
        columns = min(4, len(methods))
        height = (len(methods) + columns - 1) // columns
        figure, axes = plt.subplots(height, columns, squeeze=False, figsize=(11, 3 + 2 * height), layout="constrained")
        figure.suptitle("Decision outcome confusion matrices", fontsize=17, weight="bold")
        labels = ("MATCH", "NO_MATCH", "ASK")
        for i, axis in enumerate(axes.flat):
            if i >= len(methods):
                axis.set_axis_off()
                continue
            name, item = list(methods.items())[i]
            cells = item["benchmark"]["decisionConfusion"]
            axis.imshow(cells, cmap="Blues")
            axis.set_title(name, fontsize=11)
            axis.set_xticks(range(3), labels, rotation=35, ha="right", fontsize=7)
            axis.set_yticks(range(3), labels if i % columns == 0 else ("", "", ""), fontsize=7)
            axis.set_xlabel("Predicted outcome", fontsize=8)
            if i % columns == 0:
                axis.set_ylabel("Reference outcome", fontsize=8)
            for r, row in enumerate(cells):
                for c, value in enumerate(row):
                    axis.text(c, r, value, ha="center", va="center", fontsize=10,
                              color="white" if value >= .60 * max(map(max, cells)) else "#142c3a")
        save(figure, pdf, out / "decision-confusions.png")
        if results.get("training"):
            for measure, fields in (
                    ("Loss", ("trainingObjective", "validationCrossEntropy")),
                    ("Accuracy", ("trainingTopDecisionAccuracy", "validationTopDecisionAccuracy"))):
                figure, axis = plt.subplots(figsize=(11, 6))
                axis.set(xlabel="Epoch", ylabel=measure, title=f"Training and validation {measure.lower()}")
                for name, record in results["training"].items():
                    history = record["history"]
                    for line, field in zip(("-", "--"), fields, strict=True):
                        axis.plot([p["epoch"] for p in history], [p[field] for p in history],
                                  line, label=f"{name} {field}")
                if measure == "Accuracy":
                    axis.yaxis.set_major_formatter(PercentFormatter(1))
                axis.legend(frameon=False, fontsize=7)
                axis.grid(alpha=.2)
                save(figure, pdf, out / f"{measure.lower()}-curves.png")


def save(figure, pdf, png):
    figure.savefig(png, dpi=320, facecolor="white")
    pdf.savefig(figure, facecolor="white")
    plt.close(figure)


if __name__ == "__main__":
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--training-receipt", type=Path)
    args = parser.parse_args()
    digest = hash_file(args.data)
    data = compatible_manifest(args.data)
    if args.training_receipt:
        results = json.loads(args.training_receipt.read_bytes())
        if results["configuration"]["datasetSha256"] != digest or not results.get("training"):
            raise ValueError("Training receipt must match the development manifest")
    else:
        results = lexical_reference(data, digest)
    args.out.mkdir(parents=True, exist_ok=False)
    write_json(args.out / "evaluation.json", results)
    render(results, args.out)
