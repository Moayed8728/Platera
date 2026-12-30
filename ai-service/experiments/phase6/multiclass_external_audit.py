"""Build an external vision review roster using source labels and fingerprints only."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from html import escape
from pathlib import Path

from PIL import Image, ImageOps

from multiclass_corpus import Groups, HashIndex, SUPPORTED, decode, fingerprint, hash_bytes, hash_file, label, read_json, write_json


PROPOSAL_SCOPE = "phase6-external-vision"
FROZEN_RECEIPTS = {
    "dino-adapted": "9cf085dc97bb2dcd448aa50581908bdb7b6c2f28573b0e2e0e6914f584e786aa",
    "efficientnet-b0": "203d9f37cce6e044d4913514cfae6944ed6698ba2fa2ca7f47fa0f81f8616a3e",
}
OOD_TARGET = 200


def cohort(row, taxonomy):
    if row["source"] == "C":
        return "unfamiliar-food" if row["rawLabel"] == "food" else "non-food"
    if row["label"] in SUPPORTED:
        return "supported"
    if row["label"] in taxonomy:
        return "trained-unsupported-produce"
    return "unseen-produce"


def prepare(item):
    index, row, taxonomy, thumbnails = item
    path = Path(row["file"])
    entry = row | {"id": f"E{index:05d}", "label": label(row["rawLabel"])}
    entry["category"] = cohort(entry, taxonomy)
    try:
        content = path.read_bytes()
        if hash_bytes(content) != row["sha256"]:
            raise ValueError("Acquisition digest changed")
        rgb = decode(content)
        facts = fingerprint(rgb)
        thumb = ImageOps.pad(rgb, (128, 128), Image.Resampling.LANCZOS, color=(235, 240, 244))
        thumb.save(thumbnails / f"{entry['id']}.jpg", quality=87)
        return entry | facts | {"width": rgb.width, "height": rgb.height}
    except (OSError, ValueError, Image.DecompressionBombWarning, Image.DecompressionBombError) as error:
        return entry | {"disposition": "quarantine-image-integrity", "detail": type(error).__name__}


def near(row, reference):
    # An inherited reference may have a dHash but no colour summary.
    return ("colour" not in reference or
            max(abs(a-b) for a,b in zip(row["colour"], reference["colour"])) <= 18)


def matches(index, row):
    return index.matches(row["dhash"]) | index.matches(row["mirror"])


def generated_references():
    import numpy as np

    from multiclass_evaluate import synthetic_controls
    from vision_data import procedural_unknowns

    arrays = [*synthetic_controls(260731, 384),
              *(np.moveaxis(row, 0, 2) for split in ("train", "validation") for row in procedural_unknowns(split))]
    return [fingerprint(Image.fromarray(row)) for row in arrays]


def screen_generated(rows):
    controls = generated_references()
    pixels = {control["pixel"] for control in controls}
    index = HashIndex()
    for i, control in enumerate(controls):
        index.add(control["dhash"], i)
    matched = []
    for row in rows:
        if "disposition" not in row and (row["pixel"] in pixels
                or any(near(row, controls[i]) for i in matches(index, row))):
            row["disposition"] = "quarantine-prior-procedural-control"
            matched.append(row["id"])
    return {"previousGeneratedControls": len(controls), "matchedIds": matched}


def against_previous(rows, previous):
    exact = defaultdict(set)
    pixels = defaultdict(set)
    perceptual = HashIndex()
    for i, entry in enumerate(previous):
        exact[entry["sha256"]].update(entry["origins"])
        if "pixel" in entry:
            pixels[entry["pixel"]].update(entry["origins"])
        if "dhash" in entry:
            perceptual.add(entry["dhash"], i)
    for row in rows:
        if "disposition" in row:
            continue
        raw = exact.get(row["sha256"])
        same_pixels = pixels.get(row["pixel"])
        if raw or same_pixels:
            row["disposition"] = "confirmed-prior-byte" if raw else "confirmed-prior-pixel"
            row["priorOrigins"] = sorted((raw or set()) | (same_pixels or set()))
        else:
            close = [i for i in matches(perceptual, row) if near(row, previous[i])]
            if close:
                row["disposition"] = "quarantine-prior-perceptual"
                row["priorOrigins"] = sorted({origin for i in close for origin in previous[i]["origins"]})
                row["priorCandidates"] = len(close)
                row["priorReferenceSha256"] = [previous[i]["sha256"] for i in sorted(close)[:10]]


def within_external(rows):
    exact, possible = Groups(len(rows)), Groups(len(rows))
    known_bytes, known_pixels, index = {}, {}, HashIndex()
    for i,row in enumerate(rows):
        if "pixel" not in row:
            continue
        for key, registry in (("sha256", known_bytes), ("pixel", known_pixels)):
            prev = registry.setdefault(row[key], i)
            exact.join(i, prev)
            possible.join(i, prev)
        for j in matches(index, row):
            if near(row, rows[j]):
                possible.join(i, j)
        index.add(row["dhash"], i)
    blocks = defaultdict(list)
    for i,row in enumerate(rows):
        if "pixel" in row:
            blocks[possible.find(i)].append(i)
    for block in blocks.values():
        related = {exact.find(i) for i in block}
        labels = {(rows[i]["label"], rows[i]["category"]) for i in block}
        linked_history = any("disposition" in rows[i] for i in block)
        priority = min(block, key=lambda i: (rows[i]["source"], -(rows[i]["height"]*rows[i]["width"]), i))
        for i in block:
            row = rows[i]
            if "disposition" in row:
                continue
            if len(related) > 1 or linked_history:
                row["disposition"] = "quarantine-external-perceptual-group"
            elif len(labels) > 1:
                row["disposition"] = "quarantine-external-label-conflict"
            elif i != priority:
                row["disposition"] = "confirmed-external-repeat"
            if len(block) > 1:
                row["relatedExternalIds"] = [rows[j]["id"] for j in block if j != i]


def select(rows):
    candidates, reserves = [], []
    counts = Counter()
    for row in rows:
        if "disposition" in row:
            continue
        if row["source"] == "C":
            if counts[row["category"]] >= OOD_TARGET:
                row["disposition"] = "reserve-for-label-or-independence-review"
                reserves.append(row)
                continue
            counts[row["category"]] += 1
            row["labelReview"] = "Verify food/non-food and genuine unfamiliarity of each image"
        elif row["label"] in {"bean", "bell-pepper"}:
            row["labelReview"] = "Verify that this source category does not duplicate a trained class"
        row["disposition"] = "proposed"
        candidates.append(row)
    return candidates, reserves


def csv_write(path, rows):
    if not rows:
        return
    cols = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=cols)
        writer.writeheader()
        writer.writerows(rows)


def gallery(out, rows):
    def html_page(name, title, body):
        (out / name).write_text(
            '<!doctype html><meta charset="utf-8"><title>' + escape(title) + '</title>'
            '<style>body{font:15px system-ui;color:#193347;margin:2rem auto;max-width:1150px;background:#f4f7fa}'
            'section{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:10px}'
            'article{background:white;border:1px solid #ccdae2;padding:8px;overflow-wrap:anywhere}'
            'img{width:128px;height:128px;object-fit:contain}small{display:block}</style>'
            '<h1>' + escape(title) + '</h1><section>' + body + '</section>', encoding="utf-8")

    sections = defaultdict(list)
    for row in rows:
        section = f"{row['source']}-{row['category']}-{row['disposition']}"
        sections[section].append(row)
    links = []
    for number, (section, members) in enumerate(sorted(sections.items()), 1):
        for offset in range(0, len(members), 96):
            name = f"review-{number:02d}-{offset//96+1:02d}.html"
            cards = []
            for row in members[offset:offset+96]:
                photo = f"thumbs/{row['id']}.jpg"
                preview = f'<img loading="lazy" src="{photo}" alt="Review image">' if (out / photo).is_file() else ""
                cards.append(f'<article><b>{row["id"]} · {escape(row["label"])}</b>{preview}'
                             f'<small>{escape(row.get("labelReview",""))}</small></article>')
            html_page(name, section, "".join(cards))
            links.append(f'<article><a href="{name}">{escape(section)}</a><small>{len(cards)} records · '
                         f'page {offset//96+1}</small></article>')
    html_page("review-index.html", "PLATERA external vision review", "".join(links))


def audit(args):
    root = args.out
    thumb = root / "thumbs"
    thumb.mkdir(parents=True, exist_ok=False)
    filesystem = args.acquisition
    inventories = [filesystem / f"{s.lower()}-inventory.json" for s in ("A", "B", "C")]
    inventories.extend(args.additional_inventory)
    items = []
    for path in inventories:
        items.extend(read_json(path)["rows"])
    receipts = {}
    taxonomy = None
    for name, digest in FROZEN_RECEIPTS.items():
        folder = args.frozen / name
        source = folder / "receipt.json"
        receipt = read_json(source)
        if (hash_file(source) != digest or receipt["activation"] != "WITHHELD"
                or not all(hash_file(folder / p) == d for p,d in receipt["files"].items())):
            raise ValueError(f"Frozen candidate differs: {name}")
        if taxonomy is None:
            taxonomy = receipt["classes"]
        if taxonomy != receipt["classes"]:
            raise ValueError("Frozen class orders differ")
        receipts[name] = {"receiptSha256": digest, "weightsSha256": receipt["files"]["checkpoint.safetensors"]}
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(prepare, ((i,item,set(taxonomy),thumb) for i,item in enumerate(items, 1))))
    reference = read_json(args.references)
    against_previous(rows, reference["rows"])
    procedural = screen_generated(rows)
    within_external(rows)
    proposed, reserves = select(rows)
    counts = defaultdict(Counter)
    groups = defaultdict(Counter)
    for row in rows:
        counts[row["source"],row["label"]]["acquired"] += 1
        counts[row["source"],row["label"]][row["disposition"]] += 1
        if row["disposition"] == "proposed":
            groups[row["source"]][row["category"]] += 1
    csv_write(root / "class-counts.csv", [dict(source=source,label=name,**counts[source,name])
                                         for source,name in sorted(counts)])
    keys = ("id", "source", "file", "rawLabel", "label", "category", "sha256", "publisherName", "sourceGroup",
            "sampleRank", "disposition", "priorOrigins", "priorReferenceSha256", "relatedExternalIds", "priorCandidates",
            "labelReview", "width", "height", "detail")
    csv_write(root / "audit-ledger.csv", [{key:row[key] for key in keys if key in row} for row in rows])
    csv_write(root / "independent-label-worklist.csv", [
        {k:row.get(k,"") for k in ("id","source","label","category","sampleRank","labelReview")}
        | {"reviewerDecision":"","reviewerLabel":"","reviewerCategory":"","reason":""}
        for row in [*proposed, *reserves]
    ])
    csv_write(root / "independent-overlap-worklist.csv", [
        {k: row.get(k, "") for k in ("id", "source", "label", "disposition", "priorOrigins",
                                    "priorReferenceSha256", "relatedExternalIds")}
        | {"reviewerDecision": "", "evidence": "", "reason": ""}
        for row in rows if "perceptual" in row["disposition"] or row["disposition"] == "quarantine-external-label-conflict"
    ])
    proposal_rows = [{k:row[k] for k in keys if k in row and k not in ("disposition", "detail")} for row in proposed]
    path = root / "external-review-manifest.json"
    write_json(path, {"status":"REVIEW_REQUIRED", "scope":PROPOSAL_SCOPE, "classes":taxonomy,
                      "candidateReceipts":receipts, "referenceIndexSha256":hash_file(args.references),
                      "sourceInventorySha256":{p.name:hash_file(p) for p in inventories},
                      "counts":Counter(r["source"] for r in proposed),"targetCohorts": {
                          "unfamiliar-food":OOD_TARGET, "non-food":OOD_TARGET}, "rows":proposal_rows})
    gallery(root, rows)
    summary = {
        "status": "REVIEW_REQUIRED", "proposalSha256": hash_file(path),
        "bySource": {source: Counter(r["disposition"] for r in rows if r["source"] == source)
                     for source in sorted({r["source"] for r in rows})},
        "proposedCohorts": groups, "supportedCounts": Counter(r["label"] for r in proposed if r["category"]=="supported"),
        "referenceCoverage":reference["coverage"], "separateReserves":Counter(r["category"] for r in reserves),
    }
    write_json(root / "audit-summary.json", summary)
    write_json(root / "procedural-reference-screen.json", procedural | {
        "proposalSha256": summary["proposalSha256"], "proposedRowsChecked": len(proposed),
    })
    print(f"{len(proposed):,} proposed rows. Manifest {summary['proposalSha256']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acquisition", type=Path, required=True)
    parser.add_argument("--additional-inventory", type=Path, action="append", default=[])
    parser.add_argument("--references", type=Path, required=True)
    parser.add_argument("--frozen", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    audit(parser.parse_args())


if __name__ == "__main__":
    main()
