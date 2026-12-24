"""Acquire the six approved source classes to a local audit folder, without training."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from PIL import Image, ImageOps

from audit_cnn_metadata import SOURCE, summarize


CLASSES = {name.title(): name for name in ("brinjal", "carrot", "garlic", "ginger", "potato", "tomato")}
ROOT = Path(__file__).resolve().parents[2]
APPROVED_INVENTORY = "fd48cde972bdcf81c2f20e62135cedacecada3f95ced9e8ad9e703d4bb141097"


def get(url, limit):
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as response:
                data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError("Source payload exceeds the expected size limit")
            return data
        except (URLError, TimeoutError) as error:
            if isinstance(error, HTTPError) and error.code not in {408, 429, 500, 502, 503, 504}:
                raise
            if attempt == 2:
                raise
            time.sleep(0.5 * (attempt + 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--local-source", type=Path,
                        help="Audit an existing publisher download using approved file hashes only")
    args = parser.parse_args()
    output = args.out.resolve()
    if output.is_relative_to(ROOT) or (output / ".git").exists():
        parser.error("Use a dedicated local folder outside the repository")
    dataset = json.loads(get(SOURCE, 30_000_000))
    folders = json.loads(get(SOURCE + "/folders/1", 100_000))
    evidence = summarize(dataset, folders)
    if evidence["licence"] != "CC BY 4.0" or evidence["canonicalFileMetadataSha256"] != APPROVED_INVENTORY:
        raise ValueError("Source licence or reviewed inventory changed")
    tree = {folder["id"]: folder for folder in folders}
    selected = defaultdict(list)
    for row in dataset["files"]:
        folder = tree[row["folder_id"]]
        if folder["name"] in CLASSES:
            selected[row["content_details"]["sha256_hash"]].append((CLASSES[folder["name"]], row))
    if sum(map(len, selected.values())) != 6258:
        raise ValueError("Approved source inventory changed")
    if any(len({label for label, _ in rows}) > 1 for rows in selected.values()):
        raise ValueError("Cross-class duplicate requires human review")
    output.mkdir(parents=True, exist_ok=True)
    jobs = sorted((digest, min(rows, key=lambda entry: entry[1]["id"])) for digest, rows in selected.items())
    local_files = {}
    if args.local_source:
        if not args.local_source.is_dir():
            parser.error("Local source must be an extracted directory")
        for path in args.local_source.rglob("*"):
            if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg"} and path.stat().st_size <= 5 * 1024 * 1024:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if digest in selected:
                    local_files[digest] = path
    else:
        # Detect a publisher authorization/challenge before scheduling thousands of requests.
        probe_digest, (_, probe) = jobs[0]
        if not (output / f"{probe_digest}.jpg").exists():
            url = f"https://data.mendeley.com/public-files/datasets/chv7dmvtfm/files/{probe['id']}/file_downloaded"
            try:
                data = get(url, probe["size"])
            except HTTPError as error:
                parser.exit(1, f"Publisher image endpoint returned HTTP {error.code}. No bulk transfer started.\n")
            if hashlib.sha256(data).hexdigest() != probe_digest:
                raise ValueError("Publisher probe checksum mismatch")
            (output / f"{probe_digest}.jpg").write_bytes(data)

    def acquire(job):
        digest, (label, row) = job
        path = output / f"{digest}.jpg"
        try:
            if not path.exists():
                if args.local_source:
                    if digest not in local_files:
                        raise ValueError("Approved file missing from local source")
                    data = local_files[digest].read_bytes()
                else:
                    url = f"https://data.mendeley.com/public-files/datasets/chv7dmvtfm/files/{row['id']}/file_downloaded"
                    data = get(url, row["size"])
                if len(data) != row["size"] or hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError("Unexpected source bytes")
                temporary = path.with_suffix(".part")
                temporary.write_bytes(data)
                temporary.replace(path)
            if path.stat().st_size != row["size"] or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError("Local file checksum mismatch")
            with Image.open(path) as image:
                if image.format != "JPEG" or image.width * image.height > 16_000_000:
                    raise ValueError("Unsupported file or dimensions")
                rgb = ImageOps.exif_transpose(image).convert("RGB")
                grayscale = list(rgb.convert("L").resize((9, 8), Image.Resampling.LANCZOS).getdata())
                dhash = sum((grayscale[y * 9 + x] > grayscale[y * 9 + x + 1]) << (y * 8 + x)
                            for y in range(8) for x in range(8))
                pixel_hash = hashlib.sha256(f"{rgb.size}:".encode() + rgb.tobytes()).hexdigest()
                return {"label": label, "sha256": digest, "width": rgb.width, "height": rgb.height,
                        "dhash": dhash, "pixelHash": pixel_hash, "sourceFileId": row["id"],
                        "sourceFilename": row["filename"], "captureGroup": None}
        except (OSError, ValueError) as error:
            return {"label": label, "sha256": digest, "error": str(error)}

    with ThreadPoolExecutor(max_workers=12) as pool:
        rows = list(pool.map(acquire, jobs))
    valid = [row for row in rows if "error" not in row]
    # Connected components identify review candidates. Similarity alone cannot verify sessions.
    parents = list(range(len(valid)))

    def find(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    near_pairs = 0
    for index, row in enumerate(valid):
        for other_index in range(index):
            other = valid[other_index]
            if (row["dhash"] ^ other["dhash"]).bit_count() <= 6 or row["pixelHash"] == other["pixelHash"]:
                near_pairs += 1
                parents[find(index)] = find(other_index)
    for index, row in enumerate(valid):
        row["similarityComponent"] = find(index)
    groups = defaultdict(list)
    for row in valid:
        groups[row["similarityComponent"]].append(row)
    report = {"source": evidence["sourcePage"], "licence": evidence["licence"],
              "inventoryHash": evidence["canonicalFileMetadataSha256"],
              "candidateEntries": 6258, "uniqueSourceFiles": len(jobs),
              "sourceExactDuplicatesRemoved": 6258 - len(jobs),
              "verifiedDecodedByClass": dict(sorted(Counter(row["label"] for row in valid).items())),
              "errors": len(rows) - len(valid), "dimensionCounts": dict(Counter(f"{r['width']}x{r['height']}" for r in valid).most_common()),
              "nearPairs": near_pairs, "multiImageSimilarityComponents": sum(len(m) > 1 for m in groups.values()),
              "crossClassSimilarityComponents": sum(len({r["label"] for r in m}) > 1 for m in groups.values()),
              "confirmedCaptureGroups": 0, "humanImagePrivacyAndClassReview": "PENDING", "trainingAuthorized": False}
    (output / "audit-rows.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    (output / "audit-summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "dimensionCounts"}, indent=2))
    return bool(report["errors"])


if __name__ == "__main__":
    raise SystemExit(main())
