"""Replay an exported pilot on one public development input."""
import argparse
import json
from pathlib import Path

from splits import hash_file


def read(path):
    return json.loads(path.read_bytes())


def load_matcher(args):
    import numpy as np
    import torch
    from matching import ASK_INDEX, NO_MATCH, Encoder, ambiguity, decide, matrix, method_scores

    config_path = args.run / "configuration.json"
    report = read(args.run / "report.json")
    if hash_file(config_path) != report["artifactHashes"][config_path.name]:
        raise ValueError("Matching configuration mismatch")
    config = read(config_path)
    if hash_file(args.data) != config["datasetSha256"]:
        raise ValueError("Dataset catalogue hash differs from training")
    catalog = read(args.data)["catalog"]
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
    prototypes = None
    if config.get("trainOnlyPrototypes"):
        prototype_path = args.run / "prototypes.json"
        if hash_file(prototype_path) != report["artifactHashes"][prototype_path.name]:
            raise ValueError("Matching prototype mismatch")
        prototypes = read(prototype_path)
    mean = np.asarray(config["mean"], dtype=np.float32)
    scale = np.asarray(config["scale"], dtype=np.float32)
    version = f"{args.method}-{hash_file(model_path)[:12]}"

    def predict(text):
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 160 or len(text) > 160:
            raise ValueError("Provide a title of 1 to 160 characters")
        features = matrix([{"text": text}], catalog, encoder, prototypes)
        scores = method_scores(args.method, {args.method: model}, features, mean, scale)
        answer = int(decide(scores, np.array([ambiguity(text, catalog)]), *config["settings"][args.method])[0])
        outcome = "ASK" if answer == ASK_INDEX else "NO_MATCH" if answer == NO_MATCH else "MATCH"
        return {"outcome": outcome, "candidateId": catalog[answer]["id"] if answer >= 0 else None,
                "topScore": float(scores.max()), "version": version, "activation": "WITHHELD"}
    return predict


def load_vision(args):
    from io import BytesIO
    from PIL import Image, ImageOps
    import numpy as np
    import torch
    from safetensors.torch import load_file
    from vision import CLASSES, Photos, RecoveryVision, gate_signals

    config_path = args.run / "configuration.json"
    report = read(args.run / "report.json")
    if hash_file(config_path) != report["configurationSha256"]:
        raise ValueError("Vision configuration mismatch")
    config = read(config_path)
    method = config["methods"][args.method]
    model_path = args.run / f"{args.method}.safetensors"
    if hash_file(model_path) != method["weightsSha256"]:
        raise ValueError("Vision checkpoint mismatch")
    if config.get("architecture") == "dinov2-small":
        from vision_cross import DinoVision
        # The export already includes the complete backbone.
        model = DinoVision()
    else:
        if args.method != "custom" and (
            hash_file(args.pretrained / args.method / "model.safetensors") != config["bundleWeights"][args.method]
        ):
            raise ValueError("Pretrained checkpoint mismatch")
        model = RecoveryVision(args.method, args.pretrained, config["imageSize"])
    model.load_state_dict(load_file(str(model_path)))
    model.eval()
    settings = method["settings"][args.gate]
    prototypes = torch.tensor(config["prototypes"][args.method])
    transform = Photos(None, [], train=False, size=config["imageSize"]).transform
    version = f"{args.method}-{hash_file(model_path)[:12]}-{args.gate}"

    def predict(payload):
        if not isinstance(payload, bytes) or not 1 <= len(payload) <= 5 * 1024 * 1024:
            raise ValueError("Provide a JPEG or PNG under 5 MiB")
        with Image.open(BytesIO(payload)) as image:
            if image.format not in {"JPEG", "PNG"} or image.width * image.height > 16_000_000:
                raise ValueError("Provide a JPEG or PNG of at most 16 megapixels")
            sample = transform(ImageOps.exif_transpose(image).convert("RGB"))
        with torch.inference_mode():
            logits, vectors = model(sample.unsqueeze(0))
        guess, signals = gate_signals(logits, vectors, prototypes)
        accepted = np.logical_and.reduce([signals[key] >= threshold for key, threshold in settings.items()])
        return {"outcome": CLASSES[guess[0]] if accepted[0] else "UNKNOWN", "forced": CLASSES[guess[0]],
                "signals": {key: float(value[0]) for key, value in signals.items()},
                "thresholds": settings, "version": version, "activation": "WITHHELD"}
    return predict


def match(args):
    return load_matcher(args)(args.text)


def photo(args):
    return load_vision(args)(args.image.read_bytes())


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
    images.add_argument("--method", choices=("custom", "mobilenetv3", "efficientnet-b0", "dino-frozen", "dino-adapted"),
                        required=True)
    images.add_argument("--run", type=Path, required=True)
    images.add_argument("--pretrained", type=Path, required=True)
    images.add_argument("--image", type=Path, required=True)
    images.add_argument("--gate", required=True)
    args = parser.parse_args()
    print(json.dumps(match(args) if args.kind == "match" else photo(args), allow_nan=False))
