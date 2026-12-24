"""Build review-only image partitions. Output has no training manifest or OOD data."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from image_data import dhash, NEAR_DUPLICATE_BITS

SEED = "platera-mendeley-v1-proposal-20261225"
FRACTIONS = {"train": .60, "validation": .20, "test": .20}


def propose(audit_rows, secondary_hashes, seed):
    rows = sorted(audit_rows, key=lambda row: row["sha256"])
    parents = list(range(len(rows)))

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def join(first, second):
        parents[root(first)] = root(second)

    primary, pixels = {}, {}
    for index, row in enumerate(rows):
        join(index, primary.setdefault(row["similarityComponent"], index))
        join(index, pixels.setdefault(row["pixelHash"], index))
    secondary = [secondary_hashes[row["sha256"]] for row in rows]
    extra_edges = 0
    for index, value in enumerate(secondary):
        for other in range(index):
            if (value ^ secondary[other]).bit_count() <= NEAR_DUPLICATE_BITS and root(index) != root(other):
                join(index, other)
                extra_edges += 1

    components = defaultdict(list)
    for index, row in enumerate(rows):
        components[root(index)].append(row)
    by_class, quarantine = defaultdict(list), []
    for members in components.values():
        labels = {row["label"] for row in members}
        if len(labels) > 1:
            quarantine.extend(members)
            continue
        unique_pixels = {}
        for row in members:
            unique_pixels.setdefault(row["pixelHash"], row)
        by_class[labels.pop()].append(list(unique_pixels.values()))

    memberships = {split: [] for split in FRACTIONS}
    class_counts = {split: Counter() for split in FRACTIONS}
    group_counts = {split: Counter() for split in FRACTIONS}
    group_order = lambda group: hashlib.sha256(f"{seed}:{group[0]['sha256']}".encode()).hexdigest()
    for label, groups in sorted(by_class.items()):
        total = sum(map(len, groups))
        for group in sorted(groups, key=lambda group: (-len(group), group_order(group))):
            split = max(FRACTIONS, key=lambda split: (FRACTIONS[split] * total - class_counts[split][label])
                        / FRACTIONS[split])
            class_counts[split][label] += len(group)
            group_counts[split][label] += 1
            memberships[split].extend({"sha256": row["sha256"], "label": label,
                                       "provisionalGroup": group[0]["sha256"]} for row in group)
    for entries in memberships.values():
        entries.sort(key=lambda row: row["sha256"])
    summary = {"status": "REVIEW_ONLY", "trainingAuthorized": False, "seed": seed,
               "similarityComponents": len(components), "largestComponent": max(map(len, components.values())),
               "extraComponentMergesFromExistingBuilderHash": extra_edges,
               "confirmedCaptureSessions": 0, "quarantinedMixedLabelImages": len(quarantine),
               "quarantinedByClass": dict(sorted(Counter(row["label"] for row in quarantine).items())),
               "normalizedPixelDuplicatesDropped": len(rows) - len(quarantine) - sum(map(len, memberships.values())),
               "splits": {split: {"images": len(entries), "byClass": dict(class_counts[split]),
                                  "groupsByClass": dict(group_counts[split]),
                                  "sha256": hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()}
                          for split, entries in memberships.items()}}
    return summary, memberships, quarantine


def main():
    from PIL import Image

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    output = args.out.resolve()
    if output.is_relative_to(ROOT) or output.exists():
        parser.error("Choose a new output directory outside the repository")
    rows = json.loads((args.audit / "audit-rows.json").read_text(encoding="utf-8"))
    if not rows or any("error" in row for row in rows):
        parser.error("A successful complete importer audit is required")
    paths = [args.audit / f"{row['sha256']}.jpg" for row in rows]

    def inspect(path):
        if hashlib.sha256(path.read_bytes()).hexdigest() != path.stem:
            raise ValueError("Audit image bytes changed")
        with Image.open(path) as image:
            exif = image.getexif()
            captures = bool(exif.get(306) or exif.get_ifd(34665).get(36867))
        return dhash(path), captures

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(inspect, paths))
    hashes = {path.stem: value for path, (value, _) in zip(paths, results, strict=True)}
    summary, memberships, quarantine = propose(rows, hashes, SEED)
    summary["imagesWithExifDate"] = sum(has_date for _, has_date in results)
    summary["auditRowsSha256"] = hashlib.sha256((args.audit / "audit-rows.json").read_bytes()).hexdigest()
    output.mkdir(parents=True)
    for name, value in (("summary", summary), ("memberships", memberships), ("quarantine", quarantine)):
        (output / f"{name}.json").write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
