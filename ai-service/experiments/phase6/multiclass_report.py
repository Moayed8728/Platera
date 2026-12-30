"""Measure a source-removal control and publish reports from saved metrics."""

import argparse
import csv
from pathlib import Path

import numpy as np
import torch
from torch import nn

from multiclass_corpus import SOURCES, hash_file, read_json, write_json
from multiclass_train import balanced_loss_weights, evaluate, fit_epoch


def source_probe(args):
    manifest = read_json(args.corpus / "manifest.json")
    classes = manifest["classes"]
    rows = {r["index"]: r for r in manifest["rows"]}
    with np.load(args.features) as packed:
        original, features = packed["indices"], packed["values"]
    expected = {i for i, row in rows.items() if row["split"] in ("train", "validation")}
    if len(original) != len(expected) or set(original) != expected:
        raise ValueError("Frozen feature cache does not match the development manifest")
    positions = np.arange(len(original))
    labels = np.array([classes.index(rows[i]["label"]) for i in original])
    sources = np.array([rows[i]["source"] for i in original])
    train = np.array([rows[i]["split"] == "train" for i in original])
    control = {}
    device = torch.device("cpu")
    torch.set_num_threads(4)

    def experiment(train_ids, val_ids):
        torch.manual_seed(260630)
        rng = np.random.default_rng(260630)
        model = nn.Module()
        model.backbone = nn.Identity()
        model.head = nn.Sequential(nn.Dropout(.2), nn.Linear(features.shape[1], len(classes)))
        optimizer = torch.optim.AdamW(model.parameters(), lr=.003, weight_decay=.02)
        scaler = torch.amp.GradScaler("cuda", enabled=False)
        weights = balanced_loss_weights(train_ids, labels, sources, len(features))
        for _ in range(8):
            fit_epoch(model, None, rng.permutation(train_ids), labels, weights, optimizer, scaler, 512,
                      device, cache=features, mode="head")
        model.eval()
        with torch.inference_mode():
            prediction = model.head(torch.from_numpy(features[val_ids])).numpy()
        return evaluate(prediction, labels[val_ids], sources[val_ids], classes)

    for source in SOURCES:
        isolated = positions[train & np.array([source not in rows[i]["groupSources"] for i in original])]
        shared = np.isin(labels, np.unique(labels[isolated]))
        val_ids = positions[(~train) & (sources == source) & shared]
        if len(isolated) and len(val_ids):
            control[source] = {"trainWithSource": int(train.sum()), "trainWithoutSource": len(isolated),
                               "validation": len(val_ids), "sharedLabels": sorted({classes[i] for i in labels[val_ids]}),
                               "withSource": experiment(positions[train], val_ids),
                               "withoutSource": experiment(isolated, val_ids)}
            print(f"{source}: n={len(val_ids)}, within {control[source]['withSource']['accuracy']:.2%}, "
                  f"source-removed {control[source]['withoutSource']['accuracy']:.2%}", flush=True)
    write_json(args.out, {"method": "Frozen DINO head, fixed 8 epochs. Score the same shared-label validation rows.",
                          "manifestSha256": hash_file(args.corpus / "manifest.json"),
                          "featureCacheSha256": hash_file(args.features), "sources": control})


def report(args):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.ticker import PercentFormatter

    audit = read_json(args.corpus / "audit.json")
    models = []
    for path in sorted(args.training.glob("*/report.json")):
        result = read_json(path)
        if result["manifestSha256"] != audit["manifestSha256"] or result["holdoutSource"] is not None:
            raise ValueError("Comparison requires the same unified development corpus")
        calibrated = path.with_name("calibration.json")
        models.append((result, read_json(calibrated) if calibrated.is_file() else None))
    if not models:
        raise ValueError("At least one completed candidate is required")
    models.sort(key=lambda item: item[0]["metrics"]["validation"]["macroF1"], reverse=True)
    args.out.mkdir(parents=True, exist_ok=False)
    probe = read_json(args.source_probe) if args.source_probe else None
    if probe and probe["manifestSha256"] != audit["manifestSha256"]:
        raise ValueError("Source control belongs to a different corpus")
    write_json(args.out / "audit.json", audit)
    write_json(args.out / "model-results.json", {
        "scope": "Development only. No protected examples scored. Activation withheld.",
        "corpusSha256": audit["manifestSha256"], "models": [
            result | {"cameraCalibration": cfg} for result, cfg in models],
    })
    if probe:
        write_json(args.out / "source-control.json", probe)
    fields = ("label", "source", "raw", "train", "validation", "calibration")
    with (args.out / "class-and-source-counts.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for name in audit["classes"]:
            for source in SOURCES:
                writer.writerow({"label": name, "source": source,
                                 "raw": audit["rawCounts"][name].get(source, 0),
                                 **{part: audit["partitionCounts"][name].get(f"{source}/{part}", 0)
                                    for part in fields[3:]}})

    plt.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42, "font.size": 10,
                        "axes.spines.top": False, "axes.spines.right": False,
                        "grid.alpha": .23, "axes.axisbelow": True})
    blue, orange, teal = "#16709c", "#aa501a", "#1d7a69"
    pdf_path = args.out / "multiclass-development-report.pdf"
    with PdfPages(pdf_path, metadata={"Title": "PLATERA 51-class camera development"}) as pdf:
        fig, axes = plt.subplots(1, 2, figsize=(13, 7), layout="constrained")
        names = [m["candidate"] for m, _ in models]
        pos = np.arange(len(names))
        for i, (metric, title) in enumerate((("accuracy", "Accuracy"), ("macroF1", "Macro F1"))):
            axes[0].barh(pos + (-.15 if i == 0 else .15),
                         [m["metrics"]["validation"][metric] for m, _ in models], .26,
                         label=title, color=(blue, teal)[i])
        axes[0].set(yticks=pos, yticklabels=names, xlim=(0, 1), title="Grouped validation results")
        axes[0].invert_yaxis()
        axes[0].xaxis.set_major_formatter(PercentFormatter(1))
        axes[0].legend()
        split_counts = audit["countBySplit"]
        axes[1].bar(list(split_counts), list(split_counts.values()), color=blue)
        for i, value in enumerate(split_counts.values()):
            axes[1].text(i, value + max(split_counts.values()) * .014, f"{value:,}", ha="center")
        axes[1].set(title=f"Corpus of {len(audit['classes'])} development classes", ylabel="Images",
                    ylim=(0, max(split_counts.values()) * 1.12))
        fig.suptitle("PLATERA multiclass vision | Development evidence", fontweight="bold", fontsize=19)
        pdf.savefig(fig)
        plt.close(fig)
        for model, config in models:
            history, best = model["history"], model["bestEpoch"]
            fig, axes = plt.subplots(2, 2, figsize=(13, 8), layout="constrained")
            for ax, metric, title in ((axes[0, 0], "Loss", "Loss by epoch"),
                                      (axes[0, 1], "Accuracy", "Accuracy by epoch")):
                for series, color in (("train", blue), ("validation", orange)):
                    ax.plot([r["epoch"] for r in history], [r[series + metric] for r in history],
                            label=series.title(), color=color, marker="o", markersize=3)
                ax.axvline(best, ls=":", color="#526575", label="Selected epoch")
                ax.set(title=title, xlabel="Epoch")
                ax.grid(axis="y")
                ax.legend()
                if metric == "Accuracy":
                    ax.yaxis.set_major_formatter(PercentFormatter(1))
            val = model["metrics"]["validation"]
            names, sources = list(val["bySource"]), list(val["bySource"].values())
            axes[1, 0].bar(names, [r["accuracy"] for r in sources], color=blue)
            axes[1, 0].set(title="Validation accuracy by source", ylim=(0, 1))
            axes[1, 0].yaxis.set_major_formatter(PercentFormatter(1))
            axes[1, 1].axis("off")
            lines = [f"Selected epoch {best}/{model['epochsRun']}",
                     f"Macro F1 {val['macroF1']:.3f}    Weighted F1 {val['weightedF1']:.3f}",
                     f"Balanced accuracy {val['balancedAccuracy']:.1%}",
                     f"Macro precision {val['macroPrecision']:.1%}    Macro recall {val['macroRecall']:.1%}",
                     f"Parameters {model['parameterCount']:,}    Model latency p50 {model['latencyModelOnlyMs']['p50']:.2f} ms",
                     f"Training duration {model['trainingDurationSeconds'] / 60:.1f} min",
                     "Training uses weighted smoothed CE. Validation uses plain CE."]
            if config:
                gate = config["comparison"][config["score"]]["check"]
                lines += [f"Separate calibration check ({config['score']})", *[
                    f"{label}: {gate[key]['count']}/{gate[key]['of']}"
                    for key, label in (
                        ("acceptedAccuracy", "Accepted known images correct"), ("coverage", "Known coverage"),
                        ("trainedUnsupportedFalseAcceptance", "Unsupported produce accepted"),
                        ("unfamiliarFalseAcceptance", "Synthetic controls accepted"))]]
            else:
                lines.append("Calibration unavailable")
            axes[1, 1].text(0, 1, "\n".join(lines), va="top", linespacing=1.55)
            fig.suptitle(model["candidate"], fontsize=19, fontweight="bold")
            pdf.savefig(fig)
            plt.close(fig)

            matrix = np.array(val["confusion"], dtype=float)
            totals = matrix.sum(1, keepdims=True)
            normalized = np.divide(matrix, totals, out=np.zeros_like(matrix), where=totals > 0)
            fig, ax = plt.subplots(figsize=(12, 11), layout="constrained")
            im = ax.imshow(normalized, cmap="Blues", vmin=0, vmax=1, interpolation="nearest")
            classes = model["classes"]
            ax.set(xticks=range(len(classes)), yticks=range(len(classes)), xticklabels=classes,
                   yticklabels=classes, xlabel="Predicted class", ylabel="Actual class",
                   title=f"{model['candidate']} | Grouped validation confusion")
            ax.tick_params(axis="x", labelrotation=90, labelsize=7)
            ax.tick_params(axis="y", labelsize=7)
            fig.colorbar(im, ax=ax, shrink=.75, label="Share of actual class")
            pdf.savefig(fig)
            plt.close(fig)
        if probe:
            names = list(probe["sources"])
            figures = list(probe["sources"].values())
            fig, ax = plt.subplots(figsize=(11, 5), layout="constrained")
            for i, (key, title) in enumerate((("withSource", "Trained with source"), ("withoutSource", "Source and related groups removed"))):
                ax.bar(np.arange(len(names)) + (-.16 if i == 0 else .16),
                       [r[key]["accuracy"] for r in figures], .30, label=title, color=(blue, orange)[i])
            ax.set(xticks=np.arange(len(names)), xticklabels=[f"{n} ({r['validation']} images)" for n, r in zip(names, figures)],
                   title="Frozen DINO source-removal control | Same images in each paired comparison",
                   ylim=(0, 1))
            ax.yaxis.set_major_formatter(PercentFormatter(1))
            ax.legend()
            pdf.savefig(fig)
            plt.close(fig)
    print(f"{pdf_path.resolve()} ({len(models)} completed candidates)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    probe = commands.add_parser("source-probe")
    probe.add_argument("--features", type=Path, required=True)
    probe.set_defaults(function=source_probe)
    reports = commands.add_parser("report")
    reports.add_argument("--training", type=Path, required=True)
    reports.add_argument("--source-probe", type=Path)
    reports.set_defaults(function=report)
    for command in (probe, reports):
        command.add_argument("--corpus", type=Path, required=True)
        command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a new evidence destination")
    args.function(args)


if __name__ == "__main__":
    main()
