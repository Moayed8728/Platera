"""Check unclipped BM25 independently of the frozen heads and feature cache."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from cache_features import read_csv
from combined_data import digest, write
from combined_features import Lexicon, ranking
from combined_train import apply_policy, choose_policy, decision_metrics, paired, title_guards
from rules import unpack


def evidence(rows,lex):
    chosen, top = [], []
    for start in range(0,len(rows),512):
        chunk=rows[start:start+512]
        raw=np.zeros((len(chunk),len(lex.items)),dtype=np.float32)
        for i,row in enumerate(chunk):
            for token in set(unpack(row["text"]).split()):
                posting=lex.postings.get(token)
                if posting is not None:
                    indices,values=posting
                    raw[i,indices]+=values
        order=ranking(raw,1)
        chosen.extend(order[:,0])
        top.extend(np.take_along_axis(raw,order,1)[:,0])
    top=np.asarray(top)
    return np.asarray(chosen),top,np.zeros(len(top)),top


def gold(rows,lex):
    size=len(lex.items)
    return np.asarray([lex.ids[r["concept"]] if r["decision"]=="MATCH" else size+(r["decision"]=="ASK")
                       for r in rows])


def run(args):
    lex=Lexicon(json.loads(args.ontology.read_bytes()))
    size=len(lex.items)
    calibration=[r for r in read_csv(args.train) if r["role"]=="calibration"]
    policy=choose_policy(evidence(calibration,lex),gold(calibration,lex),size,title_guards(calibration,lex))
    validation=read_csv(args.validation)
    truth=gold(validation,lex)
    predicted=apply_policy(evidence(validation,lex),policy["match_threshold"],policy["ask_threshold"],
                           size,title_guards(validation,lex) if policy["use_title_guards"] else None)
    with args.predictions.open(encoding="utf8",newline="") as stream:
        frozen={row["id"]:row for row in csv.DictReader(stream)}
    paired_results={family:paired(np.asarray([int(frozen[r["id"]][family]) for r in validation]),predicted,truth)
                    for family in ("ann","dnn")}
    if any(int(frozen[r["id"]]["truth"])!=target for r,target in zip(validation,truth,strict=True)):
        raise ValueError("The baseline roster differs from the original scoring")
    write(args.out,{"scope":"post-scoring sensitivity for a clipped lexical baseline; unchanged neural predictions",
                    "validation_sha256":digest(args.validation),"calibration":policy,
                    "results":decision_metrics(predicted,truth,size),"paired_neural_vs_unclipped":paired_results})
    print(f"Unclipped BM25 correct {(predicted==truth).sum()}/{len(truth)}",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("train","validation","ontology","predictions","out"):
        parser.add_argument(f"--{name}",type=Path,required=True)
    run(parser.parse_args())
