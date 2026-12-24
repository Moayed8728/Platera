"""Bounded custom CNN training on an approved EVAL-002 manifest; no automatic downloads."""

import argparse
import copy
import hashlib
import json
import os
import platform
import random
import sys
import subprocess
import time
from pathlib import Path

import numpy as np
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
import torch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import image_data as idata
import image_baselines as ib
from cnn import CameraClassifier,ImageRows,IngredientCNN,IMAGE_SIZE
from hardware import peak_ram_bytes
import mendeley_development


def audit_manifest(directory,images):
    rows=idata.load_manifest(directory)
    root=images.resolve()
    for row in rows:
        if not (root/row["file"]).resolve().is_relative_to(root):
            raise ValueError("Image manifest path escapes approved root")
    errors=idata.validate(rows,root)
    if errors:
        raise ValueError("Image manifest validation failed: "+"; ".join(errors[:5]))
    splits=json.loads((directory/"splits.json").read_text())
    if splits!=idata.build(rows,splits["seed"]):
        raise ValueError("Frozen session split differs from the approved builder")
    errors=idata.leakage(rows,splits,root)
    if errors:
        raise ValueError("Capture-session or near-duplicate leakage detected")
    lookup={row["imageId"]:row for row in rows}
    grouped={name:[lookup[key] for key in data["imageIds"]] for name,data in splits["splits"].items()}
    classes=tuple(splits["classes"])
    if classes!=idata.CLASSES:
        raise ValueError("CNN classes require EVAL-002/Moayed review before changing")
    for split in ("train","validation","test"):
        if not set(classes)<={row["label"] for row in grouped[split]}:
            raise ValueError("Every known class needs independent sessions in each split")
    if any(row["label"]==idata.UNKNOWN for name in ("train","test") for row in grouped[name]):
        raise ValueError("Unknown images must be reserved for validation/OOD")
    if not any(row["label"]==idata.UNKNOWN for row in grouped["validation"]) or not grouped["ood"]:
        raise ValueError("Validation unknowns and held-out OOD images are required")
    return grouped,splits,classes


def probabilities(model,rows,images,classes,device,batch_size,temperature=1.0,return_logits=False):
    loader=torch.utils.data.DataLoader(ImageRows(rows,images,classes),batch_size=batch_size,num_workers=0)
    output=[]
    model.eval()
    with torch.inference_mode():
        for x,_ in loader:
            logits=model(x.to(device))
            output.extend((logits if return_logits else torch.softmax(logits/temperature,1)).cpu().tolist())
    return output


def fit_temperature(logits,labels):
    """Single bounded temperature fitted on known validation logits only."""
    values=torch.tensor(logits,dtype=torch.float32)
    targets=torch.tensor(labels,dtype=torch.long)
    log_temperature=torch.nn.Parameter(torch.zeros(()))
    optimizer=torch.optim.LBFGS([log_temperature],lr=0.1,max_iter=30)
    def closure():
        optimizer.zero_grad()
        loss=torch.nn.functional.cross_entropy(values/log_temperature.exp().clamp(0.25,4),targets)
        loss.backward()
        return loss
    optimizer.step(closure)
    return log_temperature.exp().clamp(0.25,4).detach().item()


def select_threshold(labels,probabilities,classes):
    scores=[max(row) for row in probabilities]
    guesses=[classes[max(range(len(row)),key=row.__getitem__)] for row in probabilities]
    # Include a reject-all threshold when every unknown is confidently misclassified.
    thresholds=sorted({step/100 for step in range(101)}|{1.0})
    def score(threshold):
        predicted=[guess if confidence>=threshold else idata.UNKNOWN for guess,confidence in zip(guesses,scores,strict=True)]
        return (ib.metrics(labels,predicted,classes)["macroF1"] or 0)+(ib.rejection(labels,predicted)["correctRejection"] or 0)
    threshold=max(thresholds,key=lambda value:(score(value),value))
    return threshold


def run(directory,images,out,epochs=50,batch_size=16,device="auto",final=False,synthetic_smoke=False,
        known_mendeley_development=False):
    if out.exists():
        raise ValueError("Refusing to overwrite CNN experiment evidence")
    if type(epochs) is not int or not 1<=epochs<=100 or batch_size not in (4,8,16):
        raise ValueError("CNN bounds: 1–100 epochs and batch 4/8/16")
    if known_mendeley_development and (final or synthetic_smoke):
        raise ValueError("Known-class development does not support final or synthetic scoring")
    loader = mendeley_development.load if known_mendeley_development else audit_manifest
    grouped,splits,classes=loader(directory,images)
    out.mkdir(parents=True)
    random.seed(20261225)
    np.random.seed(20261225)
    torch.manual_seed(20261225)
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark=False
    if device=="auto":device="cuda" if torch.cuda.is_available() else "cpu"
    if device not in {"cpu","cuda"} or (device=="cuda" and not torch.cuda.is_available()):
        raise ValueError("Requested CNN device is unavailable; choose CPU explicitly")
    if device=="cuda":
        torch.cuda.reset_peak_memory_stats()
    model=IngredientCNN(len(classes)).to(device)
    optimizer=torch.optim.Adam(model.parameters(),lr=0.001,weight_decay=0.0001)
    train_loader=torch.utils.data.DataLoader(ImageRows(grouped["train"],images,classes,True),batch_size=batch_size,
        shuffle=True,num_workers=0,generator=torch.Generator().manual_seed(20261225))
    known_validation=[row for row in grouped["validation"] if row["label"]!=idata.UNKNOWN]
    val_loader=torch.utils.data.DataLoader(ImageRows(known_validation,images,classes),batch_size=batch_size,num_workers=0)
    best_loss,stale,curve,best_epoch=float("inf"),0,[],0
    start=time.perf_counter()
    for epoch in range(1,epochs+1):
        model.train()
        train_loss=0.0
        for x,y in train_loader:
            optimizer.zero_grad()
            loss=torch.nn.functional.cross_entropy(model(x.to(device)),y.to(device))
            loss.backward()
            optimizer.step()
            train_loss+=loss.item()*len(x)
        model.eval()
        val_loss=0.0
        with torch.inference_mode():
            for x,y in val_loader:
                val_loss+=torch.nn.functional.cross_entropy(model(x.to(device)),y.to(device)).item()*len(x)
        val_loss/=len(known_validation)
        curve.append({"epoch":epoch,"trainLoss":train_loss/len(grouped["train"]),"validationLoss":val_loss})
        if val_loss<best_loss-0.00001:
            best_loss,best_epoch,stale=val_loss,epoch,0
            state={name:tensor.detach().cpu() for name,tensor in model.state_dict().items()}
            torch.save(state,out/"cnn.pt")
        else:stale+=1
        if stale>=10:break
    model.load_state_dict(torch.load(out/"cnn.pt",map_location=device,weights_only=True))
    calibration_logits=probabilities(model,known_validation,images,classes,device,batch_size,return_logits=True)
    temperature=fit_temperature(calibration_logits,[classes.index(row["label"]) for row in known_validation])
    validation_prob=probabilities(model,grouped["validation"],images,classes,device,batch_size,temperature)
    threshold = None if known_mendeley_development else select_threshold(
        [row["label"] for row in grouped["validation"]],validation_prob,classes)
    report={"protocol":"cog-006-custom-cnn-v1","syntheticSmokeOnly":synthetic_smoke,
        "testScored":final,"device":device,"imageSize":IMAGE_SIZE,"batchSize":batch_size,"workers":0,
        "seed":20261225,"mixedPrecision":False,"architecture":"platera-custom-cnn-v1",
        "parameters":sum(parameter.numel() for parameter in model.parameters()),"trainingCurve":curve,
        "bestEpoch":best_epoch,"durationSeconds":time.perf_counter()-start,"threshold":threshold,"temperature":temperature,
        "peakProcessRamBytes":peak_ram_bytes(),"peakGpuAllocatedBytes":torch.cuda.max_memory_allocated() if device=="cuda" else 0,
        "splitSha256":{name:data["sha256"] for name,data in splits["splits"].items()},"metrics":{},
        "environment":{"python":platform.python_version(),"torch":torch.__version__,"numpy":np.__version__,
            "gitHead":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
            "workingTreeDirty":bool(subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,text=True).strip()),
            "sourceSha256":{name:hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest()
                            for name in ("cnn.py","train_cnn.py")}}}
    if known_mendeley_development:
        report.update(datasetApproval=splits["approval"], captureSessionsVerified=False, oodScored=False,
                      splitClassCounts={name: info["classCounts"] for name, info in splits["splits"].items()},
                      rejectionCalibration="PENDING independent unknown validation set")
    for split in (("validation","test","ood") if final else ("validation",)):
        probability=validation_prob if split=="validation" else probabilities(model,grouped[split],images,classes,device,batch_size,temperature)
        guesses=[classes[max(range(len(row)),key=row.__getitem__)]
                 if threshold is None or max(row)>=threshold else idata.UNKNOWN for row in probability]
        gold=[row["label"] for row in grouped[split]]
        report["metrics"][split]=ib.metrics(gold,guesses,classes)
        if threshold is not None:
            report["metrics"][split]["rejection"]=ib.rejection(gold,guesses)
    checksum=hashlib.sha256((out/"cnn.pt").read_bytes()).hexdigest()
    metadata={"architecture":"platera-custom-cnn-v1","imageSize":IMAGE_SIZE,"classes":classes,
        "threshold":1.0 if threshold is None else threshold,
        "modelVersion":"mendeley-v1-known-class-development" if known_mendeley_development else
        "custom-cnn-smoke-only" if synthetic_smoke else "custom-cnn-development-v1",
        "rejectionCalibration": "PENDING" if threshold is None else "VALIDATION_FITTED",
        "checkpointSha256":checksum,"temperature":temperature,"productionActivation":"WITHHELD pending permitted real data, independent validation, contracts and review"}
    (out/"manifest.json").write_text(json.dumps(metadata,indent=2)+"\n",encoding="utf-8",newline="\n")
    # Re-open the actual saved checkpoint on CPU, independently of the training device.
    restored=CameraClassifier.load(out,device="cpu")
    sample=grouped["validation"][0]
    result = restored.predict((images/sample["file"]).read_bytes())
    report["cpuCheckpointVerified"] = result.model_version == metadata["modelVersion"]
    if known_mendeley_development:
        cpu_scores = probabilities(restored.model, grouped["validation"][:batch_size], images, classes, "cpu",
                                   batch_size, temperature)
        error = max(abs(cpu - reference) for actual, expected in zip(cpu_scores, validation_prob, strict=False)
                    for cpu, reference in zip(actual, expected, strict=True))
        if error > 0.0001:
            raise ValueError("CPU checkpoint probabilities disagree with the training device")
        report["cpuValidationProbabilityMaxError"] = error
        report["cpuInferenceSamples"] = len(cpu_scores)
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8",newline="\n")
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest",type=Path,required=True)
    parser.add_argument("--images",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--epochs",type=int,default=50)
    parser.add_argument("--batch-size",type=int,default=16)
    parser.add_argument("--device",choices=("auto","cpu","cuda"),default="auto")
    parser.add_argument("--final",action="store_true")
    parser.add_argument("--known-mendeley-development", action="store_true",
                        help="Use only reviewed Mendeley known-class train/validation memberships")
    args=parser.parse_args()
    report=run(args.manifest,args.images,args.out,args.epochs,args.batch_size,args.device,args.final,
               known_mendeley_development=args.known_mendeley_development)
    print(json.dumps({key:report[key] for key in ("device","durationSeconds","bestEpoch","threshold","testScored")},indent=2))
