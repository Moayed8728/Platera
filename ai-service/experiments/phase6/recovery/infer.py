"""Replay an exported pilot on one public development input."""
import argparse
import json
from pathlib import Path

from splits import hash_file


def read(path):
    return json.loads(path.read_bytes())


def match(args):
    import numpy as np
    import torch
    from matching import ASK_INDEX, NO_MATCH, Encoder, ambiguity, decide, matrix, method_scores

    config = read(args.run / "configuration.json")
    report = read(args.run / "report.json")
    if hash_file(args.data) != config["datasetSha256"]:
        raise ValueError("Dataset catalogue hash differs from training")
    catalog = read(args.data)["catalog"]
    if not 1 <= len(args.text.strip()) <= 160:
        raise ValueError("Provide a bounded public development title")
    model_path = args.run / f"{args.method}-weights.json"
    if hash_file(model_path) != report["artifactHashes"][model_path.name]:
        raise ValueError("Matching checkpoint mismatch")
    artifact = read(model_path)
    layers, hidden = [], artifact["widths"]
    widths = (len(config["mean"]), *hidden, 1)
    for index, ((before, after), parameters) in enumerate(zip(zip(widths, widths[1:]), artifact["layers"], strict=True)):
        layer = torch.nn.Linear(before, after)
        with torch.no_grad():
            layer.weight.copy_(torch.tensor(parameters["weight"]))
            layer.bias.copy_(torch.tensor(parameters["bias"]))
        layers.append(layer)
        if index < len(hidden):
            layers.append(torch.nn.ReLU())
    model = torch.nn.Sequential(*layers).eval()
    encoder = Encoder(args.run / "catalog-cache", "cpu", model_directory=args.e5)
    features = matrix([{"text": args.text}], catalog, encoder)
    scores = method_scores(args.method, {args.method: model}, features,
                           np.asarray(config["mean"], dtype=np.float32), np.asarray(config["scale"], dtype=np.float32))
    answer = int(decide(scores, np.array([ambiguity(args.text, catalog)]), *config["settings"][args.method])[0])
    outcome = "ASK" if answer == ASK_INDEX else "NO_MATCH" if answer == NO_MATCH else "MATCH"
    return {"outcome": outcome, "candidateId": catalog[answer]["id"] if answer >= 0 else None,
            "topScore": float(scores.max()), "version": model_path.stem, "activation": "WITHHELD"}


def photo(args):
    import numpy as np
    import torch
    from safetensors.torch import load_file
    from vision import CLASSES, Photos, RecoveryVision, gate_signals

    config = read(args.run / "configuration.json")
    method = config["methods"][args.method]
    model_path = args.run / f"{args.method}.safetensors"
    if hash_file(model_path) != method["weightsSha256"]:
        raise ValueError("Vision checkpoint mismatch")
    if args.method != "custom" and (
        hash_file(args.pretrained / args.method / "model.safetensors") != config["bundleWeights"][args.method]
    ):
        raise ValueError("Pretrained checkpoint mismatch")
    model = RecoveryVision(args.method, args.pretrained, config["imageSize"])
    model.load_state_dict(load_file(str(model_path)))
    model.eval()
    sample, _ = Photos(args.image.parent, [{"file": args.image.name, "target": 0}], train=False,
                       size=config["imageSize"])[0]
    with torch.inference_mode():
        logits, vectors = model(sample.unsqueeze(0))
    guess, signals = gate_signals(logits, vectors, torch.tensor(config["prototypes"][args.method]))
    settings = method["settings"][args.gate]
    accepted = np.logical_and.reduce([signals[key] >= threshold for key, threshold in settings.items()])
    return {"outcome": CLASSES[guess[0]] if accepted[0] else "UNKNOWN", "forced": CLASSES[guess[0]],
            "signals": {key: float(value[0]) for key, value in signals.items()},
            "activation": "WITHHELD"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="kind", required=True)
    names = commands.add_parser("match")
    names.add_argument("--method", choices=("linear", "ann", "dnn"), required=True)
    names.add_argument("--run", type=Path, required=True)
    names.add_argument("--data", type=Path, required=True)
    names.add_argument("--e5", type=Path, required=True)
    names.add_argument("--text", required=True)
    images = commands.add_parser("photo")
    images.add_argument("--method", choices=("custom", "mobilenetv3", "efficientnet-b0"), required=True)
    images.add_argument("--run", type=Path, required=True)
    images.add_argument("--pretrained", type=Path, required=True)
    images.add_argument("--image", type=Path, required=True)
    images.add_argument("--gate", required=True)
    args = parser.parse_args()
    print(json.dumps(match(args) if args.kind == "match" else photo(args), allow_nan=False))
