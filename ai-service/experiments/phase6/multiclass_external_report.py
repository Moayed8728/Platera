"""Render private reports from a completed external evaluation, without inference."""

import argparse
import csv
from pathlib import Path
from textwrap import wrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import PercentFormatter
import numpy as np

from multiclass_corpus import hash_file, read_json, write_json
from multiclass_external_audit import FROZEN_RECEIPTS
from multiclass_protected_charts import CANDIDATES, load_runs


def page(title, subtitle):
    figure = plt.figure(figsize=(11.7, 8.3), facecolor="white")
    figure.text(.065, .95, "PLATERA  /  PHASE 6 EXTERNAL VISION", color="#486478", fontsize=10, weight="bold")
    figure.text(.065, .89, title, color="#182738", fontsize=24, weight="bold")
    figure.text(.065, .844, subtitle, color="#486478", fontsize=10)
    return figure


def save(figure, pdf, out, name):
    figure.savefig(out / f"{name}.png", dpi=320, facecolor="white")
    pdf.savefig(figure, facecolor="white")
    plt.close(figure)


def history(runs, combined, key, pdf, out):
    accuracy = key == "Accuracy"
    unit = "Accuracy" if accuracy else "Loss"
    series = [f"{name}: {value['multiclass']['accuracy']:.2%}" if accuracy
              else f"{name}: {value['multiclass']['loss']:.4f}"
              for (_, name, _, _), value in zip(CANDIDATES, combined, strict=True)]
    figure = page(f"Training and validation {unit.lower()}", "External trained-class result  ·  " + "  ·  ".join(series))
    axis = figure.add_axes((.09, .20, .84, .56))
    for name, color, run, _ in runs:
        for split, style in (("train", "-"), ("validation", "--")):
            epochs = run["history"]
            values = [row[split+key] for row in epochs]
            axis.plot([row["epoch"] for row in epochs], values, style, color=color, marker="o",
                      label=f"{name} · {split}", linewidth=2)
            chosen = next(row for row in epochs if row["epoch"] == run["bestEpoch"])
            axis.scatter(chosen["epoch"], chosen[split+key], s=100, facecolor="white", edgecolor=color, zorder=3)
    axis.set(xlabel="Epoch", ylabel=unit)
    if accuracy:
        axis.yaxis.set_major_formatter(PercentFormatter(1))
    axis.grid(axis="y", alpha=.25)
    axis.legend(loc="upper center", bbox_to_anchor=(.5, -.14), ncol=2, frameon=False)
    figure.text(.065, .045, "Open markers indicate selected checkpoints. " + (
        "Test results are final measurements."
        if accuracy else "Training uses weighted smoothed cross-entropy. Validation and test use ordinary cross-entropy."))
    save(figure, pdf, out, f"training-validation-{unit.lower()}")


def grouped(figure, bounds, labels, values, percent, intervals=None):
    axis = figure.add_axes(bounds)
    positions = np.arange(len(labels))
    for index, (row, (_, name, color, _)) in enumerate(zip(values, CANDIDATES, strict=True)):
        if intervals:
            errors = np.array([[v - low for v, (low, _) in zip(row, intervals[index], strict=True)],
                               [high - v for v, (_, high) in zip(row, intervals[index], strict=True)]])
            errors = np.maximum(errors, 0)
        else:
            errors = None
        axis.bar(positions + (.34 * index - .17), row, width=.33, color=color, label=name, yerr=errors, capsize=3)
    axis.set_xticks(positions, labels)
    axis.legend(frameon=False, loc="upper left", fontsize=9)
    axis.set_axisbelow(True)
    axis.grid(axis="y", alpha=.2)
    if percent:
        axis.yaxis.set_major_formatter(PercentFormatter(1))
    return axis


def class_evidence(metrics, pdf, out, key, title):
    figure = page(f"{title} confusion matrix", "Full 51-label output space · counts · rows are reference labels")
    axis = figure.add_axes((.20, .17, .63, .61))
    names = list(metrics["perClass"])
    matrix = axis.imshow(metrics["confusion"], cmap="Blues", interpolation="nearest")
    # Confusions follow the frozen taxonomy order, independent of JSON key order.
    axis.set_xticks(range(len(names)), metrics["taxonomy"], rotation=90, fontsize=5)
    axis.set_yticks(range(len(names)), metrics["taxonomy"], fontsize=5)
    axis.set_xlabel("Predicted class")
    axis.set_ylabel("Reference class")
    figure.colorbar(matrix, ax=axis, fraction=.045, pad=.025)
    save(figure, pdf, out, f"confusion-{key}")


def table_csv(external, path):
    fields = ("candidate", "scope", "class", "n", "accuracy", "precision", "recall", "f1", "accuracy_low", "accuracy_high")
    with path.open("x", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(fields)
        for key, model in external["candidates"].items():
            for scope, metrics in model["results"].items():
                closed = metrics["multiclass"]
                if closed:
                    for name, row in closed["perClass"].items():
                        ci = row["accuracyInterval"]["wilson95"] or (None, None)
                        writer.writerow([key, scope, name, row["count"], row["accuracy"],
                                         row["precision"], row["recall"], row["f1"], *ci])


def operational_csv(external, path):
    with path.open("x", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(("candidate", "scope", "metric", "count", "denominator", "value", "lower95", "upper95"))
        for key, model in external["candidates"].items():
            for scope, metrics in model["results"].items():
                rates = {name: metrics[name] for name in ("sixClassRecognition", "acceptedSupportedAccuracy",
                                                          "supportedCoverage", "unsupportedCombinedFalseAcceptance")}
                rates.update(metrics["falseAcceptanceByCohort"])
                rates.update({f"supported-{ingredient}-{kind}": value
                              for ingredient, detail in metrics.get("supportedByIngredient", {}).items()
                              for kind, value in detail.items()})
                for name, row in rates.items():
                    bounds = row["wilson95"] or (None, None)
                    writer.writerow([key, scope, name, row["count"], row["of"], row["rate"], *bounds])
                for percentile, value in metrics["latencyMs"].items():
                    writer.writerow([key, scope, f"latency-{percentile}-ms", None, metrics["images"], value, None, None])


def extra_csv(external, runs, historical, out):
    for key, model in external["candidates"].items():
        with (out / f"confusion-{key}.csv").open("x", encoding="utf-8", newline="") as target:
            writer = csv.writer(target)
            writer.writerow(["reference / predicted", *external["classes"]])
            matrix = model["results"]["combined"]["multiclass"]["confusion"]
            writer.writerows([name, *row] for name, row in zip(external["classes"], matrix, strict=True))
    with (out / "classification.csv").open("x", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        metrics = ("count", "accuracy", "loss", "macroPrecision", "macroRecall", "macroF1")
        writer.writerow(("candidate", "scope", *metrics, "accuracy_lower95", "accuracy_upper95"))
        for (key, *_), (_, _, run, _), dataset1 in zip(CANDIDATES, runs, historical, strict=True):
            results = {"development-validation": run["metrics"]["validation"], "protected-dataset-1": dataset1}
            results.update({f"external-{scope}": row["multiclass"]
                            for scope, row in external["candidates"][key]["results"].items()})
            for scope, values in results.items():
                if values is not None:
                    interval = values.get("accuracyInterval", {}).get("wilson95") or (None, None)
                    writer.writerow([key, scope, *(values[metric] for metric in metrics), *interval])
    with (out / "paired-comparisons.csv").open("x", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        keys = ("n", "baselineKnownCorrect", "wins", "losses", "twoSidedMcNemarExactP", "significantImprovement")
        writer.writerow(("candidate", "comparison", "scope", *keys))
        for key, model in external["candidates"].items():
            for scope, row in model["results"].items():
                for baseline, values in row["pairedBaselines"].items():
                    writer.writerow([key, baseline, scope, *(values[field] for field in keys)])
        for scope, comparisons in external.get("headToHeadByScope", {}).items():
            for kind, values in comparisons.items():
                if isinstance(values, dict):
                    writer.writerow(["dino-adapted", f"efficientnet-b0/{kind}", scope, *(values[field] for field in keys)])
    with (out / "training-history.csv").open("x", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        keys = ("epoch", "stage", "trainAccuracy", "validationAccuracy", "trainLoss", "validationLoss")
        writer.writerow(("candidate", *keys, "selectedCheckpoint"))
        for (_, _, run, _) in runs:
            writer.writerows([run["candidate"], *(row[key] for key in keys), row["epoch"] == run["bestEpoch"]]
                             for row in run["history"])
    if "baselineCorrectDecisions" in external:
        with (out / "baseline-decisions.csv").open("x", encoding="utf-8", newline="") as target:
            writer = csv.writer(target)
            writer.writerow(("baseline", "scope", "correct", "images", "rate", "lower95", "upper95"))
            for name, outcomes in external["baselineCorrectDecisions"].items():
                for scope, result in outcomes.items():
                    bounds = result["wilson95"] or (None, None)
                    writer.writerow([name, scope, result["count"], result["of"], result["rate"], *bounds])
    with (out / "numerical-thresholds.csv").open("x", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(("candidate", "criterion", "meets_numeric_threshold"))
        for key, model in external["candidates"].items():
            writer.writerows((key, criterion, result) for criterion, result in model["numericCriteria"].items())


def operational_page(combined, pdf):
    figure = page("Operating measurements", "Combined and per-source observations are available in operational.csv")
    lines = []
    for (_, name, _, _), row in zip(CANDIDATES, combined, strict=True):
        lines.append(name)
        metrics = {"Accepted supported accuracy": row["acceptedSupportedAccuracy"],
                   "Supported coverage": row["supportedCoverage"],
                   "Combined unsupported false acceptance": row["unsupportedCombinedFalseAcceptance"]}
        for label, evidence in metrics.items():
            if evidence["rate"] is None:
                lines.append(f"  {label}  ·  unavailable (0 images)")
                continue
            lo, hi = evidence["wilson95"]
            lines.append(f"  {label}  ·  {evidence['count']}/{evidence['of']}  ·  {evidence['rate']:.2%}  "
                         f"·  95% interval {lo:.2%}–{hi:.2%}")
        lines.append(f"  Single-image latency  ·  p50 {row['latencyMs']['p50']:.2f} ms  "
                     f"·  p95 {row['latencyMs']['p95']:.2f} ms")
        for name, baseline in row["pairedBaselines"].items():
            lines.append(f"  Paired against {name}  ·  {baseline['wins']} wins and {baseline['losses']} losses  "
                         f"·  exact two-sided p={baseline['twoSidedMcNemarExactP']:.4g}")
        lines.append("")
    figure.text(.065, .77, "\n".join(lines), va="top", fontsize=11, linespacing=1.65)
    pdf.savefig(figure)
    plt.close(figure)


def report(args):
    external = read_json(args.results)
    dataset1 = read_json(args.dataset1)
    audit = read_json(args.audit_summary)
    inputs = read_json(args.provenance)
    developer = external.get("purpose") == "DEVELOPER_LED_EXTERNAL"
    if developer and (external.get("independentAcceptanceEligible") is not False or not inputs.get("recommendation")):
        raise ValueError("Developer evidence needs its independent eligibility status and measured recommendation")
    receipt_map = {k: v["receiptSha256"] for k, v in external["candidateReceipts"].items()}
    if (receipt_map != FROZEN_RECEIPTS or audit["proposalSha256"] != external["proposalSha256"]
            or {k: v["receiptSha256"] for k, v in dataset1["candidates"].items()} != FROZEN_RECEIPTS):
        raise ValueError("External scoring, final audit and Dataset 1 candidate receipts must agree")
    runs = load_runs(args.frozen, None)
    combined = [external["candidates"][k]["results"]["combined"] for k, *_ in CANDIDATES]
    historical = [dataset1["candidates"][k]["result"]["multiclass"] for k, *_ in CANDIDATES]
    prior = [run["metrics"]["validation"] for _, _, run, _ in runs]
    for (key, _, _, _), (_, _, run, _) in zip(CANDIDATES, runs, strict=True):
        if external["candidates"][key]["weightsSha256"] != run["weightsSha256"]:
            raise ValueError("External scoring weights differ from the frozen training history")
    args.out.mkdir(parents=True, exist_ok=False)
    table_csv(external, args.out / "per-class.csv")
    operational_csv(external, args.out / "operational.csv")
    extra_csv(external, runs, historical, args.out)
    write_json(args.out / "evaluation-metrics.json", external | {"auditSummarySha256": hash_file(args.audit_summary),
                                                               "dataset1AggregateSha256": hash_file(args.dataset1)})
    plt.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.labelcolor": "#304d61"})
    title = "Developer-led external evaluation" if developer else "Independent external evaluation"
    filename = "PLATERA-DEVELOPER-EXTERNAL-VISION.pdf" if developer else "PLATERA-EXTERNAL-VISION.pdf"
    with PdfPages(args.out / filename, metadata={"Title": f"PLATERA | {title}"}) as pdf:
        figure = page(title, f"External roster SHA-256  {external['proposalSha256']}")
        status = ("Formal independent acceptance remains pending. This roster is ineligible for independent reuse."
                  if developer else "Both candidates remain disabled. Numeric acceptance is subject to independent review.")
        text = [f"{sum(external['counts'].values()):,} photos on the same roster for both candidates.",
                status,
                *[f"{name}  ·  Accuracy {value['multiclass']['accuracy']:.2%}  ·  Loss {value['multiclass']['loss']:.4f}"
                  for (_, name, _, _), value in zip(CANDIDATES, combined, strict=True)]]
        for key, name, _, _ in CANDIDATES:
            checks = external["candidates"][key]["numericCriteria"]
            verdicts = [f"{criterion.split('-')[0]} {'PASS' if result else 'FAIL' if result is False else 'UNAVAILABLE'}"
                        for criterion, result in checks.items()]
            text.append(f"{name}  ·  " + "   ".join(verdicts))
        passing = [name for key, name, _, _ in CANDIDATES if all(
            value is True for value in external["candidates"][key]["numericCriteria"].values())]
        if developer:
            text.append(inputs["recommendation"])
        else:
            text.append("Deployment recommendation: no candidate cleared all numerical gates." if not passing else
                        "Advance to independent acceptance review: " + ", ".join(passing) + ".")
        comparison_labels = {
            "acceptedSupportedDecisions": "Correct accepted decisions on supported photos",
            "forcedTrainedClassDecisions": "Forced recognition on trained classes",
            "unsupportedRejections": "Rejection of unsupported photos",
        }
        for scope, paired in external["headToHead"].items():
            if scope in comparison_labels:
                text.append(f"{comparison_labels[scope]} · DINOv2-S wins {paired['wins']}, losses {paired['losses']}, "
                            f"exact two-sided p={paired['twoSidedMcNemarExactP']:.4g}")
        text.extend(inputs["limitations"])
        figure.text(.065, .77, "\n\n".join("\n".join(wrap(line, 109)) for line in text), va="top", fontsize=10)
        pdf.savefig(figure)
        plt.close(figure)
        history(runs, combined, "Loss", pdf, args.out)
        history(runs, combined, "Accuracy", pdf, args.out)
        operational_page(combined, pdf)
        study = "developer-led external test" if developer else "independent external test"
        figure = page("Trained-class performance", f"Development validation, protected Dataset 1 and {study}")
        labels = ("Validation", "Dataset 1", "External")
        for index, (metric, label) in enumerate((("accuracy", "Accuracy"), ("loss", "Cross-entropy"))):
            values = [[dev[metric], old[metric], new["multiclass"][metric]]
                      for dev, old, new in zip(prior, historical, combined, strict=True)]
            grouped(figure, (.10+index*.45, .27, .35, .49), labels, values, metric == "accuracy").set_ylabel(label)
        save(figure, pdf, args.out, "validation-and-test")
        figure = page("Precision, recall and F1", "Macro averages across represented trained classes on the external dataset")
        metrics = ("macroPrecision", "macroRecall", "macroF1")
        grouped(figure, (.10, .20, .80, .55), ("Precision", "Recall", "F1"),
                [[row["multiclass"][m] for m in metrics] for row in combined], True)
        save(figure, pdf, args.out, "macro-classification")
        labels = ("Forced six-class\nrecognition", "Accepted supported\naccuracy", "Supported\ncoverage", "Trained\nunsupported",
                  "Unseen\nproduce", "Unfamiliar\nfood", "Non-food")
        rates = []
        for row in combined:
            rates.append([row["sixClassRecognition"], row["acceptedSupportedAccuracy"], row["supportedCoverage"],
                          *[row["falseAcceptanceByCohort"][k] for k in ("trained-unsupported-produce", "unseen-produce",
                                                                        "unfamiliar-food", "non-food")]])
        figure = page("Recognition, coverage and rejection", "Four false-acceptance cohorts at right · Wilson 95% intervals")
        labels_present = [i for i in range(len(labels)) if all(row[i]["rate"] is not None for row in rates)]
        grouped(figure, (.10, .20, .84, .55), [labels[i] for i in labels_present],
                [[row[i]["rate"] for i in labels_present] for row in rates], True,
                [[row[i]["wilson95"] for i in labels_present] for row in rates])
        save(figure, pdf, args.out, "rejection-and-coverage")
        if developer:
            figure = page("Recognition by supported ingredient", "Forced 51-class prediction · labels and denominators from the released roster")
            names = list(combined[0]["supportedByIngredient"])
            detail = [[row["supportedByIngredient"][name]["recognition"] for name in names] for row in combined]
            grouped(figure, (.10, .20, .82, .55), [f"{name.title()}\n{row['of']} photos"
                                                    for name, row in zip(names, detail[0], strict=True)],
                    [[row["rate"] for row in candidate] for candidate in detail], True,
                    [[row["wilson95"] for row in candidate] for candidate in detail])
            save(figure, pdf, args.out, "supported-ingredient-recognition")
        for (key, name, _, _), row in zip(CANDIDATES, combined, strict=True):
            closed = row["multiclass"]
            class_evidence(closed | {"taxonomy": external["classes"]}, pdf, args.out, key, name)
            for offset in range(0, len(external["classes"]), 26):
                figure = page(f"{name} per-class scores", "External trained labels · unavailable accuracy has zero reference images")
                axis = figure.add_axes((.07, .055, .87, .74))
                axis.axis("off")
                cells = []
                for cls in external["classes"][offset:offset+26]:
                    row = closed["perClass"][cls]
                    cells.append([cls, row["count"], *[f"{row[m]:.1%}" if row[m] is not None else "—"
                                                        for m in ("accuracy", "precision", "recall", "f1")]])
                table = axis.table(cellText=cells, colLabels=["Class", "n", "Accuracy", "Precision", "Recall", "F1"],
                                   colWidths=[.29, .1, .14, .14, .14, .14], bbox=(0, 0, 1, 1))
                table.auto_set_font_size(False)
                table.set_fontsize(8)
                for (row, _), cell in table.get_celld().items():
                    cell.set_edgecolor("white")
                    cell.set_facecolor(("#dcebf4" if row == 0 else "#f2f5f8") if row % 2 == 0 else "white")
                pdf.savefig(figure)
                plt.close(figure)
        figure = page("Data provenance and leakage audit", "Eligibility was fixed before opening the external test")
        lines = [f"{key} · " + ", ".join(f"{value:,} {reason.replace('-', ' ')}" for reason, value in row.items())
                 for key, row in sorted(audit["bySource"].items())]
        lines.extend(inputs["provenanceAndAudit"])
        figure.text(.065, .77, "\n\n".join("\n".join(wrap(line, 110)) for line in lines), va="top", fontsize=9)
        pdf.savefig(figure)
        plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("results", "dataset1", "audit-summary", "provenance", "frozen", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    report(parser.parse_args())


if __name__ == "__main__":
    main()
