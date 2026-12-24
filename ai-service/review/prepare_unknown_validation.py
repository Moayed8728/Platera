"""Prepare a review-only unknown pool from locally held CC BY V1 onion/chilli originals."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys

from PIL import Image, ImageOps

from acquire_cnn_candidate import APPROVED_INVENTORY, get
from audit_cnn_metadata import SOURCE, summarize

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from image_data import dhash


def fingerprint(path):
    with Image.open(path) as image:
        if image.format != "JPEG" or image.width * image.height > 16_000_000:
            raise ValueError("Unexpected source image format or extent")
        rgb = ImageOps.exif_transpose(image).convert("RGB")
        pixels = rgb.convert("L").resize((9, 8), Image.Resampling.LANCZOS).tobytes()
        bits = sum((pixels[y * 9 + x] > pixels[y * 9 + x + 1]) << (y * 8 + x)
                   for y in range(8) for x in range(8))
        exact = hashlib.sha256(f"{rgb.size}:".encode() + rgb.tobytes()).hexdigest()
    return bits, dhash(path), exact


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "known-audit", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    if out.is_relative_to(ROOT) or out.exists():
        parser.error("Choose a new local output folder outside Git")
    dataset = json.loads(get(SOURCE, 30_000_000))
    folders = json.loads(get(SOURCE + "/folders/1", 100_000))
    audit = summarize(dataset, folders)
    if audit["licence"] != "CC BY 4.0" or audit["canonicalFileMetadataSha256"] != APPROVED_INVENTORY:
        raise ValueError("Publisher inventory or licence changed")
    labels = {folder["id"]: folder["name"] for folder in folders if folder["name"] in {"Chilli", "Onion"}}
    entries = sorted((row for row in dataset["files"] if row["folder_id"] in labels), key=lambda row: row["id"])
    expected = {}
    for row in entries:
        digest = row["content_details"]["sha256_hash"]
        prior = expected.setdefault(digest, row)
        if labels[prior["folder_id"]] != labels[row["folder_id"]]:
            raise ValueError("Byte-identical unknown candidates have inconsistent source classes")
    known = json.loads((args.known_audit / "audit-rows.json").read_text(encoding="utf-8"))
    approved = json.loads((ROOT / "ai-service/review/evidence/cnn-local-audit-v1.json").read_text(encoding="utf-8"))
    if hashlib.sha256((args.known_audit / "audit-rows.json").read_bytes()).hexdigest() != approved["partitionProposal"]["auditRowsSha256"]:
        raise ValueError("Known audit differs from the approved evidence")
    source_files = {}
    for path in sorted(args.source.rglob("*.jpg")):
        if path.parent.name not in {"Chilli", "Onion"} or not path.is_file() or path.stat().st_size > 5 * 1024 * 1024:
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in expected and labels[expected[digest]["folder_id"]] == path.parent.name:
            source_files[digest] = path
    if set(source_files) != set(expected):
        raise ValueError(f"Local source is missing {len(set(expected) - set(source_files))} verified candidates")

    # Known audit already carries the EXIF-aware hash and normalized pixels for all original bytes.
    known_ids = {row["sha256"] for row in known}
    known_pixels = {row["pixelHash"] for row in known}
    known_hashes = {row["dhash"] for row in known}
    ids = sorted(source_files)
    with ThreadPoolExecutor(max_workers=8) as pool:
        fingerprints = list(pool.map(fingerprint, (source_files[digest] for digest in ids)))
    parents = list(range(len(ids)))

    def find(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    direct_matches = set()
    for index, (primary, secondary, exact) in enumerate(fingerprints):
        if ids[index] in known_ids or exact in known_pixels or any((primary ^ k).bit_count() <= 6 for k in known_hashes):
            direct_matches.add(index)
        for previous in range(index):
            old_primary, old_secondary, old_exact = fingerprints[previous]
            if (primary ^ old_primary).bit_count() <= 6 or (secondary ^ old_secondary).bit_count() <= 6 or exact == old_exact:
                parents[find(index)] = find(previous)
    blocked_groups = {find(index) for index in direct_matches}
    out.mkdir(parents=True)
    records, quarantine = [], []
    for index, digest in enumerate(ids):
        row = expected[digest]
        record = {"sha256": digest, "sourceClass": labels[row["folder_id"]], "sourceFileId": row["id"],
                  "label": "unknown", "provisionalGroup": ids[find(index)]}
        if find(index) in blocked_groups:
            quarantine.append(record)
            continue
        record["file"] = f"{digest}.jpg"
        verified = source_files[digest].read_bytes()
        if hashlib.sha256(verified).hexdigest() != digest:
            raise ValueError("Local source changed during preparation")
        (out / record["file"]).write_bytes(verified)
        records.append(record)
    encoded = json.dumps(records, sort_keys=True).encode()
    summary = {"status": "REVIEW_ONLY", "source": audit["sourcePage"], "licence": audit["licence"],
               "sourceEntries": len(entries), "uniqueImages": len(ids), "crossKnownDirectMatches": len(direct_matches),
               "quarantinedImages": len(quarantine), "retainedBySourceClass": dict(Counter(r["sourceClass"] for r in records)),
               "retainedGroups": len({r["provisionalGroup"] for r in records}), "manifestSha256": hashlib.sha256(encoded).hexdigest(),
               "confirmedCaptureSessions": 0, "approvedForCalibration": False, "protectedTestScored": False}
    for name, value in (("membership", records), ("quarantine", quarantine), ("summary", summary)):
        (out / f"{name}.json").write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
