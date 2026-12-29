"""Benchmark the fixed prototypes on an external bilingual lexicon slice."""
import argparse
import csv
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

from infer import load_matcher, read
from matching import ASK, ASK_INDEX, NO_MATCH, metrics, normalize
from splits import hash_file, write_json

SOURCE = "https://huggingface.co/datasets/alvations/food-and-beverage/tree/571331a701ce999ce685c03ad17ebf32a12b1de5"
POSITIVE = {"tomato": "tomato", "lettuce": "lettuce", "cauliflower": "cauliflower",
            "broccoli": "broccoli", "garlic": "garlic", "cabbage": "cabbage",
            "shallots": "shallot", "green onion": "spring-onion", "white rice": "white-rice",
            "brown rice": "brown-rice", "glutinous rice": "glutinous-rice",
            "fresh milk": "fresh-milk", "prawn": "prawn", "shrimp": "prawn",
            "whole chicken": "whole-chicken"}
AMBIGUOUS = {"milk", "chicken", "onion", "fish", "chilli"}
UNSUPPORTED = {
    "baked chicken", "broiled chicken", "fried chicken", "boiled chicken", "steamed chicken",
    "cucumber", "carrot", "celery", "mushroom", "asparagus", "chives", "corn", "eggplant",
    "french fries", "cereal", "pasta", "spaghetti", "basmati rice", "cheese", "soy milk",
    "oat milk", "plant based milk", "salami", "yogurt", "butter", "margarine", "sausage",
    "sardine", "salmon", "salmon fillet", "salmon skin", "salmon sashimi", "raw salmon",
    "tuna", "dory fish", "crab", "lobster", "turkey", "duck", "goose", "omelette", "tea",
}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--historical-data", type=Path, nargs="+", required=True)
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--e5", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    torch.set_num_threads(4)
    catalog = read(args.data)["catalog"]
    ids = {row["id"]: i for i, row in enumerate(catalog)}
    exposed = {normalize(row["text"]) for path in [args.data, *args.historical_data] for row in read(path)["rows"]}
    rows = []
    with args.source.open(encoding="utf-8-sig", newline="") as file:
        for record in csv.DictReader(file, delimiter="\t", quoting=csv.QUOTE_NONE):
            english = normalize(record["English"])
            if english not in set(POSITIVE) | AMBIGUOUS | UNSUPPORTED:
                continue
            label = POSITIVE.get(english, ASK if english in AMBIGUOUS else None)
            for language, column in (("en", "English"), ("ms", "Malay")):
                text = record[column].strip()
                key = normalize(text)
                if not key or key in exposed:
                    continue
                rows.append({"group": english, "language": language, "text": text, "label": label})
                exposed.add(key)
    truth = np.array([ASK_INDEX if row["label"] == ASK else ids.get(row["label"], NO_MATCH) for row in rows])
    report = {}
    for method in ("ann", "dnn"):
        runner = load_matcher(SimpleNamespace(run=args.run, data=args.data, e5=args.e5, method=method))
        predictions = [runner(row["text"]) for row in rows]
        values = np.array([ASK_INDEX if row["outcome"] == "ASK" else ids.get(row["candidateId"], NO_MATCH)
                           for row in predictions])
        report[method] = metrics(values, truth, rows)
    write_json(args.out, {"scope": "Human-translated vocabulary with project-authored exact concept crosswalk",
               "source": SOURCE, "license": "CC BY-SA 4.0", "attribution": "Liling Tan, LexMT (2024)",
               "sourceSha256": hash_file(args.source), "terms": len(rows),
               "conceptGroups": len({row["group"] for row in rows}), "methods": report})
    print(report, flush=True)


if __name__ == "__main__":
    main()
