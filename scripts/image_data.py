# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#     "pillow>=11,<13",
# ]
# ///
"""Validate, de-duplicate and split a single-ingredient image manifest (EVAL-002).

Images stay outside Git; the manifest (one row per ORIGINAL image) and the frozen
splits are committed. The split unit is the capture session, so photos of one
specimen or sitting never cross splits, and near-duplicates must share a split.
Augmented images are never manifest rows: augmentation happens on the fly, train only.

    uv run --locked --script scripts/image_data.py --manifest docs/evaluation/images/v0.1 --images <dir> build
    uv run --locked --script scripts/image_data.py --manifest docs/evaluation/images/v0.1 --images <dir> check
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

CLASSES = ("broccoli", "cauliflower", "tomato", "potato", "red-onion", "garlic", "chicken-egg", "fresh-red-chili")
UNKNOWN = "unknown"
SPLITS = ("train", "validation", "test")
REQUIRED = ("imageId", "file", "sha256", "label", "captureSession", "source", "licence", "author")
ALLOWED_LICENCES = ("team-original", "CC0-1.0", "CC-BY-4.0")
NEAR_DUPLICATE_BITS = 6
FRACTIONS = {"train": 0.6, "validation": 0.2, "test": 0.2}


def file_sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dhash(path):
    """64-bit difference hash: robust to resizing and re-encoding, so it finds near-duplicates."""
    from PIL import Image
    with Image.open(path) as image:
        pixels = list(image.convert("L").resize((9, 8)).tobytes())
    bits = 0
    for row in range(8):
        for col in range(8):
            bits = (bits << 1) | (pixels[row * 9 + col] > pixels[row * 9 + col + 1])
    return bits


def hamming(first, second):
    return bin(first ^ second).count("1")


def load_manifest(directory):
    rows = []
    for line in (directory / "manifest.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def validate(rows, images):
    errors = []
    seen_ids, seen_hashes = set(), {}
    for row in rows:
        missing = [key for key in REQUIRED if not row.get(key)]
        if missing:
            errors.append(f"{row.get('imageId', '?')}: missing {', '.join(missing)}")
            continue
        if row["imageId"] in seen_ids:
            errors.append(f"Duplicate imageId {row['imageId']}")
        seen_ids.add(row["imageId"])
        if row["label"] not in CLASSES + (UNKNOWN,):
            errors.append(f"{row['imageId']}: label {row['label']} is not an agreed class or '{UNKNOWN}'")
        if row["licence"] not in ALLOWED_LICENCES:
            errors.append(f"{row['imageId']}: licence {row['licence']} is not one of {', '.join(ALLOWED_LICENCES)}")
        if row.get("derivedFrom") or row.get("augmented"):
            errors.append(f"{row['imageId']}: augmented or derived images must not be manifest rows")
        if row["sha256"] in seen_hashes:
            errors.append(f"{row['imageId']}: identical bytes to {seen_hashes[row['sha256']]}")
        seen_hashes.setdefault(row["sha256"], row["imageId"])
        path = images / row["file"]
        if not path.is_file():
            errors.append(f"{row['imageId']}: file {row['file']} not found under the image root")
        elif file_sha256(path) != row["sha256"]:
            errors.append(f"{row['imageId']}: file bytes do not match sha256")
    return errors


def order(keys, seed):
    return sorted(keys, key=lambda key: hashlib.sha256(f"{seed}:{key}".encode()).hexdigest())


def assign(rows, seed):
    """Sessions -> split. Known-class sessions balance per class toward FRACTIONS; unknown sessions
    alternate between validation (to choose the rejection threshold) and ood (final evaluation)."""
    sessions = {}
    for row in rows:
        sessions.setdefault(row["captureSession"], []).append(row)
    assignment = {}
    labels_of = {sid: {row["label"] for row in members} for sid, members in sessions.items()}
    unknown = [sid for sid, labels in labels_of.items() if labels == {UNKNOWN}]
    for index, sid in enumerate(order(unknown, seed)):
        assignment[sid] = ("validation", "ood")[index % 2]
    known = [sid for sid in sessions if sid not in assignment]
    counts = {}
    for sid in order(known, seed):
        label = sorted(labels_of[sid] - {UNKNOWN})[0]
        per_class = counts.setdefault(label, dict.fromkeys(SPLITS, 0))
        total = sum(per_class.values()) + len(sessions[sid])
        split = max(SPLITS, key=lambda name: (FRACTIONS[name] * total - per_class[name], -SPLITS.index(name)))
        assignment[sid] = split
        per_class[split] += len(sessions[sid])
    return assignment


def build(rows, seed):
    assignment = assign(rows, seed)
    result = {"seed": seed, "classes": list(CLASSES), "unit": "captureSession", "splits": {}}
    for split in SPLITS + ("ood",):
        members = sorted((row for row in rows if assignment[row["captureSession"]] == split), key=lambda r: r["imageId"])
        counts = {}
        for row in members:
            counts[row["label"]] = counts.get(row["label"], 0) + 1
        result["splits"][split] = {
            "sessions": sorted({row["captureSession"] for row in members}),
            "imageIds": [row["imageId"] for row in members], "classCounts": dict(sorted(counts.items())),
            "sha256": hashlib.sha256(json.dumps([[r["imageId"], r["sha256"], r["label"]] for r in members]).encode()).hexdigest()}
    return result


def leakage(rows, splits, images):
    """Errors for sessions or near-duplicate images that cross splits."""
    errors = []
    split_of = {iid: name for name, info in splits["splits"].items() for iid in info["imageIds"]}
    session_splits = {}
    for row in rows:
        session_splits.setdefault(row["captureSession"], set()).add(split_of.get(row["imageId"]))
    errors += [f"Session {sid} spans {sorted(map(str, found))}" for sid, found in sorted(session_splits.items()) if len(found) > 1]
    hashes = [(row["imageId"], dhash(images / row["file"])) for row in rows]
    for index, (first, first_hash) in enumerate(hashes):
        for second, second_hash in hashes[index + 1:]:
            if split_of.get(first) != split_of.get(second) and hamming(first_hash, second_hash) <= NEAR_DUPLICATE_BITS:
                errors.append(f"Near-duplicate across splits: {first} [{split_of.get(first)}] vs {second} [{split_of.get(second)}]")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", type=Path, required=True, help="directory holding manifest.jsonl")
    parser.add_argument("--images", type=Path, required=True, help="image root outside Git")
    parser.add_argument("--seed", default="platera-eval-002-images")
    parser.add_argument("command", choices=("build", "check"))
    args = parser.parse_args(argv)
    rows = load_manifest(args.manifest)
    errors = validate(rows, args.images)
    if not errors:
        splits = build(rows, args.seed)
        errors += leakage(rows, splits, args.images)
        target = args.manifest / "splits.json"
        rendered = json.dumps(splits, indent=2) + "\n"
        if args.command == "build" and not errors:
            target.write_text(rendered, encoding="utf-8", newline="\n")
        elif args.command == "check" and (not target.exists() or target.read_text(encoding="utf-8") != rendered):
            errors.append("splits.json differs from a fresh build; run build and review the diff")
        for name, info in splits["splits"].items():
            print(f"{name}: {len(info['imageIds'])} images, {len(info['sessions'])} sessions, {info['classCounts']}")
    for error in errors:
        print(f"ERROR {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
