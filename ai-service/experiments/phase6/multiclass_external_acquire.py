"""Acquire only the named external test splits and a seeded Kaggle member sample."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from multiclass_corpus import EXTENSIONS, checked_path, hash_bytes, hash_file, read_json, write_json


HF_ID = "Nattakarn/fruit-and-vegetable-image-recognition"
HF_REVISION = "dcd4a762672597eb73c630fc9017e8ae93401dc7"
HF_SHA = "bd412ab49713a6685df9d50c5dbea13d90822fd040fba97426465cd6b2d194f4"
HF_LENGTH = 291760607
KAGGLE_ID = "sciencelabwork/food-or-not-dataset"
KAGGLE_VERSION = 1
SEED = "platera-phase6-external-v1"
MAX_PHOTO = 40_000_000


def request(url, allowed_types, limit, *, member_range=False):
    headers = {"User-Agent": "Mozilla/5.0"}
    if member_range:
        headers["Range"] = f"bytes=0-{limit - 1}"
    for attempt in range(5):
        try:
            with urlopen(Request(url, headers=headers), timeout=45) as response:
                content_type = response.headers.get_content_type()
                if content_type not in allowed_types:
                    raise ValueError(f"Unexpected response content type {content_type}")
                if member_range and response.status == 206:
                    if response.headers.get("Content-Range") != f"bytes 0-{limit - 1}/{limit}":
                        raise ValueError("Selective member range does not match the published byte length")
                data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError("Member exceeded the request's size bound")
            return data
        except (HTTPError, URLError, TimeoutError) as error:
            if attempt == 4 or isinstance(error, HTTPError) and error.code not in {429, 500, 502, 503, 504}:
                raise
            sleep((2**attempt) * .7)
        except ValueError:
            if not member_range or attempt == 4:
                raise
            sleep((2**attempt) * .7)


def dataset_a(args):
    root = args.source.resolve(strict=True)
    rows = []
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or folder.is_symlink():
            continue
        for file in sorted(folder.iterdir()):
            if file.is_file() and file.suffix.casefold() in EXTENSIONS:
                file = checked_path(file, root)
                rows.append({"source": "A", "file": str(file), "rawLabel": folder.name, "sha256": hash_file(file)})
    if len(rows) != 3000 or Counter(Counter(r["rawLabel"] for r in rows).values()) != {200: 15}:
        raise ValueError("Local Dataset A does not match the publisher test inventory shape")
    write_json(args.out / "a-inventory.json", {"rows": rows, "catalog": "misrakahmed/vegetable-image-dataset",
                                               "publisherVersion": 1, "publisherLicense": "CC BY-SA 4.0"})
    print("A: 3,000 original local test files", flush=True)


def dataset_b(args):
    import pyarrow.parquet as pq

    shard = args.out / "b-test.parquet"
    if not shard.exists():
        uri = f"https://huggingface.co/datasets/{HF_ID}/resolve/{HF_REVISION}/data/test-00000-of-00001.parquet"
        data = request(uri, {"application/octet-stream", "application/parquet", "binary/octet-stream"}, HF_LENGTH)
        if len(data) != HF_LENGTH or hash_bytes(data) != HF_SHA:
            raise ValueError("Pinned Hugging Face test shard differs")
        shard.write_bytes(data)
    if shard.stat().st_size != HF_LENGTH or hash_file(shard) != HF_SHA:
        raise ValueError("Pinned Hugging Face test shard differs")
    meta = json.loads(request(f"https://huggingface.co/api/datasets/{HF_ID}/revision/{HF_REVISION}",
                              {"application/json"}, 1_000_000))
    names = next(f["dtype"]["class_label"]["names"] for f in meta["cardData"]["dataset_info"]["features"]
                 if f["name"] == "label")
    target = args.out / "b-images"
    target.mkdir(exist_ok=True)
    rows = []
    for batch in pq.ParquetFile(shard).iter_batches(batch_size=32, columns=["image", "label"]):
        for value in batch.to_pylist():
            image = value["image"]
            payload = image["bytes"]
            if not payload or len(payload) > MAX_PHOTO:
                raise ValueError("Missing or oversized original image in pinned shard")
            path = target / f"{len(rows):04d}.image"
            if path.exists() and hash_file(path) != hash_bytes(payload):
                raise ValueError("Extracted image changed")
            if not path.exists():
                path.write_bytes(payload)
            rows.append({"source": "B", "file": str(path.resolve()), "rawLabel": names[str(value["label"])],
                         "publisherName": image["path"], "sha256": hash_bytes(payload)})
    if len(rows) != 623 or len({r["rawLabel"] for r in rows}) != 36:
        raise ValueError("Hugging Face test shard count or classes differ")
    write_json(args.out / "b-inventory.json", {"rows": rows, "catalog": HF_ID, "revision": HF_REVISION,
                                               "shardSha256": HF_SHA, "publisherLicense": meta["cardData"].get("license")})
    print(f"B: {len(rows)} test files extracted from the test-only shard", flush=True)


def group_for(name):
    parts = name.split("/")
    if len(parts) != 4 or parts[:2] != ["food_data", "test"]:
        return None
    suffix = re.fullmatch(r"([0-9]+)_aug_([0-9]+)\.(?:jpe?g|png)", parts[3], re.I)
    if not suffix or parts[2] not in {"food_images", "negative_non_food"}:
        raise ValueError(f"Unrecognized Food or Not augmentation filename: {name}")
    return ("food" if parts[2] == "food_images" else "non-food"), parts[2], suffix[1]


def rank(value):
    return sha256(f"{SEED}:{value}".encode()).hexdigest()


def collect_index():
    by_name = {}
    token = None
    for _ in range(65):
        params = {"pageSize": 200, "datasetVersionNumber": KAGGLE_VERSION}
        if token:
            params["pageToken"] = token
        page_url = f"https://www.kaggle.com/api/v1/datasets/list/{KAGGLE_ID}?{urlencode(params)}"
        payload = json.loads(request(page_url, {"application/json"}, 2_000_000))
        for row in payload["datasetFiles"]:
            name = row["name"]
            if group_for(name):
                by_name[name] = int(row["totalBytes"])
        if len(by_name) >= 10000 or not payload.get("nextPageToken"):
            break
        next_token = payload["nextPageToken"]
        if next_token == token:
            raise ValueError("Kaggle file listing repeated a page")
        token = next_token
    if len(by_name) != 10000:
        raise ValueError(f"Expected the publisher's two 5,000-image test directories, inventoried {len(by_name)}")
    return by_name


def dataset_c(args):
    inventory = args.out / "c-test-index.json"
    if not inventory.exists():
        write_json(inventory, collect_index())
    entries = read_json(inventory)
    groups = defaultdict(list)
    for name, size in entries.items():
        key = group_for(name)
        if not key or size < 1 or size > MAX_PHOTO:
            raise ValueError("Invalid member in the Kaggle test inventory")
        groups[key].append((name, size))
    counts = Counter(group[0] for group in groups)
    if counts != {"food": 500, "non-food": 500}:
        raise ValueError(f"Unexpected underlying source group counts: {counts}")
    jobs = []
    for cohort in ("food", "non-food"):
        ranked = sorted((g for g in groups if g[0] == cohort), key=lambda g: rank("/".join(g)))
        for position, group in enumerate(ranked[:args.sample], 1):
            member, size = min(groups[group], key=lambda row: rank(row[0]))
            jobs.append((group, member, size, position))
    target = args.out / "c-images"
    target.mkdir(exist_ok=True)

    def acquire(job):
        group, member, size, position = job
        local = target / (group[0] + "-" + group[2] + ".image")
        if not local.exists():
            uri = f"https://www.kaggle.com/api/v1/datasets/download/{KAGGLE_ID}/{quote(member, safe='')}?datasetVersionNumber=1"
            try:
                blob = request(uri, {"image/jpeg", "image/png", "application/octet-stream"}, size, member_range=True)
            except (ValueError, HTTPError, URLError, TimeoutError) as error:
                return {"downloadError": str(error), "publisherName": member,
                        "rawLabel": group[0], "sampleRank": position}
            if len(blob) != size:
                raise ValueError("Selective Kaggle member length differs from its index")
            local.with_suffix(".part").write_bytes(blob)
            local.with_suffix(".part").replace(local)
        if local.stat().st_size != size:
            raise ValueError("Local selective member length differs")
        return {"source": "C", "file": str(local.resolve()), "rawLabel": group[0], "sourceGroup": "/".join(group),
                "publisherName": member, "sampleRank": position, "bytes": size, "sha256": hash_file(local)}

    rows, unavailable = [], []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i, row in enumerate(pool.map(acquire, jobs), 1):
            (unavailable if "downloadError" in row else rows).append(row)
            if i % 100 == 0:
                print(f"C: {i}/{len(jobs)} attempted, {len(rows)} selective downloads", flush=True)
    write_json(args.out / "c-inventory.json", {"rows": rows, "catalog": KAGGLE_ID, "publisherVersion": KAGGLE_VERSION,
                                               "seed": SEED, "groupInventory": counts, "filesListed": len(entries),
                                               "unavailable": unavailable})
    print(f"C: {len(rows)} files, {sum(r['bytes'] for r in rows):,} bytes. No full archive.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="source_id", required=True)
    a = commands.add_parser("a")
    a.add_argument("--source", type=Path, required=True)
    c = commands.add_parser("c")
    c.add_argument("--sample", type=int, default=300, choices=range(200, 501), metavar="200-500")
    for command in (a, commands.add_parser("b"), c):
        command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    {"a": dataset_a, "b": dataset_b, "c": dataset_c}[args.source_id](args)


if __name__ == "__main__":
    main()
