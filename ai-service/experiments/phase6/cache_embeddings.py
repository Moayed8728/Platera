"""Encode the new public development corpus locally; never use an inference API."""
import argparse
import hashlib
import json
from pathlib import Path

from data import validate, write
from encoder import Encoder


def description(item):
    return item["name"] + "; ingredient aliases: " + "; ".join(item["aliases"])


def main():
    import numpy as np
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    raw = args.data.read_bytes()
    dataset = json.loads(raw)
    validate(dataset)
    args.out.mkdir(parents=True, exist_ok=False)
    write(args.out / "start.json", {"datasetSha256": hashlib.sha256(raw).hexdigest(), "scope": "Development only; no protected inputs"})
    model = Encoder(args.cache)
    mentions = model.encode([row["text"] for row in dataset["rows"]])
    candidates = model.encode([description(item) for item in dataset["catalog"]])
    np.savez_compressed(args.out / "embeddings.npz", mentions=mentions, candidates=candidates)
    write(args.out / "manifest.json", {"datasetSha256": hashlib.sha256(raw).hexdigest(),
          "embeddingsSha256": hashlib.sha256((args.out / "embeddings.npz").read_bytes()).hexdigest(),
          "encoderSourceSha256": hashlib.sha256(Path(__file__).with_name("encoder.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
          "encoder": model.provenance(), "mentions": len(mentions), "candidates": len(candidates),
          "productionActivation": "WITHHELD", "activationReason": "Fresh independent acceptance and academic permission pending"})
    print(json.dumps({"mentionsEncoded": len(mentions), "canonicalCandidates": len(candidates), "device": model.device}))


if __name__ == "__main__":
    main()
