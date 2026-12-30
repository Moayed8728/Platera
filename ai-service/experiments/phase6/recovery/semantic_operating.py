"""Verify selected development heads, paired comparisons and operating curves."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import PercentFormatter
import numpy as np
from safetensors.torch import load_file
from scipy.special import softmax
import torch

from resource_guard import Guard
from semantic_hybrid import alternatives, check
from semantic_ranker import Ranker, decide, decision_metrics, label_indices, paired
from semantic_train import predict
from splits import hash_file, write_json


def read(path):
    return json.loads(path.read_bytes())


def run(args):
    data = read(args.data)
    sha = hash_file(args.data)
    study = read(args.study/"study.json")
    if study["datasetSha256"] != sha or study["activation"] != "WITHHELD":
        raise ValueError("Expected the selected development-only study")
    references = read(args.legacy/"private-decisions.json")
    legacy = read(args.legacy/"report.json")
    if legacy["datasetSha256"] != sha:
        raise ValueError("Archived decisions are from a different development corpus")
    catalog = data["catalog"]
    indices = np.array([i for i,r in enumerate(data["rows"]) if r["split"] == "benchmark"])
    rows = [data["rows"][i] for i in indices]
    phrases = alternatives(catalog)
    target = label_indices(rows,catalog)
    size = len(catalog)
    args.out.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(2)
    args.batch = 16
    args.device = "cuda"
    stats, curves, fixed = {}, {}, {}
    with Guard(args.out/"resource.jsonl",None,None,True,platform_mode=True) as guard:
        for family, receipt in study["frozenCandidates"].items():
            encoder = receipt["candidate"].split("/")[0]
            directory = args.small_run if encoder == "small" else args.base_run
            model_path = args.study/"frozen"/family/"model.safetensors"
            if hash_file(model_path) != receipt["weightsSha256"]:
                raise ValueError("Candidate changed since freeze")
            with np.load(directory/"features-v1.npz",allow_pickle=False) as cache:
                pair, context = (torch.from_numpy(cache[key]) for key in ("pair","context"))
            model = Ranker(pair.shape[-1],context.shape[-1],receipt["architecture"]).cuda()
            model.load_state_dict(load_file(model_path))
            cfg = receipt["calibration"]
            raw = predict(model,pair,context,np.arange(len(data["rows"])),args,guard)[indices]
            score = softmax(np.log(np.maximum(raw,1e-20))/cfg["temperature"],axis=1)
            predictions = decide(score,size,cfg["threshold"],cfg["margin"])
            changes = [check(row["text"],phrases) for row in rows]
            hybrid = np.array([{"ASK":size+1,"NO_MATCH":size}.get(change, int(value))
                               for change,value in zip(changes,predictions,strict=True)])
            stats[family] = {"candidate":receipt["candidate"],"neural":decision_metrics(predictions,target,size),
                             "hybrid":decision_metrics(hybrid,target,size),
                             "pairedHybrid":paired(hybrid,predictions,target),
                             "pairedArchived":{name:paired(predictions,np.array(values),target)
                                               for name,values in references.items()}}
            original = study["methods"][receipt["candidate"]]["benchmark"]
            if any(stats[family]["neural"][key] != original[key] for key in ("correct","supportedCorrect","unsupportedAccepted","askCorrect")):
                raise ValueError("Frozen checkpoint did not reproduce the recorded development decisions")
            fixed[family] = predictions
            points = []
            for threshold in np.linspace(0,1,51):
                prediction = decide(score,size,float(threshold),cfg["margin"])
                hits = prediction == target
                known = target < size
                match = prediction < size
                unknown = target == size
                points.append({"threshold":float(threshold),"supportedCoverage":float((match & known).sum()/known.sum()),
                               "supportedMatchAccuracy":float((hits & known).sum()/known.sum()),
                               "acceptedPrecision":float((hits & known).sum()/max(1,match.sum())),
                               "unsupportedFalseAccept":float((match & unknown).sum()/unknown.sum())})
            curves[family] = points
            del pair,context,model
            torch.cuda.empty_cache()
    write_json(args.out/"operating.json",{"scope":"Development diagnostics only; frozen thresholds unchanged",
                                         "models":stats,"thresholdSweep":curves,"activation":"WITHHELD",
                                         "pairedDnnVsAnn":paired(fixed["dnn"],fixed["ann"],target)})
    with (args.out/"operating-curves.csv").open("x",encoding="utf-8",newline="") as stream:
        writer = csv.writer(stream)
        keys = ("threshold","supportedCoverage","supportedMatchAccuracy","acceptedPrecision","unsupportedFalseAccept")
        writer.writerow(("family",*keys))
        for family,points in curves.items():
            writer.writerows([family,*(p[k] for k in keys)] for p in points)
    figure, axes = plt.subplots(1,2,figsize=(11.7,6.4),layout="constrained")
    figure.suptitle("Development operating curves",fontsize=19,weight="bold")
    for i,(family,points) in enumerate(curves.items()):
        color=("#205c87","#a04a29")[i]
        for axis,y,x in ((axes[0],"acceptedPrecision","supportedCoverage"),
                         (axes[1],"supportedMatchAccuracy","unsupportedFalseAccept")):
            axis.plot([p[x] for p in points],[p[y] for p in points],color=color,label=stats[family]["candidate"])
            axis.yaxis.set_major_formatter(PercentFormatter(1))
            axis.xaxis.set_major_formatter(PercentFormatter(1))
            axis.legend(frameon=False)
            axis.grid(alpha=.2)
    axes[0].set(xlabel="Supported coverage",ylabel="Correct ingredient among all accepted titles")
    axes[1].set(xlabel="Unsupported false acceptance",ylabel="Correct supported ingredient")
    figure.savefig(args.out/"operating-curves.png",dpi=320)
    with PdfPages(args.out/"PLATERA-SEMANTIC-OPERATING.pdf") as pdf:
        pdf.savefig(figure)
    plt.close(figure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data","study","legacy","small-run","base-run","out"):
        parser.add_argument(f"--{name}",type=Path,required=True)
    run(parser.parse_args())
