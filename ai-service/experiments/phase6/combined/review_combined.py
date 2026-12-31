"""Stand-alone score runner for an authorized independent reviewer."""

import argparse
import json
from pathlib import Path

import numpy as np
import torch

from combined_data import digest, write
from combined_features import Encoder, Engine
from combined_train import (apply_policy, baseline_evidence, decision_metrics, model_evidence, paired,
                            raw_predictions, targets, title_guards)


DEMO=(
    {"id":"synthetic-1","text":"fresh garlic","decision":"MATCH","concept":"garlic"},
    {"id":"synthetic-2","text":"ginger shampoo","decision":"NO_MATCH","concept":""},
    {"id":"synthetic-3","text":"fresh meat, animal unspecified","decision":"ASK","concept":""},
    {"id":"synthetic-4","text":"serbuk halia","decision":"MATCH","concept":"ground-ginger"},
)


def checked_bundle(root):
    receipt=root/"candidate-manifest.json"
    checks=json.loads(receipt.read_bytes())
    for name,expected in checks["sha256"].items():
        path=(root/name).resolve()
        if not path.is_relative_to(root.resolve()) or digest(path)!=expected:
            raise ValueError(f"Frozen asset checksum differs: {name}")
    return digest(receipt)


def confirm_authorization(args,package_sha):
    if not args.authorization or not args.inputs or not args.reference or not args.out:
        raise ValueError("Independent scoring requires the approval receipt, sealed inputs, verified labels and output")
    receipt=json.loads(args.authorization.read_bytes())
    if (receipt.get("status")!="AUTHORIZED_ONE_INDEPENDENT_RUN" or
        not receipt.get("lead_approval_reference") or not receipt.get("evaluator_approval_reference") or
        not receipt.get("approved_protocol_reference") or receipt.get("labels_frozen_before_predictions") is not True or
        receipt.get("package_sha256")!=package_sha):
        raise ValueError("Recorded lead and evaluator approval of this protocol and package is required")
    if digest(args.inputs)!=receipt.get("input_sha256") or digest(args.reference)!=receipt.get("reference_sha256"):
        raise ValueError("Approved input or reference label checksum changed")
    return receipt


def json_lines(path):
    with path.open(encoding="utf-8",newline="") as source:
        return [json.loads(x) for x in source if x.strip()]


def records(args):
    data,reference=json_lines(args.inputs),json_lines(args.reference)
    truth={}
    for r in reference:
        if set(r)!={"id","decision","concept"} or r["id"] in truth:
            raise ValueError("Expected unique reference labels with id, decision and concept")
        if r["decision"] not in {"MATCH","NO_MATCH","ASK"} or bool(r["concept"])!=(r["decision"]=="MATCH"):
            raise ValueError("Expected a canonical ID on MATCH only")
        truth[r["id"]]=r
    if {x["id"] for x in data}!=set(truth) or len(data)!=len(truth):
        raise ValueError("Input and reference populations must agree exactly")
    rows=[]
    for item in data:
        if set(item)!={"id","text"} or not isinstance(item["text"],str) or not 1<=len(item["text"].strip())<=330:
            raise ValueError("Invalid inference input")
        rows.append(item|truth[item["id"]])
    return rows


def evaluate(args):
    package_sha=checked_bundle(args.bundle)
    cfg=json.loads((args.bundle/"inference.json").read_bytes())
    catalogue=json.loads((args.bundle/"ontology.json").read_bytes())
    if args.out and args.out.exists():
        raise FileExistsError(args.out)
    if args.demo:
        if any((args.authorization,args.inputs,args.reference)):
            raise ValueError("Demo mode accepts bundled synthetic rows only")
        rows=list(DEMO)
    else:
        confirm_authorization(args,package_sha)
        rows=records(args)
    supported={concept["id"] for concept in catalogue["concepts"] if concept["status"]=="supported"}
    if not rows or any(row["decision"]=="MATCH" and row["concept"] not in supported for row in rows):
        raise ValueError("The frozen reference uses an unavailable canonical concept")
    if not args.demo:
        lock=args.bundle/"protected-execution"
        lock.mkdir(exist_ok=True)
        with (lock/(digest(args.authorization)+".used")).open("x",encoding="ascii") as consumed:
            consumed.write(package_sha)
    runtime=Engine(catalogue,Encoder(args.bundle/"encoder",cfg["encoder"],args.device,32))
    feats={}
    for start in range(0,len(rows),128):
        texts=[r["text"] for r in rows[start:start+128]]
        part=runtime.batch(texts,runtime.encoder.encode(texts))
        for name,a in part.items():
            feats.setdefault(name,[]).append(a)
    data={name:np.concatenate(chunks) for name,chunks in feats.items()}
    gold,_,_=targets(rows,data,runtime.lex)
    size=len(runtime.lex.items)
    guards=title_guards(rows,runtime.lex)
    found,results={},{}
    for name,model in cfg["models"].items():
        params=model["parameters"]
        rank,outcome,_=raw_predictions(args.bundle/model["weights"],model["architecture"],data,args.device,None)
        evidence=model_evidence(rank,outcome,data["ids"],params["temperature"])
        found[name]=apply_policy(evidence,params["match_threshold"],params["ask_threshold"],size,
                                 guards if params.get("use_title_guards") else None)
        results[name]=decision_metrics(found[name],gold,size)
    for name,policy in cfg["baseline_policies"].items():
        ev=baseline_evidence(name,data)
        found[name]=apply_policy(ev,policy["match_threshold"],policy["ask_threshold"],size,
                                 guards if policy.get("use_title_guards") else None)
        results[name]=decision_metrics(found[name],gold,size)
    baseline=max(cfg["baseline_policies"],key=lambda key:results[key]["correct"])
    report={"scope":"synthetic-fixtures-only" if args.demo else "approved-independent-aggregate",
            "candidate_manifest_sha256":package_sha,"results":results,"best_simple":baseline,
            "paired":{name:paired(found[name],found[baseline],gold) for name in cfg["models"]}}
    if args.out:
        write(args.out,report)
    else:
        print(json.dumps({key:results[key]["total"] for key in cfg["models"]},indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ("bundle","authorization","inputs","reference","out"):
        parser.add_argument(f"--{n}",type=Path,required=n=="bundle")
    parser.add_argument("--device",default="cpu",choices=("cpu","cuda"))
    parser.add_argument("--demo",action="store_true")
    torch.set_num_threads(4)
    evaluate(parser.parse_args())
