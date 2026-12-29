"""Score frozen matching references on the new public regional pilot."""
import argparse
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

from infer import load_matcher, read
from matching import ASK, ASK_INDEX, NO_MATCH, metrics
from splits import hash_file, write_json


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--previous-data", type=Path, required=True)
    p.add_argument("--previous-run", type=Path, required=True)
    p.add_argument("--e5", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    torch.set_num_threads(4)
    dataset = read(args.data)
    rows = [row for row in dataset["rows"] if row["split"] == "benchmark"]
    ids = {row["id"]: index for index, row in enumerate(dataset["catalog"])}
    expected = np.array([ASK_INDEX if row["label"] == ASK else ids.get(row["label"], NO_MATCH) for row in rows])
    report = {}
    for method in ("ann", "dnn"):
        match = load_matcher(SimpleNamespace(run=args.previous_run, data=args.previous_data, e5=args.e5, method=method))
        results = [match(row["text"]) for row in rows]
        predicted = np.array([ASK_INDEX if result["outcome"] == "ASK" else ids.get(result["candidateId"], NO_MATCH)
                              for result in results])
        report[method] = metrics(predicted, expected, rows)
        print(method, report[method], flush=True)
    write_json(args.out, {"scope": "Frozen preceding recovery heads; new public regional pilot only",
                          "dataSha256": hash_file(args.data), "methods": report})
