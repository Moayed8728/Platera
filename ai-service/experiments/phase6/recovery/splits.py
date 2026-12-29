"""Development partitioning and immutable per-run receipts."""
import hashlib
import json
from collections import Counter
from pathlib import Path

SPLITS = ("train", "select", "calibrate", "benchmark")


def group_split(group):
    number = int(hashlib.sha256(("PLATERA-recovery-v1:" + group).encode()).hexdigest()[:8], 16) % 100
    return SPLITS[0 if number < 55 else 1 if number < 70 else 2 if number < 85 else 3]


def validate(rows):
    groups, identities = {}, set()
    for row in rows:
        split = row["split"]
        if split not in SPLITS or not row["group"] or groups.setdefault(row["group"], split) != split:
            raise ValueError("Group crosses development partitions")
        if row["identity"] in identities:
            raise ValueError("Duplicate normalized text or perceptual image identity")
        identities.add(row["identity"])
    return {split: len([row for row in rows if row["split"] == split]) for split in SPLITS}


def counts(rows, field):
    return {split: dict(Counter(row[field] for row in rows if row["split"] == split)) for split in SPLITS}


def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")


def hash_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
