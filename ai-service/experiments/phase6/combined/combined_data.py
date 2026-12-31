"""Verify and read only the supplied sanitized combined development release."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile

import pyarrow.parquet as parquet


HERE = Path(__file__).resolve().parent
ONTOLOGY = HERE.parent / "ontology"
sys.path.insert(0, str(ONTOLOGY))
from label_development import digest, write


COUNTS = {"legacy": {"train": 225036, "validation": 29926},
          "open_food_facts": {"train": 172818, "validation": 24532}}
DATA = {f"{corpus}/{part}.{extension}" for corpus, extension in
        (("legacy", "csv"), ("open_food_facts", "parquet")) for part in COUNTS[corpus]}
TEXT = {"README.txt", "DEVELOPMENT_COUNTS.json", "OFF_SCHEMA.md", "OFF_PROVENANCE.md"}
ARCHIVE = "PLATERA_SANITIZED_COMBINED_DEVELOPMENT (1).zip"
MEMBERS = DATA | TEXT | {"SHA256SUMS"}
OFF_COLUMNS = ("record_id", "code", "original_product_name", "product_name", "generic_name", "brands", "quantity",
               "categories_tags", "language_bucket", "language_evidence", "candidate_type", "product_family_id",
               "identity_category_tag", "ingredient_category", "provisional_concepts")


def extract(archive, root):
    if archive.name != ARCHIVE:
        raise ValueError("Expected the named sanitized combined development release")
    if root.exists():
        raise FileExistsError("Use a fresh extraction folder")
    root.mkdir(parents=True)
    with ZipFile(archive) as package:
        members = package.namelist()
        if set(members) != MEMBERS or len(members) != len(MEMBERS):
            raise ValueError("Unexpected development archive members")
        entries = [line.split(maxsplit=1) for line in package.read("SHA256SUMS").decode("ascii").splitlines()]
        checks = {name: value.lower() for value, name in entries}
        if set(checks) != DATA | TEXT or len(entries) != len(checks):
            raise ValueError("Unexpected checksum manifest")
        if json.loads(package.read("DEVELOPMENT_COUNTS.json")) != COUNTS:
            raise ValueError("Unexpected declared record counts")
        for name in sorted(MEMBERS):
            dst = root / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            with package.open(name) as source, dst.open("xb") as target:
                shutil.copyfileobj(source, target, 1024 * 1024)
            if name in checks and digest(dst) != checks[name]:
                raise ValueError(f"Checksum mismatch for {name}")
    for corpus, sizes in COUNTS.items():
        for part, size in sizes.items():
            if corpus == "legacy":
                with (root / f"{corpus}/{part}.csv").open(encoding="utf-8-sig", newline="") as stream:
                    count = sum(1 for _ in csv.DictReader(stream))
            else:
                count = parquet.ParquetFile(root / f"{corpus}/{part}.parquet").metadata.num_rows
            if count != size:
                raise ValueError(f"Unexpected {corpus}/{part} row count")
    receipt = {"archive_sha256": digest(archive), "counts": COUNTS, "member_sha256": checks,
               "hash_list_sha256": digest(root/"SHA256SUMS"), "scope": "sanitized combined development members only"}
    write(root/"verified.json", receipt)
    return receipt


def alternatives(values, name):
    return tuple((item["lang"] or "und", item["text"].strip()) for item in (values or ())
                 if item and item["text"] and 0 < len(item["text"].strip()) <= 330
                 and item["text"].strip() != name)


def read_rows(root, part):
    if part not in {"train", "validation"}:
        raise ValueError("This study reads only the supplied development partitions")
    receipt = json.loads((root/"verified.json").read_bytes())
    legacy = f"legacy/{part}.csv"
    if digest(root/legacy) != receipt["member_sha256"][legacy]:
        raise ValueError("Legacy development CSV changed")
    with (root/legacy).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            yield {"id": "six:" + row["record_id"], "group": "six:" + row["group_id"],
                   "corpus": "legacy", "source": row["source"], "code": row["source_id"],
                   "text": row["product_name"], "category": row["category"], "brand": row["brand"],
                   "quantity": row["quantity"], "generic": row["generic_name"],
                   "alternatives": (), "language_hint": "", "selection": "", "identity_tag": ""}
    off = f"open_food_facts/{part}.parquet"
    if digest(root/off) != receipt["member_sha256"][off]:
        raise ValueError("New Open Food Facts development Parquet changed")
    for batch in parquet.ParquetFile(root/off).iter_batches(batch_size=4096, columns=OFF_COLUMNS):
        for row in batch.to_pylist():
            name = (row["original_product_name"] or "").strip()
            generic = alternatives(row["generic_name"], name)
            yield {"id": "off:" + str(row["record_id"]), "group": "off:" + str(row["product_family_id"]),
                   "corpus": "open_food_facts", "source": "Open Food Facts", "code": str(row["code"] or ""),
                   "text": name, "category": ",".join(row["categories_tags"] or ()),
                   "brand": ", ".join(row["brands"]) if isinstance(row["brands"], list) else (row["brands"] or ""),
                   "quantity": row["quantity"] or "", "generic": generic[0][1] if generic else "",
                   "alternatives": alternatives(row["product_name"], name),
                   "language_hint": row["language_bucket"] or "", "selection": row["candidate_type"],
                   "identity_tag": row["identity_category_tag"] or "", "proposals": row["provisional_concepts"]}


def profile(root):
    identity, proposals, locales, selection = (Counter() for _ in range(4))
    for row in read_rows(root, "train"):
        if row["corpus"] == "open_food_facts":
            identity[row["identity_tag"]] += 1
            proposals.update(row["proposals"] or ())
            locales[row["language_hint"]] += 1
            selection[row["selection"]] += 1
    return {"identity_tags": identity.most_common(125), "proposals": proposals.most_common(125),
            "title_languages": dict(locales), "acquisition_strata": dict(selection)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--profile", action="store_true")
    args = parser.parse_args()
    csv.field_size_limit(10_000_000)
    if args.archive:
        print(json.dumps(extract(args.archive, args.root), indent=2), flush=True)
    if args.profile:
        data = profile(args.root)
        write(args.root.parent/"training-profile.json", data)
        print(json.dumps({key: value[:35] if isinstance(value, list) else value for key,value in data.items()},
                         ensure_ascii=True, indent=2), flush=True)
