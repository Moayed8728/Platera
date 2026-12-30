"""Build a local, grouped multiclass development corpus. No protected test roots."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path
import random
import re
import warnings

import numpy as np
from PIL import Image, ImageOps


SIZE = 168
SPLITS = ("train", "validation", "calibration")
SOURCES = {
    "mendeley": ("Vegetable Recognition Dataset/Vegetable Recognition Dataset/Dataset",
                 ("Train data", "Test data")),
    "final_dataset": ("final_dataset/final_dataset", ("train", "val")),
    "archive50": ("archive (2)", ("train", "validation")),
}
SUPPORTED = ("carrot", "eggplant", "garlic", "ginger", "potato", "tomato")
ALIASES = {
    "brinjal": "eggplant", "chilli": "chilli-pepper", "chilli-peper": "chilli-pepper",
    "raddish": "radish", "jalepeno": "jalapeno", "dragonfruit": "dragon-fruit",
    "sweetcorn": "sweet-corn", "sweetpotato": "sweet-potato", "soy-beans": "soybean",
}
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
VIDEO_FRAME = re.compile(r"(\d{8}_\d{6})(?:_frame_\d+)?", re.I)
AUGMENTED = re.compile(r"(.+?)[_-](?:aug(?:mented)?|flip|rot(?:ate)?|copy)[_-]?\d*.*", re.I)
HISTORICAL_TEST_SHA = "ebef3690071647b8b63c039e7c4d20b57c65ef4ef6579b14616015952ecd5863"


def label(name):
    token = re.sub(r"[^a-z0-9]+", "-", name.strip().casefold()).strip("-")
    if not token:
        raise ValueError(f"Unusable label {name!r}")
    return ALIASES.get(token, token)


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def hash_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, data):
    part = path.with_suffix(path.suffix + ".part")
    part.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    part.replace(path)


def read_json(path):
    return json.loads(path.read_bytes())


def checked_path(path, root):
    if path.is_symlink() or path.resolve() != path.absolute() or not path.is_relative_to(root):
        raise ValueError(f"Unexpected link or path outside an allowed root: {path}")
    return path


def source_inventory(root):
    for source, (location, partitions) in SOURCES.items():
        folder = root / location
        for partition in partitions:
            split = checked_path(folder / partition, root)
            for category in sorted(split.iterdir()):
                if category.is_symlink():
                    raise ValueError(f"Unexpected link: {category}")
                if not category.is_dir():
                    continue
                for file in sorted(category.iterdir()):
                    if file.suffix.casefold() in EXTENSIONS and file.is_file():
                        yield checked_path(file, root), {
                            "source": source, "originalPartition": partition,
                            "originalLabel": category.name, "label": label(category.name),
                            "file": file.relative_to(root).as_posix(),
                        }


def difference_hash(image):
    samples = np.asarray(image.convert("L").resize((9, 8), Image.Resampling.LANCZOS))
    return sum(int(bit) << i for i, bit in enumerate((samples[:, :-1] > samples[:, 1:]).flat))


def fingerprint(rgb):
    return {
        "pixel": hash_bytes(f"{rgb.size}:".encode() + rgb.tobytes()),
        "dhash": difference_hash(rgb),
        "mirror": difference_hash(ImageOps.mirror(rgb)),
        "colour": tuple(int(a) for a in rgb.resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))),
    }


def model_pixels(rgb):
    return np.asarray(ImageOps.pad(rgb, (SIZE, SIZE), Image.Resampling.LANCZOS, color=(124, 116, 104)))


def decode(data):
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(data)) as image:
            if getattr(image, "n_frames", 1) != 1:
                raise ValueError("Multiframe input is unsuitable for single-photo classification")
            return ImageOps.exif_transpose(image).convert("RGB")


def capture_key(path, source):
    frame = VIDEO_FRAME.fullmatch(path.stem)
    if frame and source == "final_dataset":
        return f"{source}:capture:{frame[1]}"
    augmented = AUGMENTED.fullmatch(path.stem)
    if augmented:
        return f"{source}:named:{path.parent.name.casefold()}:{augmented[1].casefold()}"
    return None


class Groups:
    def __init__(self, number):
        self.parents = list(range(number))
        self.sizes = [1] * number

    def find(self, index):
        while index != self.parents[index]:
            self.parents[index] = self.parents[self.parents[index]]
            index = self.parents[index]
        return index

    def join(self, first, second):
        a, b = self.find(first), self.find(second)
        if a != b:
            if self.sizes[a] < self.sizes[b]:
                a, b = b, a
            self.parents[b] = a
            self.sizes[a] += self.sizes[b]


class HashIndex:
    """Four disjoint 16-bit blocks give complete lookup for distance <= 3."""

    def __init__(self):
        self.buckets = defaultdict(dict)

    def add(self, value, index):
        for part in range(4):
            bucket = self.buckets[part, (value >> (part * 16)) & 65535]
            bucket.setdefault(value, []).append(index)

    def matches(self, value):
        closest = set()
        for part in range(4):
            bucket = self.buckets.get((part, (value >> (part * 16)) & 65535), {})
            for candidate, indices in bucket.items():
                if (value ^ candidate).bit_count() <= 3:
                    closest.update(indices)
        return closest


def historical_guard(membership_path, audit_path, quarantine_path):
    test = read_json(membership_path)["test"]
    if len(test) != 1189 or hash_bytes(json.dumps(test, sort_keys=True).encode()) != HISTORICAL_TEST_SHA:
        raise ValueError("Historical test exclusion metadata does not match its approved digest")
    blocked = {r["sha256"] for r in test} | {r["sha256"] for r in read_json(quarantine_path)}
    metadata = [r for r in read_json(audit_path) if r["sha256"] in blocked]
    if len(metadata) != len(blocked):
        raise ValueError("Historical fingerprint metadata incomplete")
    names = {(label(r["label"]), r["sourceFilename"].casefold()) for r in metadata}
    pixels = {r["pixelHash"] for r in metadata}
    hashes = HashIndex()
    for i, row in enumerate(metadata):
        hashes.add(row["dhash"], i)
    return blocked, names, pixels, hashes


def assign_groups(grouped, rows, seed):
    """Stratify by label and source, keeping each related group indivisible."""
    rng = random.Random(seed)
    strata = defaultdict(list)
    for group, indices in grouped.items():
        key = rows[indices[0]]["label"], tuple(sorted({rows[i]["source"] for i in indices}))
        strata[key].append((group, indices))
    assignments = {}
    for groups in strata.values():
        rng.shuffle(groups)
        groups.sort(key=lambda item: len(item[1]), reverse=True)
        samples = sum(len(indices) for _, indices in groups)
        target = [samples * .875, samples * .0625, samples * .0625]
        counts = [0, 0, 0]
        for group, indices in groups:
            size = len(indices)
            part = max(range(3), key=lambda i: (target[i] - counts[i]) / (target[i] + size))
            assignments[group] = SPLITS[part]
            counts[part] += size
    by_label = defaultdict(list)
    for group, indices in grouped.items():
        by_label[rows[indices[0]]["label"]].append(group)
    for groups in by_label.values():
        for part in SPLITS[1:]:
            if len(groups) >= 3 and not any(assignments[g] == part for g in groups):
                training = [g for g in groups if assignments[g] == "train"]
                if len(training) > 1:
                    assignments[min(training, key=lambda g: (len(grouped[g]), g))] = part
    return assignments


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datasets", type=Path, required=True)
    parser.add_argument("--historical-memberships", type=Path, required=True)
    parser.add_argument("--historical-audit", type=Path, required=True)
    parser.add_argument("--historical-quarantine", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument("--seed", type=int, default=260630)
    args = parser.parse_args()
    root, out = args.datasets.resolve(strict=True), args.out.resolve()
    if out.is_relative_to(root) or root.is_relative_to(out):
        parser.error("Keep build artifacts separate from the original development data")
    out.mkdir(parents=True, exist_ok=False)
    blocked, names, old_pixels, old_hashes = historical_guard(
        args.historical_memberships, args.historical_audit, args.historical_quarantine)
    inventory = list(source_inventory(root))
    if not inventory:
        raise ValueError("No authorized development images found")
    pixels = np.lib.format.open_memmap(out / "images.npy", mode="w+", dtype=np.uint8,
                                      shape=(len(inventory), SIZE, SIZE, 3))
    print(f"Discovered {len(inventory):,} development paths across {len(SOURCES)} sources", flush=True)

    def inspect(item):
        path, row = item
        if row["source"] == "mendeley" and (row["label"], path.name.casefold()) in names:
            return row | {"excluded": "historical-filename-guard"}, None
        try:
            data = path.read_bytes()
            digest = hash_bytes(data)
            if digest in blocked:
                return row | {"excluded": "historical-content-guard"}, None
            rgb = decode(data)
            facts = fingerprint(rgb)
        except (OSError, ValueError, Image.DecompressionBombWarning, Image.DecompressionBombError):
            return row | {"excluded": "unreadable"}, None
        if (facts["pixel"] in old_pixels or old_hashes.matches(facts["dhash"])
                or old_hashes.matches(facts["mirror"])):
            return row | {"excluded": "historical-similarity-guard"}, None
        relative_capture = capture_key(path, row["source"])
        original_key = f"{row['source']}:named:{path.parent.name.casefold()}:{path.stem.casefold()}"
        return row | facts | {
            "sha256": digest, "width": rgb.width, "height": rgb.height,
            "capture": relative_capture, "originalKey": original_key,
        }, model_pixels(rgb)

    rows = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        # Bound decoded images waiting behind a large or slow file.
        for start in range(0, len(inventory), 512):
            for row, image in pool.map(inspect, inventory[start:start + 512]):
                if image is not None:
                    pixels[len(rows)] = image
                rows.append(row)
            if start % 8192 == 0:
                print(f"Fingerprinted {len(rows):,}/{len(inventory):,}", flush=True)
    pixels.flush()
    del pixels
    print("Grouping exact, perceptual and capture-related images", flush=True)
    groups = Groups(len(rows))
    exact, rgb_matches, captures, index = {}, {}, {}, HashIndex()
    links = Counter()
    augmentation_keys = {r["capture"] for r in rows if ":named:" in (r.get("capture") or "")}
    for i, row in enumerate(rows):
        if "excluded" in row:
            continue
        for key, table, value in (("exact", exact, row["sha256"]), ("pixel", rgb_matches, row["pixel"]),
                                  ("capture", captures, row["capture"] or (
                                      row["originalKey"] if row["originalKey"] in augmentation_keys else None))):
            if value is not None:
                existing = table.setdefault(value, i)
                if existing != i:
                    groups.join(i, existing)
                    links[key] += 1
        for j in index.matches(row["dhash"]) | index.matches(row["mirror"]):
            if groups.find(i) == groups.find(j):
                continue
            if max(abs(a - b) for a, b in zip(row["colour"], rows[j]["colour"])) <= 18:
                groups.join(i, j)
                links["perceptual"] += 1
        index.add(row["dhash"], i)

    grouped = defaultdict(list)
    for i, row in enumerate(rows):
        if "excluded" not in row:
            grouped[groups.find(i)].append(i)
    retained, manifest, conflicts = {}, [], Counter()
    for group, indices in grouped.items():
        labels = {rows[i]["label"] for i in indices}
        if len(labels) != 1:
            conflicts["|".join(sorted(labels))] += len(indices)
            for i in indices:
                rows[i]["excluded"] = "conflicting-group"
            continue
        # Keep all distinct views inside their group, but collapse identical pixel content.
        preferred = sorted(indices, key=lambda i: (-(rows[i]["width"] * rows[i]["height"]), i))
        used_pixels = set()
        for i in preferred:
            digest = rows[i]["pixel"]
            if digest in used_pixels:
                rows[i]["excluded"] = "identical-copy"
            else:
                retained.setdefault(group, []).append(i)
                used_pixels.add(digest)

    assignments = assign_groups(retained, rows, args.seed)
    for group, indices in retained.items():
        group_id = min(rows[i]["sha256"] for i in grouped[group])
        origins = sorted({rows[i]["source"] for i in grouped[group]})
        for i in indices:
            row = rows[i]
            manifest.append(row | {"index": i, "group": group_id, "groupSources": origins,
                                   "split": assignments[group]})
    classes = sorted({r["label"] for r in manifest})
    if {r["label"] for r in manifest if r["split"] == "train"} != set(classes):
        raise ValueError("Training lost at least one available class")
    write_json(out / "manifest.json", {"schema": 1, "imageSize": SIZE, "classes": classes,
                                       "supported": list(SUPPORTED), "seed": args.seed, "rows": manifest})
    counts = defaultdict(Counter)
    for row in manifest:
        counts[row["label"]][f'{row["source"]}/{row["split"]}'] += 1
    raw_counts = defaultdict(Counter)
    exclusions = defaultdict(Counter)
    for row in rows:
        raw_counts[row["label"]][row["source"]] += 1
        if "excluded" in row:
            exclusions[row["source"]][row["excluded"]] += 1
    report = {
        "rawCounts": raw_counts, "partitionCounts": counts, "exclusions": exclusions, "groupLinks": links,
        "groups": len(retained), "biggestGroup": max(map(len, retained.values())), "conflicts": conflicts,
        "classes": classes, "countBySplit": Counter(r["split"] for r in manifest),
        "manifestSha256": hash_file(out / "manifest.json"),
        "pixelsSha256": hash_file(out / "images.npy"),
        "historicalTestImagesOpened": 0, "protectedTestDirectoriesEnumerated": 0,
    }
    write_json(out / "audit.json", report)
    write_json(out / "quarantine.json", [r for r in rows if "excluded" in r])
    print(json.dumps({k: report[k] for k in ("classes", "exclusions", "groupLinks", "countBySplit")}), flush=True)


if __name__ == "__main__":
    main()
