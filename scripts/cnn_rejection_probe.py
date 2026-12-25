"""Probe the CNN validation candidate with generated images that contain no vegetable (EVAL-002).

Development evidence only. Every image is generated here from a fixed seed, so no protected known-test or OOD image is
opened, and nothing is fitted or tuned. A generated probe can show that rejection fails; it cannot show that it works.
CPU only. From the repository root:

    uv run --no-project --python 3.12 --with torch==2.11.0 --with numpy==2.5.5 --with pillow==12.3.0 \
        --index https://download.pytorch.org/whl/cpu python scripts/cnn_rejection_probe.py --out <new file>.json
"""
import argparse
import hashlib
import io
import json
import platform
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "ai-service" / "models" / "cnn-mendeley-known-v1"
sys.path.insert(0, str(ROOT / "ai-service" / "training"))
from cnn import CameraClassifier  # noqa: E402

SEED = 20261225
PER_KIND = 100
SIZE = 128


def colour(rng):
    return tuple(int(value) for value in rng.integers(0, 256, 3))


def flat(rng):
    return Image.new("RGB", (SIZE, SIZE), colour(rng))


def grey(rng):
    return Image.new("RGB", (SIZE, SIZE), (int(rng.integers(0, 256)),) * 3)


def gradient(rng):
    first, last = (np.array(colour(rng), dtype=float) for _ in range(2))
    ramp = np.linspace(0, 1, SIZE)[None, :, None]
    return Image.fromarray(np.broadcast_to(first + (last - first) * ramp, (SIZE, SIZE, 3)).astype("uint8"))


def noise(rng):
    return Image.fromarray(rng.integers(0, 256, (SIZE, SIZE, 3), dtype="uint8"))


def blurred_noise(rng):
    return noise(rng).filter(ImageFilter.GaussianBlur(6))


def shapes(rng):
    image = flat(rng)
    draw = ImageDraw.Draw(image)
    for _ in range(4):
        x, y, width, height = (int(value) for value in rng.integers(8, 72, 4))
        draw.rectangle((x, y, x + width, y + height), fill=colour(rng))
    return image


KINDS = {"flat colour": flat, "flat grey": grey, "two-colour gradient": gradient, "pixel noise": noise,
         "blurred noise": blurred_noise, "random rectangles": shapes}


def probe(model, seed=SEED):
    results = {}
    for index, (kind, make) in enumerate(KINDS.items()):
        rng = np.random.default_rng([seed, index])
        labels, confidences, digest = Counter(), [], hashlib.sha256()
        for _ in range(PER_KIND):
            image = make(rng)
            digest.update(image.tobytes())
            payload = io.BytesIO()
            image.save(payload, "PNG")
            answer = model.predict(payload.getvalue())
            confidences.append(answer.confidence)
            if answer.label is not None:
                labels[answer.label] += 1
        results[kind] = {"images": PER_KIND, "accepted": sum(labels.values()), "acceptedAs": dict(labels.most_common()),
                         "medianConfidence": float(np.median(confidences)), "pixelsSha256": digest.hexdigest()}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model", type=Path, default=MODEL, help="folder of a revised candidate")
    parser.add_argument("--seed", type=int, default=SEED, help="a new seed gives images the developer has not seen")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Refusing to overwrite evidence")
    torch.set_num_threads(2)
    model = CameraClassifier.load(args.model, "cpu", validation_candidate=True)
    kinds = probe(model, args.seed)
    pending = CameraClassifier.load(args.model, "cpu")
    payload = io.BytesIO()
    flat(np.random.default_rng(SEED)).save(payload, "PNG")
    report = {
        "protocol": "eval-002-cnn-generated-rejection-probe-v1",
        "status": "DEVELOPMENT_PROBE_NOT_OOD_EVALUATION",
        "seed": args.seed, "modelVersion": model.version, "threshold": model.threshold,
        "checkpointSha256": hashlib.sha256((args.model / "cnn.pt").read_bytes()).hexdigest(),
        "protectedTestScored": False, "protectedOodScored": False, "usedForTuning": False,
        "images": sum(row["images"] for row in kinds.values()),
        "accepted": sum(row["accepted"] for row in kinds.values()),
        "kinds": kinds,
        "defaultManifestStillAbstains": pending.predict(payload.getvalue()).label is None,
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
                        "torch": torch.__version__, "numpy": np.__version__},
    }
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
