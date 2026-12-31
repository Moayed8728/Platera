"""Probe the frozen heads and a bounded symbolic overlay on developer controls."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from safetensors.torch import load_file
from scipy.special import softmax
import torch

from matching import normalize
from resource_guard import Guard
from semantic_encoder import LocalEncoder
from semantic_hybrid import alternatives, check
from semantic_ranker import Ranker, decide, decision_metrics, features, label_indices, paired
from splits import hash_file, write_json


# Fixed authored controls. Deliberately mixed positives, unsupported merchandise
# and ambiguous selections. There are no protected cases or human label claims.
CONTROLS = (
    ("en", "boneless skinless portion from chicken thigh", "chicken-thigh"),
    ("en", "whole raw peeled garlic cloves for garlic bread", "garlic"),
    ("en", "rinsed long grain brown rice", "brown-rice"),
    ("en", "pressed tofu block for curry", "tofu"),
    ("en", "unflavoured pasteurized cow milk", "fresh-milk"),
    ("en", "fresh red chillies or dried red chillies", "?"),
    ("en", "whole chicken or chicken breast", "?"),
    ("en", "liquid chicken stock or stock cubes", "?"),
    ("en", "scented tomato hand lotion", None),
    ("en", "coconut milk chocolate truffles", None),
    ("en", "garlic and herb potato crisps", None),
    ("en", "instant noodles with chicken flavour sachet", None),
    ("ms", "sekeping paha ayam mentah", "chicken-thigh"),
    ("ms", "bawang putih sebiji untuk inti roti", "garlic"),
    ("ms", "beras perang mentah dalam kampit", "brown-rice"),
    ("ms", "tauhu keras segi empat", "tofu"),
    ("ms", "susu lembu sejuk tanpa perisa", "fresh-milk"),
    ("ms", "susu sejat atau susu pekat manis", "?"),
    ("ms", "telur ayam atau telur itik segar", "?"),
    ("ms", "cili kering atau cili merah hidup", "?"),
    ("ms", "syampu bawang untuk kulit kepala", None),
    ("ms", "kerepek kentang rasa keju", None),
    ("ms", "biskut kelapa dengan inti coklat", None),
    ("ms", "sambal bilis siap dimakan dalam balang", None),
    ("mixed", "paha ayam boneless chilled untuk grill", "chicken-thigh"),
    ("mixed", "whole bawang putih untuk garlic toast", "garlic"),
    ("mixed", "beras perang long grain raw", "brown-rice"),
    ("mixed", "firm taukua block untuk kari", "tofu"),
    ("mixed", "plain susu lembu pasteurized", "fresh-milk"),
    ("mixed", "dada ayam atau chicken thigh", "?"),
    ("mixed", "dried cili merah or fresh red chili", "?"),
    ("mixed", "susu sejat or sweetened condensed milk", "?"),
    ("mixed", "garlic scented syampu anti dandruff", None),
    ("mixed", "kerepek with salted egg seasoning", None),
    ("mixed", "coconut chocolate biskut wafer", None),
    ("mixed", "ready cooked nasi tomato with chicken pieces", None),
)


def run(args):
    result = {}
    private_rows = [{"language": language, "text": text, "label": label} for language,text,label in CONTROLS]
    source = json.loads(args.data.read_bytes())
    if {normalize(row["text"]) for row in source["rows"]} & {normalize(row["text"]) for row in private_rows}:
        raise ValueError("Challenge controls duplicate the development manifest")
    args.out.mkdir(parents=True, exist_ok=False)
    write_json(args.out/"control-receipt.json", {"scope": "AUTHOR-CONTROLLED, NOT INDEPENDENT", "rows": private_rows})
    torch.set_num_threads(2)
    with Guard(args.out/"resource.jsonl", None, None, True, platform_mode=True) as guard:
        for family in ("ann", "dnn"):
            directory=args.frozen/family
            info=json.loads((directory/"candidate.json").read_bytes())
            spec = info["encoder"]
            if info["activation"] != "WITHHELD" or hash_file(directory/"model.safetensors") != info["weightsSha256"]:
                raise ValueError("The development candidate must match its frozen receipt")
            path = args.base if spec["dimension"] == 768 else args.small
            encoder = LocalEncoder(path, spec, "cuda", 8)
            catalog = info["catalog"]
            phrases = alternatives(catalog)
            size = len(catalog)
            labels = label_indices(private_rows,catalog)
            names = [normalize(term) for ingredient in catalog for term in (ingredient["name"], *ingredient["aliases"])]
            anchors = []
            for i in range(0,len(names),8):
                guard.check()
                with torch.autocast("cuda", dtype=torch.float16):
                    anchors.extend(encoder.encode_transient(names[i:i+8]))
            anchor_matrix = np.array(anchors)
            rows, hybrid, times = [], [], []
            model = None
            cfg = info["calibration"]
            for _,text,_ in CONTROLS:
                guard.check()
                torch.cuda.synchronize()
                start = perf_counter()
                with torch.autocast("cuda", dtype=torch.float16):
                    query = encoder.encode_transient([normalize(text)])
                pair,ctx,_ = features([text],catalog,query,anchor_matrix)
                if model is None:
                    model = Ranker(pair.shape[-1],ctx.shape[-1],info["architecture"]).to("cuda").eval()
                    model.load_state_dict(load_file(directory/"model.safetensors"))
                with torch.inference_mode(), torch.autocast("cuda",dtype=torch.float16):
                    logits = model(torch.from_numpy(pair).cuda(),torch.from_numpy(ctx).cuda()).float().cpu().numpy()
                score = softmax(logits/cfg["temperature"],axis=1)
                found = int(decide(score,size,cfg["threshold"],cfg["margin"])[0])
                intervention = check(text,phrases)
                adjusted = {"ASK":size+1,"NO_MATCH":size}.get(intervention,found)
                torch.cuda.synchronize()
                if rows:
                    times.append((perf_counter()-start)*1000)
                rows.append(found)
                hybrid.append(adjusted)
            raw, assisted = np.array(rows), np.array(hybrid)
            result[family] = {"candidate":info["candidate"],"neuralOnly":decision_metrics(raw,labels,size),
                              "symbolicOverlay":decision_metrics(assisted,labels,size),
                              "pairedOverlayVersusNeural":paired(assisted,raw,labels),
                              "interactiveMs":{"p50":float(np.median(times)),"p95":float(np.percentile(times,95))}}
            del model, encoder
            torch.cuda.empty_cache()
    write_json(args.out/"challenge.json",{"scope":"36 fresh authored development controls; no threshold updates",
                                         "developmentManifestSha256":hash_file(args.data),
                                         "models":result,"activation":"WITHHELD"})


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("data","frozen","small","base","out"):
        parser.add_argument(f"--{name}",type=Path,required=True)
    run(parser.parse_args())
