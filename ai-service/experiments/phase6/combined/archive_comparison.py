"""Compare the 48-class frozen recovery heads on a fixed shared development slice."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from safetensors.torch import load_file
from scipy.special import softmax
import torch

from cache_features import read_csv
from combined_data import digest, write
from combined_features import Lexicon
from resource_guard import Guard
from semantic_encoder import LocalEncoder
from semantic_ranker import Ranker, decide, decision_metrics, features, paired
from matching import normalize


def roster(rows,old_ids):
    supported=[r for r in rows if r["decision"]=="MATCH" and r["concept"] in old_ids]
    clear=[r for r in rows if r["decision"]=="ASK" and len(set(r["alternatives"].split("|"))&old_ids)>=2]
    unknown=sorted((r for r in rows if r["decision"]=="NO_MATCH"),
                   key=lambda r:hashlib.sha256(("archive-slice-v1:"+r["id"]).encode()).digest())[:800]
    return supported+clear+unknown


def predict_old(model_dir,encoder_path,rows,info,guard):
    weight=model_dir/"model.safetensors"
    if digest(weight)!=info["weightsSha256"] or info["activation"]!="WITHHELD":
        raise ValueError("The archived weights do not match the frozen development receipt")
    spec=info["encoder"]
    encoder=LocalEncoder(encoder_path,spec,"cuda",24)
    catalogue=info["catalog"]
    names=[normalize(term) for item in catalogue for term in (item["name"],*item["aliases"])]
    def encode(values):
        out=[]
        for i in range(0,len(values),24):
            guard.check()
            with torch.autocast("cuda",dtype=torch.float16):
                out.append(encoder.encode_transient(values[i:i+24]))
        return np.concatenate(out)
    anchors=encode(names)
    cfg=info["calibration"]
    labels=[i["id"] for i in catalogue]+["NO_MATCH","ASK"]
    results=[]
    head=None
    for start in range(0,len(rows),96):
        texts=[r["text"] for r in rows[start:start+96]]
        pair,context,_=features(texts,catalogue,encode([normalize(t) for t in texts]),anchors)
        if head is None:
            head=Ranker(pair.shape[-1],context.shape[-1],info["architecture"]).cuda().eval()
            head.load_state_dict(load_file(weight))
        with torch.inference_mode(), torch.autocast("cuda",dtype=torch.float16):
            logits=head(torch.from_numpy(pair).cuda(),torch.from_numpy(context).cuda()).float().cpu().numpy()
        outcome=decide(softmax(logits/cfg["temperature"],axis=1),len(catalogue),cfg["threshold"],cfg["margin"])
        results.extend(labels[i] for i in outcome)
    return results


def compare(args):
    args.out.mkdir()
    receipts={family:json.loads((args.archive/family/"candidate.json").read_bytes()) for family in ("ann","dnn")}
    old=set.intersection(*({c["id"] for c in value["catalog"]} for value in receipts.values()))
    all_rows=read_csv(args.validation)
    data=roster(all_rows,old)
    current=Lexicon(json.loads(args.ontology.read_bytes()))
    current_labels=[x["id"] for x in current.items]+["NO_MATCH","ASK"]
    union=[*current_labels[:-2],*sorted(old-set(current_labels))]
    keys={key:i for i,key in enumerate(union+["NO_MATCH","ASK"])}
    gold=np.array([keys[r["concept"] if r["decision"]=="MATCH" else r["decision"]] for r in data])
    with args.predictions.open(encoding="utf-8",newline="") as stream:
        scored={r["id"]:r for r in csv.DictReader(stream)}
    results={}
    with Guard(args.out/"resource.jsonl",None,None,True,platform_mode=True) as guard:
        for family, info in receipts.items():
            loader=args.base if info["encoder"]["dimension"]==768 else args.small
            old_labels=predict_old(args.archive/family,loader,data,info,guard)
            historic=np.array([keys[x] for x in old_labels])
            recovered=np.array([keys[current_labels[int(scored[r["id"]][family])]] for r in data])
            results[family]={"archived":decision_metrics(historic,gold,len(union)),
                             "new":decision_metrics(recovered,gold,len(union)),
                             "paired_new_vs_archived":paired(recovered,historic,gold),
                             "archived_candidate":info["candidate"],
                             "archived_weight_sha256":info["weightsSha256"]}
            torch.cuda.empty_cache()
    write(args.out/"archive-comparison.json",{"scope":"shared 48-class eligible sanitized development slice",
          "rule":"all shared positive IDs and eligible ASK, plus up to 800 hashed NO_MATCH titles",
          "source_labels_sha256":digest(args.validation),"total":len(data),"results":results})
    print(json.dumps({family:{k:v[k]["correct"] for k in ("archived","new")} for family,v in results.items()}),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("archive","validation","ontology","predictions","small","base","out"):
        parser.add_argument(f"--{name}",type=Path,required=True)
    torch.set_num_threads(4)
    compare(parser.parse_args())
