"""Probe the CNN validation candidate with generated images that contain no vegetable (EVAL-002).

Development evidence only. Every image is generated here from a fixed seed, so no protected known-test or OOD image is
opened, and nothing is fitted or tuned. A generated probe can show that rejection fails; it cannot show that it works.
CPU only. From the repository root:

    uv run --no-project --python 3.12 --with torch==2.11.0 --with numpy==2.5.5 --with pillow==12.3.0 \
        --index https://download.pytorch.org/whl/cpu python scripts/cnn_rejection_probe.py --out <new file>.json

Add --review-gate to probe the COG-006 revision-2 gate instead, --photo-gate for revision 3, and --unfamiliar for kinds of image that gate was not
fitted on.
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


def stripes(rng):
    period, angle = rng.uniform(6, 40), rng.uniform(0, np.pi)
    y, x = np.mgrid[:SIZE, :SIZE]
    mask = np.sin((x * np.cos(angle) + y * np.sin(angle)) * 2 * np.pi / period) > 0
    return Image.fromarray(np.where(mask[..., None], colour(rng), colour(rng)).astype("uint8"))


def checkerboard(rng):
    cell = int(rng.integers(6, 33))
    y, x = np.mgrid[:SIZE, :SIZE]
    mask = (x // cell + y // cell) % 2 == 0
    return Image.fromarray(np.where(mask[..., None], colour(rng), colour(rng)).astype("uint8"))


def text_page(rng):
    image = Image.new("RGB", (SIZE, SIZE), tuple(int(value) for value in rng.integers(200, 256, 3)))
    draw = ImageDraw.Draw(image)
    ink = tuple(int(value) for value in rng.integers(0, 90, 3))
    for top in range(6, SIZE - 10, int(rng.integers(11, 18))):
        letters = "".join(chr(int(value)) for value in rng.integers(97, 123, 18))
        draw.text((6, top), letters[:9] + " " + letters[9:], fill=ink)
    return image


def cloud_texture(rng):
    """Noise with the 1/f spectrum of natural scenes, with related colour channels."""
    frequency = np.hypot(np.fft.fftfreq(SIZE)[:, None], np.fft.fftfreq(SIZE)[None, :])
    frequency[0, 0] = 1 / SIZE
    layers = []
    for _ in range(2):
        layer = np.fft.ifft2(np.fft.fft2(rng.normal(size=(SIZE, SIZE))) / frequency).real
        layers.append((layer - layer.mean()) / layer.std())
    pixels = rng.uniform(60, 200, 3) + rng.uniform(15, 50) * layers[0][..., None] + 12 * layers[1][..., None] * rng.normal(size=3)
    return Image.fromarray(np.clip(pixels, 0, 255).astype("uint8"))


def shaded_ball(rng):
    """One smooth lit object on a plain background: photo-like framing, but not a vegetable."""
    y, x = np.mgrid[:SIZE, :SIZE]
    radius, cx, cy = rng.uniform(25, 50), rng.uniform(50, 78), rng.uniform(50, 78)
    dx, dy = (x - cx) / radius, (y - cy) / radius
    inside = dx ** 2 + dy ** 2 < 1
    depth = np.sqrt(np.clip(1 - dx ** 2 - dy ** 2, 0, 1))
    light = np.clip(0.25 + 0.75 * (0.5 * -dx + 0.5 * -dy + 0.7 * depth), 0.1, 1)
    pixels = np.where(inside[..., None], light[..., None] * np.array(colour(rng)), np.array(colour(rng), dtype=float))
    pixels = pixels + rng.normal(0, 3, pixels.shape)
    return Image.fromarray(np.clip(pixels, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.8))


KINDS = {"flat colour": flat, "flat grey": grey, "two-colour gradient": gradient, "pixel noise": noise,
         "blurred noise": blurred_noise, "random rectangles": shapes}
# Fixed before revision 2 was probed. Its gate was fitted on noise, ramps, ellipses, repeating waves and plain surfaces.
UNFAMILIAR = {"stripes": stripes, "checkerboard": checkerboard, "page of text": text_page,
              "cloud texture": cloud_texture, "shaded ball": shaded_ball}


def probe(model, seed=SEED, kinds=None):
    results = {}
    for index, (kind, make) in enumerate((kinds or KINDS).items()):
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
    parser.add_argument("--review-gate", action="store_true", help="probe the COG-006 revision-2 candidate")
    parser.add_argument("--photo-gate", action="store_true", help="probe the COG-006 revision-3 candidate")
    parser.add_argument("--unfamiliar", action="store_true", help="use kinds of image the revision-2 gate was not fitted on")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Refusing to overwrite evidence")
    torch.set_num_threads(2)
    if args.photo_gate:
        from ood_gate_v3_review import load_photo_calibrated_gate
        model = load_photo_calibrated_gate(ROOT / "ai-service" / "models" / "cnn-ood-gate-v3")
        rule = {"modelVersion": model.parameters["version"], "gateThreshold": model.parameters["threshold"],
                "confidenceFloor": model.parameters["confidenceFloor"]}
    elif args.review_gate:
        from ood_gate_review import load_review_gate
        model = load_review_gate(ROOT / "docs" / "evaluation" / "images" / "cnn-mendeley-known-v1", args.model)
        rule = {"modelVersion": model.parameters["version"], "gateThreshold": model.parameters["threshold"],
                "confidenceFloor": model.parameters["confidenceFloor"]}
    else:
        model = CameraClassifier.load(args.model, "cpu", validation_candidate=True)
        rule = {"modelVersion": model.version, "threshold": model.threshold}
    kinds = probe(model, args.seed, UNFAMILIAR if args.unfamiliar else KINDS)
    pending = CameraClassifier.load(args.model, "cpu")
    payload = io.BytesIO()
    flat(np.random.default_rng(SEED)).save(payload, "PNG")
    report = {
        "protocol": "eval-002-cnn-generated-rejection-probe-v1",
        "status": "DEVELOPMENT_PROBE_NOT_OOD_EVALUATION",
        "seed": args.seed, **rule,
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
