"""Evaluate frozen policies once on the sealed development validation labels."""

import argparse
from collections import Counter
import json
from pathlib import Path
import time

import numpy as np
from sklearn.metrics import precision_recall_curve, roc_curve
import torch

from combined_data import digest, write
from combined_labels import output_csv
from combined_features import BASELINES, Encoder, Engine, Lexicon
from combined_train import (AdaptiveRanker, apply_policy, baseline_evidence, decision_metrics, model_evidence, paired,
                            raw_predictions, read_frozen, targets, title_guards)
from resource_guard import Guard
from rules import Labeler


def signal_curves(evidence, found, gold, size):
    chosen, score, _, probabilities = evidence
    good = found == gold
    known, unknown=gold<size,gold==size
    bins=[]
    predicted_outcome = np.where(found<size,0,found-size+1)
    decision_correct=predicted_outcome==np.where(gold<size,0,gold-size+1)
    confidence=probabilities[np.arange(len(found)),predicted_outcome]
    for a,b in zip(np.linspace(0,1,11)[:-1],np.linspace(0,1,11)[1:]):
        mask=(confidence>=a)&(confidence<(b if b<1 else 1.000001))
        if mask.any():
            bins.append({"count":int(mask.sum()),"mean_confidence":float(confidence[mask].mean()),
                         "outcome_accuracy":float(decision_correct[mask].mean())})
    steps=np.unique(np.r_[np.quantile(score,np.linspace(0,1,100)),np.nextafter(np.float64(score.max()),np.inf)])
    risk=[]
    for cut in steps:
        accepted=score>=cut
        right=accepted&(chosen==gold)&known
        risk.append({"threshold":float(cut),"coverage":float(accepted.mean()),
                     "unsupported_false_acceptance":float((accepted&unknown).sum()/max(int(unknown.sum()),1)),
                     "correct_supported_recall":float(right.sum()/max(int(known.sum()),1)),
                     "selective_risk":float(1-right.sum()/accepted.sum()) if accepted.any() else None})
    mask=known|unknown
    fpr,tpr,_=roc_curve(known[mask],score[mask])
    precision,recall,_=precision_recall_curve(known[mask],score[mask])
    return {"reliability":bins,"outcome_ece":sum(b["count"]*abs(b["mean_confidence"]-b["outcome_accuracy"])
                                                 for b in bins)/len(gold),
            "risk_coverage":risk,"roc":{"fpr":fpr.tolist(),"tpr":tpr.tolist()},
            "precision_recall":{"precision":precision.tolist(),"recall":recall.tolist()},
            "accuracy":float(good.mean())}


def retrieval(data,gold,size):
    valid=gold<size
    pairs=data["ids"][valid]==gold[valid,None]
    found=pairs.any(1)
    hit=np.where(found,1/(1+pairs.argmax(1)),0)
    return {"supported":int(valid.sum()),"recall":{str(k):float(pairs[:,:k].any(1).mean()) for k in (1,3,5,12)},
            "mrr_at_12":float(hit.mean())}


def grouped_interval(rows,gold,found,size):
    _, groups=np.unique([r["group"] for r in rows],return_inverse=True)
    denominators=np.bincount(groups)
    correct=np.bincount(groups,weights=found==gold)
    unknown=np.bincount(groups,weights=gold==size)
    incorrect=np.bincount(groups,weights=(gold==size)&(found<size))
    rng=np.random.default_rng(60241)
    accuracy,far=[],[]
    for _ in range(500):
        sample=rng.integers(len(correct),size=len(correct))
        accuracy.append(correct[sample].sum()/denominators[sample].sum())
        far.append(incorrect[sample].sum()/max(unknown[sample].sum(),1))
    return {"method":"validation-group bootstrap, 500 replicates",
            "exact_accuracy_95":np.quantile(accuracy,[.025,.975]).tolist(),
            "false_acceptance_95":np.quantile(far,[.025,.975]).tolist()}


def slices(rows,gold,pred,lex):
    label_groups=Counter(r["concept"] for r in rows if r["decision"]=="MATCH")
    selectors={
        "en":lambda r:r["language"]=="en", "ms":lambda r:r["language"]=="ms",
        "ms-en":lambda r:r["language"]=="ms-en","id":lambda r:r["language"]=="id",
        "other_languages":lambda r:r["language"] not in {"en","ms","ms-en","id"},
        "rare_supported":lambda r:r["decision"]=="MATCH" and label_groups[r["concept"]]<10,
        "frequent_supported":lambda r:r["decision"]=="MATCH" and label_groups[r["concept"]]>=10,
        "challenging_negatives":lambda r:r["decision"]=="NO_MATCH" and r["acquisition_stratum"]=="challenging_negative",
        "ambiguous":lambda r:r["decision"]=="ASK","observed":lambda r:r["origin"]=="observed",
        "generated":lambda r:r["origin"]!="observed",
        "rule_confirmed_only":lambda r:r["evidence"]!="category-secondary-name-and-frozen-semantic-verification",
        "semantic_verified":lambda r:r["evidence"]=="category-secondary-name-and-frozen-semantic-verification",
    }
    selectors.update({f"source:{name}":lambda r,name=name:r["source"]==name for name in {r["source"] for r in rows}})
    result={}
    for name,rule in selectors.items():
        mask=np.array([rule(r) for r in rows])
        result[name]=(decision_metrics(pred[mask],gold[mask],len(lex.items)) if mask.any() else {"total":0})
    return result


def score_methods(data, rows, lex, study, train_dir, device, guard):
    gold,_,_=targets(rows,data,lex)
    size=len(lex.items)
    guards=title_guards(rows,lex)
    methods,predictions={},{}
    for name,policy in study["calibration"].items():
        if name in BASELINES:
            evidence=baseline_evidence(name,data)
            latency=None
        else:
            trial=policy["trial"]
            weights=train_dir/trial/"best.pt"
            meta=study["trials"][trial]
            if digest(weights)!=meta["weights_sha256"]:
                raise ValueError("Selected model weights changed")
            rank,decision,latency=raw_predictions(weights,meta["architecture"],data,device,guard)
            evidence=model_evidence(rank,decision,data["ids"],policy["temperature"])
        predicted=apply_policy(evidence,policy["match_threshold"],policy["ask_threshold"],size,
                               guards if policy.get("use_title_guards") else None)
        predictions[name]=predicted
        result=decision_metrics(predicted,gold,size)
        result.update(slices=slices(rows,gold,predicted,lex),
                      curves=signal_curves(evidence,predicted,gold,size) if name in {"ann","dnn"} else None,
                      batch_head_ms_per_row=latency)
        raw=policy.get("neural_or_baseline_only",policy)
        raw_prediction=apply_policy(evidence,raw["match_threshold"],raw["ask_threshold"],size)
        result["without_title_guards"]={k:v for k,v in decision_metrics(raw_prediction,gold,size).items()
            if k in {"accuracy","macroDecisionF1","unsupportedAccepted","supportedCorrect","askCorrect"}}
        result["title_guards_used"]=policy.get("use_title_guards",False)
        if name in {"ann","dnn"}:
            result["grouped_uncertainty"]=grouped_interval(rows,gold,predicted,size)
        methods[name]=result
    best=max(BASELINES,key=lambda name:methods[name]["correct"])
    significance={name:paired(predictions[name],predictions[best],gold) for name in ("ann","dnn")}
    return gold,methods,predictions,{"best_simple":best,"paired_vs_best":significance,
                                    "paired_ann_vs_dnn":paired(predictions["ann"],predictions["dnn"],gold)}


def latency_probe(args,catalog,study,rows,encoder_spec,guard):
    engine=Engine(catalog,Encoder(args.encoder,encoder_spec,args.device,32),guard)
    samples=[r["text"] for r in rows[::max(len(rows)//30,1)][:30]]
    for t in samples[:3]:
        engine.batch([t],engine.encoder.encode([t],guard))
    timings=[]
    for t in samples:
        guard.check()
        start=time.perf_counter()
        engine.batch([t],engine.encoder.encode([t]))
        timings.append(1000*(time.perf_counter()-start))
    family_times={}
    labeler=Labeler({item["id"]:item for item in engine.lex.items})
    size=len(engine.lex.items)
    for name,trial in study["selected"].items():
        spec=study["calibration"][name]
        path=args.study/trial/"best.pt"
        head=AdaptiveRanker(study["trials"][trial]["architecture"]).to(args.device).eval()
        head.load_state_dict(torch.load(path,map_location=args.device,weights_only=True))
        seconds=[]
        for i,t in enumerate([*samples[:3],*samples]):
            guard.check()
            start=time.perf_counter()
            f=engine.batch([t],engine.encoder.encode([t]))
            with torch.inference_mode():
                rank,logits=head(torch.as_tensor(f["pairs"],device=args.device),
                                 torch.as_tensor(f["contexts"],device=args.device))
            evidence=model_evidence(rank.cpu().numpy(),logits.cpu().numpy(),f["ids"],spec["temperature"])
            g=None
            if spec.get("use_title_guards"):
                verdict=labeler.decide({"product_name":t})
                if verdict.outcome=="ASK" and len(verdict.alternatives)>=2:
                    g=np.array([size+1])
                elif verdict.outcome=="NO_MATCH" and verdict.reason=="explicit-nonfood-product-role":
                    g=np.array([size])
            apply_policy(evidence,spec["match_threshold"],spec["ask_threshold"],size,g)
            if i>=3:
                seconds.append(1000*(time.perf_counter()-start))
        family_times[name]={"p50_ms":float(np.percentile(seconds,50)),"p95_ms":float(np.percentile(seconds,95)),
                            "head_bytes":path.stat().st_size}
    return {"scope":"warm single-title encode, retrieval, head and decision policy on the local GPU",
            "titles":len(timings),"p50_ms":float(np.percentile(timings,50)),"p95_ms":float(np.percentile(timings,95)),
            "model":family_times,"encoder_weights_bytes":(args.encoder/"model.safetensors").stat().st_size}


def evaluate(args):
    args.out.mkdir()
    study_path=args.study/"study-selection.json"
    study=json.loads(study_path.read_bytes())
    if digest(args.cache/"dataset-manifest.json")!=study["dataset_sha256"]:
        raise ValueError("Dataset or policy changed before final development scoring")
    catalog=json.loads(args.ontology.read_bytes())
    lex=Lexicon(catalog)
    rows,data,receipt=read_frozen(args.cache,args.ontology,"validation")
    with Guard(args.out/"resource.jsonl",None,None,args.device=="cuda",platform_mode=True) as guard:
        gold,methods,predictions,comparisons=score_methods(data,rows,lex,study,args.study,args.device,guard)
        latency=latency_probe(args,catalog,study,rows,receipt["encoder"],guard)
    size=len(lex.items)
    fields=("concept","canonical_name","fit_support", "validation_support","ann_correct","dnn_correct")
    output_csv(args.out/"class-metrics.csv",fields,(
        {"concept":item["id"],"canonical_name":item["canonical_name"],"fit_support":item["fit_groups"],
         "validation_support":int((gold==i).sum()),"ann_correct":int(((gold==i)&(predictions["ann"]==i)).sum()),
         "dnn_correct":int(((gold==i)&(predictions["dnn"]==i)).sum())}
        for i,item in enumerate(lex.items)))
    fields=("model","correct","total","exact_accuracy","decision_macro_f1","decision_weighted_f1",
            "canonical_macro_f1","canonical_weighted_f1","supported_recall","false_acceptance","ask_recall")
    def summarize(name,v):
        return {"model":name,"correct":v["correct"],"total":v["total"],"exact_accuracy":v["accuracy"],
                "decision_macro_f1":v["macroDecisionF1"],"decision_weighted_f1":v["weightedDecisionF1"],
                "canonical_macro_f1":v["macroExactLabelF1"],"canonical_weighted_f1":v["weightedExactLabelF1"],
                "supported_recall":v["supportedCorrect"]/max(v["supported"],1),
                "false_acceptance":v["unsupportedAccepted"]/max(v["unsupported"],1),
                "ask_recall":v["askCorrect"]/max(v["ask"],1)}
    output_csv(args.out/"development-metrics.csv",fields,(summarize(name,x) for name,x in methods.items()))
    output_csv(args.out/"development-predictions.csv",("id","truth","ann","dnn","best_baseline"),
               ({"id":r["id"],"truth":int(g),"ann":int(predictions["ann"][i]),"dnn":int(predictions["dnn"][i]),
                 "best_baseline":int(predictions[comparisons["best_simple"]][i])}
                for i,(r,g) in enumerate(zip(rows,gold,strict=True))))
    resource=[]
    for log in (args.cache/"resource.jsonl",args.study/"resource.jsonl",args.out/"resource.jsonl"):
        if log.is_file():
            resource.extend(json.loads(line) for line in log.read_text(encoding="utf8").splitlines())
    hardware={"samples":len(resource),"max_gpu_c":max(x["gpu_c"] for x in resource),
              "peak_vram_mib":max(x["vram_used_mib"] for x in resource),"min_available_ram_gib":min(
                  x["available_ram"] for x in resource)/1024**3,
              "max_platform_zone_c":max(z["celsius"] for x in resource for z in x["platform_zones"])}
    write(args.out/"development-results.json",{"scope":"naturally distributed retained development labels, machine-generated",
         "method_results":methods,"retrieval":retrieval(data,gold,size),"comparisons":comparisons,"latency":latency,
         "resources":hardware,"eligible_rows":len(rows),"validation_outcomes":dict(Counter(r["decision"] for r in rows)),
         "ontology_active":size,"ontology_validated":int(np.unique(gold[gold<size]).size),
         "study_selection_sha256":digest(study_path),"dataset_manifest_sha256":study["dataset_sha256"],
         "official_gate":{"minimum_exact_accuracy":.80,"maximum_false_acceptance":.05,"paired_exact_p":.05,
                          "phase6_independent_acceptance":"pending fresh protocol-approved scoring"}})
    print(json.dumps({name:summarize(name,v) for name,v in methods.items()},indent=2),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("cache","ontology","study","out","encoder"):
        parser.add_argument(f"--{name}",type=Path,required=True)
    parser.add_argument("--device",choices=("cpu","cuda"),default="cuda")
    torch.set_num_threads(4)
    evaluate(parser.parse_args())
