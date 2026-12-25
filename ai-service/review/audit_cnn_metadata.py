"""Audit public JSON metadata only; never fetch image bytes or archive contents."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen


SOURCE = "https://data.mendeley.com/public-api/datasets/chv7dmvtfm"


def summarize(dataset, folders):
    if dataset["id"] != "chv7dmvtfm" or dataset["version"] != 1:
        raise ValueError("Review is pinned to chv7dmvtfm V1")
    tree = {folder["id"]: folder for folder in folders}

    def path(folder_id):
        parts, seen = [], set()
        while folder_id:
            if folder_id in seen or folder_id not in tree:
                raise ValueError("Invalid metadata folder tree")
            seen.add(folder_id)
            folder = tree[folder_id]
            parts.append(folder["name"])
            folder_id = folder.get("parent_id")
        return "/".join(reversed(parts))

    counts, hashes, canonical = {}, defaultdict(list), []
    for row in dataset["files"]:
        details = row["content_details"]
        if details["content_type"] != "image/jpeg" or row["status"] != "COMPLETED":
            raise ValueError("Unexpected file type/status: review source change")
        if row["size"] != details["size"] or row["size"] <= 0:
            raise ValueError("Contradictory byte size")
        digest = details["sha256_hash"]
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("Missing/invalid source checksum")
        name = path(row["folder_id"])
        count = counts.setdefault(name, {"entries": 0, "bytes": 0})
        count["entries"] += 1
        count["bytes"] += row["size"]
        hashes[digest].append(name)
        canonical.append([row["id"], name, row["filename"], row["size"], digest])
    repeats = [members for members in hashes.values() if len(members) > 1]
    total = sum(row["size"] for row in dataset["files"])
    if total != dataset["size"]:
        raise ValueError("Dataset total differs from enumerated file sizes")
    return {
        "dataset": dataset["name"], "id": dataset["id"], "version": 1,
        "sourcePage": "https://data.mendeley.com/datasets/chv7dmvtfm/1",
        "metadataUrls": [SOURCE, SOURCE + "/folders/1"],
        "licence": dataset["data_licence"]["short_name"],
        "fileEntries": len(canonical), "sumFileBytes": total,
        "compressedArchiveBytes": None, "imageBytesDownloaded": 0,
        "countsByOriginalFolder": dict(sorted(counts.items())),
        "uniqueSourceSha256": len(hashes), "duplicateHashGroups": len(repeats),
        "excessIdenticalEntries": sum(len(members) - 1 for members in repeats),
        "duplicateGroupsAcrossPublishedTrainTest": sum(
            any("/Train data/" in p for p in members) and any("/Test data/" in p for p in members)
            for members in repeats),
        "duplicateGroupsAcrossClasses": sum(len({p.rsplit("/", 1)[-1] for p in members}) > 1 for members in repeats),
        "canonicalFileMetadataSha256": hashlib.sha256(json.dumps(sorted(canonical), separators=(",", ":")).encode()).hexdigest(),
        "dimensionsAndCaptureSessionsVerified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Refusing to overwrite existing evidence")

    def metadata(url):
        # Fixed source endpoints; no links, download URLs, archives or image URLs are followed.
        request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        with urlopen(request, timeout=40) as response:
            if response.headers.get_content_type() != "application/json":
                raise ValueError("Expected metadata JSON")
            payload = response.read(30_000_001)
        if len(payload) > 30_000_000:
            raise ValueError("Metadata exceeds review bound")
        return json.loads(payload)

    report = summarize(metadata(SOURCE), metadata(SOURCE + "/folders/1"))
    report["inspectedAtUtc"] = datetime.now(timezone.utc).isoformat()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("fileEntries", "sumFileBytes", "excessIdenticalEntries", "duplicateGroupsAcrossPublishedTrainTest")}))


if __name__ == "__main__":
    main()
