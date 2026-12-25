"""Verify the approved six-class development partition, with sealed test image bytes."""

from collections import Counter
import hashlib
import json
import re


CLASSES = ("brinjal", "carrot", "garlic", "ginger", "potato", "tomato")
APPROVED_SPLITS = {
    "train": (3559, "4aa0d0b080018df04c239a3e502168e1a277ac8d7ce9332883f56631113e054a"),
    "validation": (1190, "9a29b03ae1c29a173099185d10b1cce2a898baeddcffb8497bf07997c83cd404"),
    "test": (1189, "ebef3690071647b8b63c039e7c4d20b57c65ef4ef6579b14616015952ecd5863"),
}
APPROVAL = "Moayed confirmed Garrah's class mapping and Elnamla's split approval for review revision 481b45a"


def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(directory, images):
    membership = json.loads((directory / "memberships.json").read_text(encoding="utf-8"))
    quarantined = json.loads((directory / "quarantine.json").read_text(encoding="utf-8"))
    quarantine_ids = {row["sha256"] for row in quarantined}
    if len(quarantined) != len(quarantine_ids) or len(quarantine_ids) != 245 or set(membership) != set(APPROVED_SPLITS):
        raise ValueError("Reviewed partition or quarantine counts changed")
    root = images.resolve()
    seen, group_splits, grouped, partitions = set(), {}, {}, {}
    for split, (count, expected_hash) in APPROVED_SPLITS.items():
        entries = membership[split]
        digest = hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()
        if len(entries) != count or digest != expected_hash:
            raise ValueError(f"{split} differs from the approved membership")
        if {row["label"] for row in entries} != set(CLASSES):
            raise ValueError(f"{split} class coverage changed")
        partitions[split] = {"sha256": digest, "classCounts": dict(Counter(row["label"] for row in entries))}
        grouped[split] = []
        for row in entries:
            image_id = row["sha256"]
            if (not re.fullmatch(r"[0-9a-f]{64}", image_id) or image_id in seen or image_id in quarantine_ids
                    or group_splits.setdefault(row["provisionalGroup"], split) != split):
                raise ValueError("Duplicate, quarantined or cross-partition image")
            seen.add(image_id)
            if split == "test":
                continue
            filename = f"{image_id}.jpg"
            path = (root / filename).resolve()
            if not path.is_relative_to(root) or path.stat().st_size > 5 * 1024 * 1024 or file_sha(path) != image_id:
                raise ValueError(f"{split} image does not match its approved checksum")
            grouped[split].append({"file": filename, "label": row["label"], "imageId": image_id})
    return grouped, {"splits": partitions, "approval": APPROVAL, "captureSessionsVerified": False}, CLASSES
