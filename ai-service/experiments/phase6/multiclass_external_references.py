"""Index earlier image fingerprints for an external audit. Never loads a model."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re

from PIL import Image

from multiclass_corpus import EXTENSIONS, checked_path, decode, fingerprint, hash_bytes, hash_file, read_json, write_json


DIGEST = re.compile("[a-f0-9]{64}")


def listed_rows(spec):
    rows = read_json(Path(spec["path"]))
    for key in spec.get("keys", []):
        rows = rows[key]
    if isinstance(rows, dict):
        for partition, values in rows.items():
            for value in values:
                yield {"sha256": value, "split": partition}
    else:
        yield from rows


def fingerprint_file(job):
    path, expected = job
    try:
        data = path.read_bytes()
        digest = hash_bytes(data)
        if expected and expected != digest:
            raise ValueError("Previous source checksum differs")
        return {"sha256": digest} | fingerprint(decode(data)), None
    except (OSError, ValueError, Image.DecompressionBombWarning, Image.DecompressionBombError) as error:
        return {"sha256": expected} if expected else {}, type(error).__name__


def build(args):
    settings = read_json(args.config)
    pending = defaultdict(set)
    indexed, coverage = {}, defaultdict(Counter)

    def register(origin, facts):
        digest = facts.get("sha256")
        if not digest or not DIGEST.fullmatch(digest):
            return
        stored = indexed.setdefault(digest, {"sha256": digest, "origins": set()})
        stored["origins"].add(origin)
        for key in ("pixel", "dhash", "mirror", "colour"):
            if facts.get(key) is not None:
                stored[key] = facts[key]

    for spec in settings["manifests"]:
        origin = spec["name"]
        path = Path(spec["path"])
        if not path.is_file():
            coverage[origin]["missingMetadata"] += 1
            continue
        if spec.get("expectedSha256") and hash_file(path) != spec["expectedSha256"]:
            raise ValueError(f"Prior reference checksum differs for {origin}")
        for row in listed_rows(spec):
            if not row.get("sha256"):
                continue
            coverage[origin]["records"] += 1
            renamed = row | {"pixel": row.get("pixel") or row.get("pixelHash")}
            if "identity" in row and not row.get("dhash"):
                renamed["dhash"] = int(row["identity"], 16)
            register(origin, renamed)
            if spec.get("images") and row.get("file"):
                root = Path(spec["images"]).resolve(strict=True)
                p = checked_path(root / row["file"], root)
                if p.is_file():
                    pending[p, row["sha256"]].add(origin)
                else:
                    coverage[origin]["missingRaw"] += 1
    for spec in settings["previousTestFolders"]:
        root = Path(spec["path"]).resolve(strict=True)
        for folder in sorted(root.iterdir()):
            if folder.is_dir() and not folder.is_symlink():
                for path in sorted(folder.iterdir()):
                    if path.is_file() and path.suffix.casefold() in EXTENSIONS:
                        pending[checked_path(path, root), None].add(spec["name"])
                        coverage[spec["name"]]["records"] += 1
    for origin in settings.get("missingPrivateCohorts", {}).values():
        coverage[origin]["aggregateReceiptOnly"] += 1
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        jobs = list(pending)
        for offset in range(0, len(jobs), 384):
            batch = jobs[offset:offset + 384]
            for job, (facts, error) in zip(batch, pool.map(fingerprint_file, batch), strict=True):
                for origin in pending[job]:
                    register(origin, facts)
                    if error:
                        coverage[origin]["rawFingerprintUnavailable"] += 1
            if offset % 3840 == 0:
                print(f"Indexed {min(offset+len(batch),len(jobs)):,}/{len(jobs):,} prior image paths", flush=True)
    for row in indexed.values():
        for origin in row["origins"]:
            coverage[origin]["uniqueSha256"] += 1
            if "pixel" in row:
                coverage[origin]["pixel"] += 1
            if "dhash" in row:
                coverage[origin]["perceptual"] += 1
        row["origins"] = sorted(row["origins"])
    write_json(args.out, {"coverage": coverage, "rows": [indexed[key] for key in sorted(indexed)]})
    print(f"{len(indexed):,} unique previous image digests", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Preserve prior reference indexes")
    build(args)


if __name__ == "__main__":
    main()
