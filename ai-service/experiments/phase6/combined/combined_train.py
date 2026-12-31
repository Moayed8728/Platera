"""Fit shallow/deep identity rankers without access to final development outcomes."""

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
import time

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import softmax
import torch
from torch import nn
from torch.nn import functional as F

from cache_features import read_csv
from combined_data import digest, write
from combined_features import BASELINES, CONTEXT_FEATURES, PAIR_FEATURES, Lexicon
from resource_guard import Guard
from rules import Labeler
from semantic_ranker import decision_metrics, paired


@dataclass(frozen=True)
class Trial:
    name: str
    widths: tuple
    dropout: float
    lr: float
    weight_decay: float
    seed: int


TRIALS = (
    Trial("ann48", (48,), .12, .002, .001, 60127),
    Trial("ann96", (96,), .16, .0014, .001, 60127),
    Trial("dnn64", (64,64,32,24), .17, .0014, .002, 60127),
    Trial("dnn96", (96,96,48,32), .21, .001, .002, 60127),
)


class AdaptiveRanker(nn.Module):
    def __init__(self, cfg):
        super().__init__()
        widths = cfg["widths"]
        self.blocks = nn.ModuleList(nn.Sequential(nn.Linear(a,b),nn.LayerNorm(b),nn.GELU(),nn.Dropout(cfg["dropout"]))
                                    for a,b in zip((PAIR_FEATURES,*widths),widths))
        self.score = nn.Linear(widths[-1],1)
        if len(widths)>1:
            self.outcome = nn.Sequential(nn.Linear(CONTEXT_FEATURES+widths[-1]+2,32),nn.GELU(),
                                         nn.Dropout(cfg["dropout"]),nn.Linear(32,3))
        else:
            self.outcome = nn.Linear(CONTEXT_FEATURES+widths[-1]+2,3)

    def forward(self, pairs, context):
        for block in self.blocks:
            updated = block(pairs)
            pairs = updated+pairs if updated.shape[-1]==pairs.shape[-1] else updated
        ranks = self.score(pairs).squeeze(-1)
        peaks = ranks.topk(2,dim=1).values
        decision = self.outcome(torch.cat((context, pairs.amax(1), peaks),1))
        return ranks,decision


def read_frozen(cache, ontology, part):
    manifest = json.loads((cache/"dataset-manifest.json").read_bytes())
    if digest(ontology)!=manifest["ontology_sha256"]:
        raise ValueError("The ontology no longer matches the sealed dataset")
    keys = [f"{part}-{suffix}" for suffix in ("features.npz","labeled.csv")]
    if any(digest(cache/key)!=manifest["files"][key] for key in keys):
        raise ValueError("The feature or label checksum differs")
    rows = read_csv(cache/keys[1])
    with np.load(cache/keys[0],allow_pickle=False) as library:
        data = {name:library[name] for name in library.files}
    if data["record_ids"].tolist()!=[r["id"] for r in rows]:
        raise ValueError("Frozen label and feature rows disagree")
    return rows,data,manifest


def targets(rows, features, lex):
    size = len(lex.items)
    gold = np.array([lex.ids[r["concept"]] if r["decision"]=="MATCH" else size+(r["decision"]=="ASK")
                     for r in rows],dtype=np.int64)
    kind = np.minimum(np.where(gold<size,0,gold-size+1),2)
    equal = features["ids"]==gold[:,None]
    candidate = np.where(equal.any(1),equal.argmax(1),-1)
    return gold,kind,candidate


def objective(rank, outcome, kinds, positions, contexts, class_weights, rarity):
    decision_loss = F.cross_entropy(outcome,kinds,weight=class_weights,reduction="none")
    hard_negative = 1. + .4*((kinds==1) & (contexts[:,8]>.79)).float()
    decision_loss = (decision_loss*hard_negative).mean()
    known = positions>=0
    present = positions.clamp_min(0)
    chosen = rank.gather(1,present[:,None]).squeeze(1)
    challengers = rank.scatter(1,present[:,None],-1.e4).max(1).values
    contrast = F.cross_entropy(rank,present,reduction="none") + .25*F.softplus(challengers-chosen+.3)
    importance = known.float()*rarity
    return decision_loss + (importance*contrast).sum()/importance.sum().clamp_min(1)


def torch_inputs(features,kinds,positions,gold,fit,device):
    pairs = torch.as_tensor(features["pairs"],device=device)
    contexts = torch.as_tensor(features["contexts"],device=device)
    kinds = torch.as_tensor(kinds,device=device)
    positions = torch.as_tensor(positions,device=device)
    counts = Counter(gold[fit].tolist())
    rare = torch.tensor([min(2.,max(.5,math.sqrt(20/max(counts[k],1)))) for k in gold],
                        dtype=torch.float32,device=device)
    return (pairs,contexts,kinds,positions,rare)


def epoch_score(head,tensors,index,candidates,gold,size,weights,guard):
    head.eval()
    losses,total,predictions = 0.,0,[]
    with torch.inference_mode():
        for offset in range(0,len(index),512):
            guard.check()
            subset=index[offset:offset+512]
            p,c,d,r,w = [t[subset] for t in tensors]
            rank, outcome = head(p,c)
            loss = objective(rank,outcome,d,r,c,weights,w)
            kind = outcome.argmax(1).cpu().numpy()
            best = rank.argmax(1).cpu().numpy()
            ids = candidates[subset,best]
            predictions.extend(np.where(kind==0,ids,size+kind-1).tolist())
            losses+=float(loss)*len(subset)
            total+=len(subset)
    metrics = decision_metrics(np.asarray(predictions),gold[index],size)
    return {"loss": losses/total, "accuracy":metrics["accuracy"],"macro_f1":metrics["macroDecisionF1"]}


def fit_one(trial,args,tensors,fit,selection,candidates,gold,kinds,size,guard):
    out=args.out/trial.name
    out.mkdir(exist_ok=True)
    cfg=asdict(trial)
    checkpoint=out/"checkpoint.pt"
    contract={"trial":json.loads(json.dumps(cfg)),"data_manifest":digest(args.cache/"dataset-manifest.json"),
              "batch":args.batch,"epochs":args.epochs,"patience":args.patience}
    saved=out/"contract.json"
    if saved.exists() and json.loads(saved.read_bytes())!=contract:
        raise ValueError("Resume requires the original trial and data")
    write(saved,contract)
    if (out/"result.json").exists():
        saved_result=json.loads((out/"result.json").read_bytes())
        checkpoint_epoch=next(epoch["epoch"] for epoch in saved_result["history"]
                              if epoch["selection"]["loss"]==saved_result["selection_loss"])
        if checkpoint_epoch!=saved_result["selected_epoch"]:
            saved_result["selected_epoch"]=checkpoint_epoch
            write(out/"result.json",saved_result)
        return saved_result
    torch.manual_seed(trial.seed)
    rng=np.random.default_rng(trial.seed)
    model=AdaptiveRanker(cfg).to(args.device)
    optimizer=torch.optim.AdamW(model.parameters(),lr=trial.lr,weight_decay=trial.weight_decay)
    scheduler=torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer,factor=.5,patience=2,min_lr=trial.lr/32)
    counts=np.bincount(kinds[fit],minlength=3)
    class_weights=torch.tensor(np.clip((counts.max()/np.maximum(counts,1))**.48,1,15),
                               dtype=torch.float32,device=args.device)
    scaler=torch.amp.GradScaler("cuda",enabled=args.device=="cuda")
    history=[]
    best,stale=float("inf"),0
    if checkpoint.is_file():
        state=torch.load(checkpoint,map_location=args.device,weights_only=False)
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        scaler.load_state_dict(state["scaler"])
        history,best,stale=state["history"],state["best"],state["stale"]
        rng.bit_generator.state=state["rng"]
        torch.set_rng_state(state["torch_rng"].cpu())
        if args.device=="cuda":
            torch.cuda.set_rng_state_all([state_tensor.cpu() for state_tensor in state["cuda_rng"]])
    for epoch in range(len(history)+1,args.epochs+1):
        if stale>=args.patience:
            break
        model.train()
        order=rng.permutation(fit)
        losses,n=0.,0
        for offset in range(0,len(order),args.batch):
            guard.check()
            part=order[offset:offset+args.batch]
            p,c,d,r,w=[t[part] for t in tensors]
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type=args.device,enabled=args.device=="cuda",dtype=torch.float16):
                rank,outcome=model(p,c)
                loss=objective(rank.float(),outcome.float(),d,r,c,class_weights,w)
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
            scaler.step(optimizer)
            scaler.update()
            losses+=float(loss.detach())*len(part)
            n+=len(part)
        training=epoch_score(model,tensors,fit,candidates,gold,size,class_weights,guard)
        monitor=epoch_score(model,tensors,selection,candidates,gold,size,class_weights,guard)
        scheduler.step(monitor["loss"])
        history.append({"epoch":epoch,"optimization_loss":losses/n,"train":training,"selection":monitor,
                        "learning_rate":optimizer.param_groups[0]["lr"]})
        if monitor["loss"]<best-1.e-4:
            best,stale=monitor["loss"],0
            torch.save(model.state_dict(),out/"best.partial")
            (out/"best.partial").replace(out/"best.pt")
        else:
            stale+=1
        torch.save({"model":model.state_dict(),"optimizer":optimizer.state_dict(),"scheduler":scheduler.state_dict(),
                    "scaler":scaler.state_dict(),"history":history,"best":best,"stale":stale,
                    "rng":rng.bit_generator.state,"torch_rng":torch.get_rng_state(),
                    "cuda_rng":torch.cuda.get_rng_state_all() if args.device=="cuda" else []},out/"checkpoint.partial")
        (out/"checkpoint.partial").replace(checkpoint)
        print(f"{trial.name} epoch {epoch} loss={training['loss']:.4f} selection={monitor['loss']:.4f} "
              f"exact={monitor['accuracy']:.4f}",flush=True)
    result={"architecture":cfg,"history":history,
            "selected_epoch":next(epoch["epoch"] for epoch in history if epoch["selection"]["loss"]==best),
            "selection_loss":best,"weights_sha256":digest(out/"best.pt"),
            "training_group_rows":len(fit),"selection_group_rows":len(selection)}
    write(out/"result.json",result)
    return result


def raw_predictions(weights,cfg,data,device,guard):
    head=AdaptiveRanker(cfg).to(device).eval()
    head.load_state_dict(torch.load(weights,weights_only=True,map_location=device))
    rank,decision=[],[]
    start=time.perf_counter()
    with torch.inference_mode():
        for i in range(0,len(data["ids"]),512):
            if guard:
                guard.check()
            out=head(torch.as_tensor(data["pairs"][i:i+512],device=device),
                     torch.as_tensor(data["contexts"][i:i+512],device=device))
            rank.append(out[0].cpu().numpy())
            decision.append(out[1].cpu().numpy())
    return np.concatenate(rank),np.concatenate(decision),(time.perf_counter()-start)*1000/max(len(data["ids"]),1)


def fit_temperature(logits,truth):
    def objective(log_t):
        p=softmax(logits/np.exp(log_t),axis=1)
        return -float(np.log(p[np.arange(len(truth)),truth].clip(1.e-12,1)).mean())
    return float(np.exp(minimize_scalar(objective,bounds=(-1.6,2.3),method="bounded").x))


def model_evidence(ranks, logits, ids, temp):
    rank=softmax(ranks,axis=1)
    chance=softmax(logits/temp,axis=1)
    i=rank.argmax(1)
    return ids[np.arange(len(i)),i], chance[:,0]*np.sqrt(rank[np.arange(len(i)),i]),chance[:,2],chance


def baseline_evidence(name,data):
    column=BASELINES.index(name)
    scores=data["baseline_scores"][:,column,:]
    chosen=data["baseline_ids"][:,column]
    close=scores[:,0]-scores[:,1]
    ask=np.where((data["contexts"][:,5]>0) & (scores[:,0]>.30),.7,0.)
    if name=="exact":
        ask=np.where(data["contexts"][:,6]>1,.99,ask)
        return chosen,np.where((scores[:,0]==1)&(close>.3),1.,0.),ask,np.ones(len(chosen))
    return chosen,scores[:,0],ask,np.clip(scores[:,0],0,1)


def title_guards(rows, lex):
    labeller=Labeler({item["id"]:item for item in lex.items})
    guards=np.full(len(rows),-1,dtype=np.int32)
    for i,row in enumerate(rows):
        result=labeller.decide({"product_name":row["text"]})
        if result.outcome=="NO_MATCH" and result.reason=="explicit-nonfood-product-role":
            guards[i]=len(lex.items)
        if result.outcome=="ASK" and len(result.alternatives)>=2:
            guards[i]=len(lex.items)+1
    return guards


def apply_policy(evidence, threshold, ask_threshold, size, guards=None):
    chosen, score, ask, _ = evidence
    result=np.where((ask>=ask_threshold)&(ask>score),size+1,np.where(score>=threshold,chosen,size))
    return result if guards is None else np.where(guards>=size,guards,result)


def calibrate(evidence,gold,size,guards=None):
    values=evidence[1]
    unknown=gold==size
    known=gold<size
    queries=gold==size+1
    if not unknown.any() or not known.any():
        raise ValueError("Calibration needs supported and unsupported product names")
    cutoffs=np.unique(np.r_[np.quantile(values,np.linspace(0,1,111)),
                            np.nextafter(np.float32(values.max()),np.float32(np.inf))])
    best_key,best=None,None
    for cut in cutoffs:
        if cut<=0:
            continue
        for ask in (.20,.30,.40,.50,.60,.75,1.1):
            outcome=apply_policy(evidence,cut,ask,size,guards)
            far=(unknown&(outcome<size)).sum()/unknown.sum()
            if far>.02:
                continue
            recall=(outcome[known]==gold[known]).mean()
            ask_recall=(outcome[queries]==size+1).mean() if queries.any() else 0.
            reject=(outcome[unknown]==size).mean()
            key=(.54*recall+.28*reject+.18*ask_recall,recall,ask_recall,-far)
            if best_key is None or key>best_key:
                best_key,best=key,{"match_threshold":float(cut),"ask_threshold":ask,"false_accept_on_calibration":float(far),
                                   "calibration_objective":float(key[0])}
    if best is None:
        raise ValueError("Unable to calibrate controlled rejection")
    return best


def subset(data,index):
    return {name:values[index] for name,values in data.items()}


def choose_policy(evidence,gold,size,guards):
    raw=calibrate(evidence,gold,size)
    guarded=calibrate(evidence,gold,size,guards)
    prefer=guarded["calibration_objective"]>raw["calibration_objective"]
    return (guarded if prefer else raw) | {"use_title_guards":prefer, "neural_or_baseline_only":raw,
                                           "guarded_calibration":guarded}


def fit(args):
    args.out.mkdir(exist_ok=True)
    catalog=json.loads(args.ontology.read_bytes())
    lex=Lexicon(catalog)
    rows,features,manifest=read_frozen(args.cache,args.ontology,"train")
    roles=np.array([r["role"] for r in rows])
    gold,kinds,positions=targets(rows,features,lex)
    fit_indices=np.flatnonzero(roles=="fit")
    selection=np.flatnonzero(roles=="selection")
    calibration=np.flatnonzero(roles=="calibration")
    groups={role:{r["group"] for r in rows if r["role"]==role} for role in ("fit","selection","calibration")}
    if any(groups[a]&groups[b] for a,b in (("fit","selection"),("fit","calibration"),("selection","calibration"))):
        raise ValueError("Internal development group leakage")
    size=len(lex.items)
    with Guard(args.out/"resource.jsonl",None,None,args.device=="cuda",platform_mode=True) as guard:
        tensors=torch_inputs(features,kinds,positions,gold,fit_indices,args.device)
        results={trial.name:fit_one(trial,args,tensors,fit_indices,selection,features["ids"],gold,kinds,size,guard)
                 for trial in TRIALS}
        selected={}
        for family in ("ann","dnn"):
            winner=min((name for name in results if name.startswith(family)),key=lambda name:results[name]["selection_loss"])
            trial=next(t for t in TRIALS if t.name==winner)
            variant=Trial(trial.name+"-seed2",trial.widths,trial.dropout,trial.lr,trial.weight_decay,60131)
            results[variant.name]=fit_one(variant,args,tensors,fit_indices,selection,features["ids"],gold,kinds,size,guard)
            selected[family]=min((winner,variant.name), key=lambda name:results[name]["selection_loss"])
        del tensors
        if args.device=="cuda":
            torch.cuda.empty_cache()
        policies={}
        data=subset(features,calibration)
        guards=title_guards([rows[i] for i in calibration],lex)
        for family,name in selected.items():
            ranks,outcomes,_=raw_predictions(args.out/name/"best.pt",results[name]["architecture"],data,args.device,guard)
            temp=fit_temperature(outcomes,kinds[calibration])
            evidence=model_evidence(ranks,outcomes,data["ids"],temp)
            policy=choose_policy(evidence,gold[calibration],size,guards)
            policies[family]=policy | {"temperature":temp,"trial":name,"metrics":decision_metrics(
                apply_policy(evidence,policy["match_threshold"],policy["ask_threshold"],size,
                             guards if policy["use_title_guards"] else None),gold[calibration],size)}
        for name in BASELINES:
            evidence=baseline_evidence(name,data)
            policies[name]=choose_policy(evidence,gold[calibration],size,guards)
        write(args.out/"study-selection.json",{"trials":results,"selected":selected,"calibration":policies,
              "dataset_sha256":digest(args.cache/"dataset-manifest.json"),"ontology_sha256":manifest["ontology_sha256"],
              "splits":{"fit":len(fit_indices),"selection":len(selection),"calibration":len(calibration)},
              "selection_rule":"minimum training-allocation selection objective",
              "calibration_rule":"quality on reserved groups under <=2% false acceptance"})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--ontology",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--device",choices=("cpu","cuda"),default="cuda")
    parser.add_argument("--epochs",type=int,default=32)
    parser.add_argument("--patience",type=int,default=5)
    parser.add_argument("--batch",type=int,default=512)
    torch.set_num_threads(4)
    fit(parser.parse_args())
