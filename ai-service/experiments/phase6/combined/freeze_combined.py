"""Freeze the two selected development candidates and reviewer-only scorer."""

import argparse
import importlib.metadata as versions
import json
from pathlib import Path
import shutil
import sys

from combined_data import HERE, digest, write
from combined_labels import output_csv


RUNTIME_FILES = {
    "combined": ("combined_data.py","combined_labels.py","combined_features.py","cache_features.py",
                 "combined_train.py","combined_evaluation.py","review_combined.py"),
    "ontology": ("label_development.py","off_release.py","audit.py","rules.py","report.py"),
    "recovery": ("resource_guard.py","semantic_ranker.py","semantic_encoder.py","matching.py","splits.py"),
    ".": ("encoder.py","data.py"),
}
DEPENDENCIES=("numpy","scipy","scikit-learn","rapidfuzz","torch","transformers","tokenizers","safetensors",
              "pyarrow","matplotlib")


def freeze(args):
    selection=json.loads((args.study/"study-selection.json").read_bytes())
    dataset=json.loads((args.cache/"dataset-manifest.json").read_bytes())
    results=json.loads((args.evaluation/"development-results.json").read_bytes())
    if (digest(args.cache/"dataset-manifest.json")!=selection["dataset_sha256"] or
        digest(args.ontology)!=selection["ontology_sha256"] or
        results["study_selection_sha256"]!=digest(args.study/"study-selection.json")):
        raise ValueError("Frozen model, ontology and development receipts must agree")
    args.out.mkdir()
    models=args.out/"candidates"
    weights=args.out/"encoder"
    models.mkdir()
    weights.mkdir()
    cfg={}
    for family, trial in selection["selected"].items():
        architecture=selection["trials"][trial]
        src=args.study/trial/"best.pt"
        if digest(src)!=architecture["weights_sha256"]:
            raise ValueError("Selected weights differ from their study receipt")
        name=f"{family}-combined-v1.pt"
        shutil.copyfile(src,models/name)
        cfg[family]={"candidate":f"{family}-combined-v1","weights":f"candidates/{name}",
                     "architecture":architecture["architecture"],"trial":trial,
                     "parameters":selection["calibration"][family]}
    encoder=dataset["encoder"]
    for member,sha in encoder["files"].items():
        if digest(args.encoder/member)!=sha:
            raise ValueError("Pretrained asset identity changed")
        shutil.copyfile(args.encoder/member,weights/member)
    for folder,names in RUNTIME_FILES.items():
        target=args.out/"runtime"/folder
        target.mkdir(parents=True,exist_ok=True)
        for name in names:
            shutil.copyfile(HERE.parent/folder/name,target/name)
    shutil.copyfile(args.ontology,args.out/"ontology.json")
    concepts=json.loads(args.ontology.read_bytes())["concepts"]
    output_csv(args.out/"ontology.csv",("id","canonical_name","hierarchy","status","fit_groups","concept_uuid","previous_48_id"),
               ({"id":c["id"],"canonical_name":c["canonical_name"],"hierarchy":"/".join(c["hierarchy"]),
                 "status":c["status"],"fit_groups":c["fit_groups"],"concept_uuid":c["concept_uuid"],
                 "previous_48_id":c.get("previous_48_id")} for c in concepts))
    output_csv(args.out/"aliases.csv",("id","language","alias","status"),
               ({"id":c["id"],"language":language,"alias":alias,"status":c["status"]}
                for c in concepts for language,aliases in c["aliases"].items() for alias in aliases))
    shutil.copyfile(args.specification,args.out/"EVALUATOR.md")
    shutil.copyfile(args.label_specification,args.out/"LABELING-SPEC.md")
    write(args.out/"inference.json",{"encoder":encoder,"models":cfg,"baseline_policies":{
        key:value for key,value in selection["calibration"].items() if key not in cfg},
        "official_requirements":{"exact_accuracy_min":.80,"unsupported_false_acceptance_max":.05,
                                 "paired_exploratory_p_limit":.05,"requires_independent_approval":True},
        "schema":{"input":["id","text"],"reference":["id","decision","concept"],"decisions":["MATCH","NO_MATCH","ASK"],
                  "text_max_chars":330},"python":sys.version.split()[0],
        "study_sha256":digest(args.study/"study-selection.json")})
    dependencies={name:versions.version(name) for name in DEPENDENCIES}
    (args.out/"requirements-runtime.txt").write_text("".join(f"{name}=={version}\n" for name,version in dependencies.items()),
                                                     encoding="utf-8")
    write(args.out/"candidate-manifest.json",{
        "status":"DEVELOPMENT_FROZEN_PENDING_INDEPENDENT_ACCEPTANCE","reference_labels_included":False,
        "development_sha256": digest(args.evaluation/"development-results.json"),
        "ontology_sha256":digest(args.out/"ontology.json"),
        "dependency_versions":dependencies, "sha256":{path.relative_to(args.out).as_posix():digest(path)
            for path in sorted(args.out.rglob("*")) if path.is_file()}})
    print("Frozen candidate manifest",digest(args.out/"candidate-manifest.json"),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ("cache","study","ontology","evaluation","encoder","specification","label_specification","out"):
        parser.add_argument(f"--{n.replace('_','-')}",type=Path,required=True)
    freeze(parser.parse_args())
