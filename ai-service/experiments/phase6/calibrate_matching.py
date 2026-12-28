"""Conservative development calibration of EXISTING heads; never train or test.

Original accuracy-selected artifacts are preserved. This publishes separately
named candidates with a 2% development unsupported-acceptance budget. The draft
independent 5% criterion remains unchanged and unapproved.
"""
import argparse
import hashlib
import json
from pathlib import Path

from data import write
from candidates import head_scores


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    import numpy as np
    from threadpoolctl import threadpool_limits
    from train_matching import feature_matrix, metrics
    root = Path(__file__).resolve().parents[3]
    dataset = json.loads((root / "docs/evaluation/phase6/matching-development-v1/dataset.json").read_text())
    metadata = json.loads((root / "artifacts/phase6/matching-embeddings-v1c/manifest.json").read_text())
    assert hashlib.sha256((root / "docs/evaluation/phase6/matching-development-v1/dataset.json").read_bytes()).hexdigest() == metadata["datasetSha256"]
    assert hashlib.sha256((root / "artifacts/phase6/matching-embeddings-v1c/embeddings.npz").read_bytes()).hexdigest() == metadata["embeddingsSha256"]
    embedding = np.load(root / "artifacts/phase6/matching-embeddings-v1c/embeddings.npz", allow_pickle=False)
    rows = dataset["rows"]
    ids = [i for i, r in enumerate(rows) if r["split"] == "validation"]
    catalog = dataset["catalog"]
    labels = {r["id"]: i for i, r in enumerate(catalog)}
    validation = [rows[i] for i in ids]
    truth = np.array([labels.get(r["label"], -1) for r in validation])
    x, _, _ = feature_matrix(validation, catalog, embedding["mentions"][ids], embedding["candidates"])
    report = {"scope": "Same synthetic DEVELOPMENT validation selects conservative settings; not fresh independent evidence",
              "productionActivation": "WITHHELD", "unsupportedCalibrationCap": .02, "methods": {}}
    for name in ("ann-20261229", "dnn-20261228"):
        source = root / "artifacts/phase6/matching-run-v1" / (name + ".json")
        head = json.loads(source.read_text())
        with threadpool_limits(limits=4):
            scores = head_scores(head, x.reshape(-1, x.shape[-1])).reshape(len(ids), len(catalog))
        order = np.argsort(-scores, axis=1, kind="stable")
        top = scores[np.arange(len(ids)), order[:, 0]]
        gaps = top - scores[np.arange(len(ids)), order[:, 1]]
        thresholds = sorted(set([0.0, 1.0, *top.tolist(), *np.nextafter(top, np.inf).tolist()]))
        choices = []
        for threshold in thresholds:
            if threshold > 1:
                continue
            for margin in (0, .025, .05, .1, .2, .3, .5):
                found = np.where((top >= threshold) & (gaps >= margin), order[:, 0], -1)
                false = int(((truth < 0) & (found >= 0)).sum())
                if false <= int((truth < 0).sum() * .02):
                    choices.append((int((found == truth).sum()), -false, threshold, margin))
        if not choices:
            raise ValueError("No safe calibration setting on development data")
        _, _, threshold, margin = max(choices)
        version = name + "-risk2-v1"
        head.update(modelVersion=version, threshold=threshold, minimumMargin=margin)
        write(args.out / (version + ".json"), head)
        report["methods"][version] = metrics(scores, truth, threshold, margin, validation) | {
            "sourceHeadSha256": hashlib.sha256(source.read_bytes()).hexdigest(), "weightsChanged": False}
        print(version, json.dumps({k: report["methods"][version][k] for k in ("namesCorrect", "unknownAccepted", "unknownTotal", "knownCorrect", "knownTotal", "threshold", "margin")}))
    write(args.out / "report.json", report)
    write(args.out / "manifest.json", {"productionActivation": "WITHHELD", "files": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(args.out.iterdir())}})


if __name__ == "__main__":
    main()
