"""Compare local encoders and freeze heads selected on development validation."""

import argparse
import csv
import json
from pathlib import Path
import shutil

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import PercentFormatter
import numpy as np

from splits import hash_file, write_json


COLORS = ("#205c87", "#a04a29")


def read(path):
    return json.loads(path.read_bytes())


def resources(directory):
    samples = [json.loads(line) for line in (directory/"resource.jsonl").read_text().splitlines()]
    return {"samples": len(samples), "sensorMode": samples[0]["sensorMode"],
            "cpuPackageMaxC": max((s["cpu_c"] for s in samples if s["cpu_c"] is not None), default=None),
            "platformMaxC": max(z["celsius"] for s in samples for z in s["platform_zones"]),
            "gpuMaxC": max(s["gpu_c"] for s in samples), "cpuBusyMaxPct": max(s["cpu_busy_pct"] for s in samples),
            "vramMaxMiB": max(s["vram_used_mib"] for s in samples),
            "freeRamMinGiB": min(s["available_ram"] for s in samples) / 1024**3}


def study(args):
    manifest = read(args.data)
    digest = hash_file(args.data)
    reports, methods, records = {}, {}, {}
    for directory in args.runs:
        source = directory / "report.json"
        run = read(source)
        config = run["configuration"]
        key = config["encoder"]["model"].rsplit("-", 1)[-1]
        if config["datasetSha256"] != digest or run["activation"] != "WITHHELD" or key in reports:
            raise ValueError("Runs must compare distinct encoders against the same development manifest")
        reports[key] = {"configuration": config, "resources": resources(directory), "reportSha256": hash_file(source)}
        for architecture, history in run["training"].items():
            path = directory/f"{architecture}.safetensors"
            if hash_file(path) != history["weightsSha256"]:
                raise ValueError("Selected local checkpoint differs from its recorded checksum")
            records[f"{key}/{architecture}"] = history | {"file": path, "encoder": key, "architecture": architecture}
        for method, row in run["methods"].items():
            name = f"{key}/{method}" if method in run["training"] or method == "dense" else method
            if name in methods and methods[name] != row:
                raise ValueError(f"Shared baseline differs across runs: {name}")
            methods[name] = row
    if args.legacy:
        legacy = read(args.legacy)
        if legacy["datasetSha256"] != digest:
            raise ValueError("Archived references must be on the same development rows")
        methods.update({f"legacy/{name}": row for name,row in legacy["methods"].items()})
    chosen = {family: min((name for name in records if records[name]["architecture"].startswith(family+"-")),
                          key=lambda name: records[name]["selectedValidationCrossEntropy"])
              for family in ("ann", "dnn")}
    args.out.mkdir(parents=True, exist_ok=False)
    frozen = {}
    for family, name in chosen.items():
        row = records[name]
        folder = args.out/"frozen"/family
        folder.mkdir(parents=True)
        model = folder/"model.safetensors"
        shutil.copyfile(row["file"], model)
        record = {"candidate": name, "activation": "WITHHELD", "architecture": row["architecture"],
                  "selectionCriterion": "Lowest held development selection cross-entropy",
                  "selectedEpoch": min(row["history"], key=lambda r:r["validationCrossEntropy"])["epoch"],
                  "developmentManifestSha256": digest, "weightsSha256": hash_file(model),
                  "encoder": reports[row["encoder"]]["configuration"]["encoder"],
                  "reportSha256": reports[row["encoder"]]["reportSha256"], "catalog": manifest["catalog"],
                  "checkpointBytes": model.stat().st_size, "parameters": row["parameters"],
                  "requiresFreshIndependentAcceptance": True,
                  "calibration": {key:methods[name][key] for key in ("temperature", "threshold", "margin")}}
        write_json(folder/"candidate.json", record)
        frozen[family] = record | {"receiptSha256": hash_file(folder/"candidate.json")}
    write_json(args.out/"study.json", {"activation": "WITHHELD", "purpose": "DEVELOPMENT_ONLY",
        "datasetSha256": digest, "frozenCandidates": frozen, "encoders": reports, "methods": methods,
        "training": {name:{k:v for k,v in row.items() if k != "file"} for name,row in records.items()}})
    spreadsheets(args.out, methods, records)
    render(args.out, chosen, methods, records, reports, frozen)


def spreadsheets(out, methods, records):
    with (out/"development-metrics.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        keys = ("correct", "total", "accuracy", "macroExactLabelF1", "weightedExactLabelF1",
                "supportedCorrect", "supported", "unsupportedAccepted", "unsupported", "askCorrect", "ask")
        writer.writerow(("candidate", "scope", *keys))
        for name, item in methods.items():
            scopes = {"combined": item["benchmark"]}
            for property_name in ("byLanguage", "bySource", "byKind"):
                scopes.update({f"{property_name}/{key}": v for key,v in item.get(property_name, {}).items()})
            for scope, values in scopes.items():
                writer.writerow([name, scope, *(values[k] for k in keys)])
    with (out/"training-history.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        keys = ("epoch", "trainingObjective", "validationCrossEntropy",
                "trainingTopDecisionAccuracy", "validationTopDecisionAccuracy")
        writer.writerow(("candidate", *keys))
        for name, item in records.items():
            writer.writerows([name, *(row[k] for k in keys)] for row in item["history"])


def render(out, chosen, methods, records, reports, frozen):
    names = list(chosen.values())
    def page(title, subtitle):
        figure = plt.figure(figsize=(11.7, 8.3), facecolor="white")
        figure.text(.07, .945, "PLATERA  /  PHASE 6 SEMANTIC MATCHING", fontsize=9, weight="bold", color="#45657b")
        figure.text(.07, .875, title, fontsize=24, weight="bold", color="#162d40")
        figure.text(.07, .824, subtitle, fontsize=10, color="#45657b")
        return figure

    def save(figure, name):
        figure.savefig(out/f"{name}.png", dpi=320)
        pdf.savefig(figure)
        plt.close(figure)

    with PdfPages(out/"PLATERA-SEMANTIC-RECOVERY-FINAL.pdf",
                  metadata={"Title":"PLATERA | Semantic matching development study"}) as pdf:
        figure = page("Semantic recovery study", "Shared development partitions · validation-selected ANN and DNN")
        details = []
        for family, name in chosen.items():
            v = methods[name]["benchmark"]
            details.extend((f"{family.upper()}  ·  {name}",
                            f"Exact answers {v['correct']}/{v['total']} ({v['accuracy']:.2%})  ·  Macro exact F1 {v['macroExactLabelF1']:.3f}",
                            f"Supported {v['supportedCorrect']}/{v['supported']}  ·  Unsupported accepts {v['unsupportedAccepted']}/{v['unsupported']}  "
                            f"·  Correct ASK {v['askCorrect']}/{v['ask']}",
                            f"Weights SHA-256  {frozen[family]['weightsSha256']}", ""))
        details.extend(("Developer-scored evidence. Both recovered models remain disabled.",
                        "Publisher rules and authored controls provide the labels.",
                        "CPU package temperature was unavailable. ACPI platform and NVIDIA telemetry were recorded."))
        figure.text(.07,.755,"\n".join(details),va="top",linespacing=1.6,fontsize=11)
        pdf.savefig(figure)
        plt.close(figure)
        for title, fields in (("Loss",("trainingObjective","validationCrossEntropy")),
                              ("Accuracy",("trainingTopDecisionAccuracy","validationTopDecisionAccuracy"))):
            figure = page(f"Training and validation {title.lower()}", "Open markers identify the selected checkpoints")
            axis = figure.add_axes((.10,.23,.82,.53))
            for i,name in enumerate(names):
                history = records[name]["history"]
                best = min(history,key=lambda row:row["validationCrossEntropy"])
                for style, phase, field in zip(("-", "--"),("train","validation"),fields,strict=True):
                    axis.plot([r["epoch"] for r in history],[r[field] for r in history],style,color=COLORS[i],
                              label=f"{name} · {phase}")
                    axis.scatter(best["epoch"],best[field],facecolors="white",edgecolors=COLORS[i],s=75,zorder=4)
            axis.set(xlabel="Epoch",ylabel=title)
            if title == "Accuracy":
                axis.yaxis.set_major_formatter(PercentFormatter(1))
            else:
                figure.text(.07,.07,"Weighted training loss includes a hard-negative term. Validation uses ordinary cross-entropy.")
            axis.grid(axis="y",alpha=.2)
            axis.legend(frameon=False,ncol=2,loc="upper center",bbox_to_anchor=(.5,-.13))
            save(figure,f"training-validation-{title.lower()}")
        figure = page("Comparison on shared cases", "End-to-end exact accuracy and unsupported false acceptance")
        order = names + [n for n in ("exact","aliases","rapidfuzz","sparse","small/dense","base/dense","small/linear","base/linear") if n in methods]
        order += [n for n in methods if n.startswith("legacy/")]
        y = np.arange(len(order))
        values = [methods[n]["benchmark"] for n in order]
        axis = figure.add_axes((.26,.11,.67,.65))
        axis.barh(y-.2,[v["accuracy"] for v in values],height=.37,label="Exact-answer accuracy",color=COLORS[0])
        axis.barh(y+.2,[v["unsupportedAccepted"]/v["unsupported"] for v in values],height=.37,
                  label="Unsupported false acceptance",color=COLORS[1])
        axis.set_yticks(y,[n.split("-202612")[0] for n in order])
        axis.invert_yaxis()
        axis.xaxis.set_major_formatter(PercentFormatter(1))
        axis.legend(frameon=False,loc="lower right")
        save(figure,"method-comparison")
        figure = page("Outcome confusion and calibration", "MATCH, NO_MATCH and ASK · calibrated raw top-answer confidence")
        for i,name in enumerate(names):
            values = methods[name]
            cm = np.array(values["benchmark"]["decisionConfusion"])
            axis = figure.add_axes((.10+.46*i,.47,.32,.28))
            axis.imshow(cm,cmap="Blues")
            axis.set_title(name,fontsize=10)
            labels=("MATCH","NO_MATCH","ASK")
            axis.set_xticks(range(3),labels,fontsize=8)
            axis.set_yticks(range(3),labels,fontsize=8)
            for r,c in np.ndindex((3,3)):
                axis.text(c,r,cm[r,c],ha="center",va="center",color="white" if cm[r,c]>.55*cm.max() else "black")
            calibration = figure.add_axes((.14+.45*i,.10,.28,.26))
            bins = [b for b in values["reliability10Bins"] if b["count"]]
            calibration.plot([0,1],[0,1],"--",color="#9aafbd")
            calibration.scatter([b["meanConfidence"] for b in bins],[b["rawTopAnswerAccuracy"] for b in bins],
                                s=[16+np.sqrt(b["count"]) for b in bins],color=COLORS[i])
            calibration.set(xlim=(0,1),ylim=(0,1),xlabel="Mean confidence",ylabel="Exact raw top-answer accuracy")
        save(figure,"confusion-and-calibration")
        figure = page("Language coverage and resources", "The Malay and mixed-language slices include authored queries")
        axis = figure.add_axes((.11,.38,.82,.36))
        languages=("en","ms","mixed")
        x=np.arange(3)
        for i,name in enumerate(names):
            values=[methods[name]["byLanguage"][lang] for lang in languages]
            axis.bar(x+(.29*i-.145),[v["accuracy"] for v in values],.27,color=COLORS[i],label=name)
        axis.set_xticks(x,[f"{lang} · n={value['total']}" for lang,value in zip(languages,values,strict=True)])
        axis.yaxis.set_major_formatter(PercentFormatter(1))
        axis.legend(frameon=False)
        for i,(name,row) in enumerate(reports.items()):
            r=row["resources"]
            figure.text(.09,.245-.06*i,f"E5 {name.title()}   GPU {r['gpuMaxC']} °C   VRAM {r['vramMaxMiB']} MiB   "
                        f"ACPI zone {r['platformMaxC']:.1f} °C   Minimum free RAM {r['freeRamMinGiB']:.1f} GiB",fontsize=10)
        save(figure,"languages-and-resources")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--runs", type=Path, nargs="+", required=True)
    parser.add_argument("--legacy", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    study(parser.parse_args())
