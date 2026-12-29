"""Prepare a commercial-title pilot. Category-derived answers are weak labels."""
import argparse
import json
import re
from pathlib import Path

from splits import counts, group_split, hash_file, validate, write_json

ROOT = Path(__file__).resolve().parents[4]
CATALOG = ROOT / "docs/evaluation/phase6/matching-development-v1/dataset.json"
PACK = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:kg|g|mg|ml|l|oz)\b", re.I)
PACKAGING_WORDS = re.compile(r"\b(?:pack|pcs?|pieces?|x\d+)\b", re.I)


def load_rows(source, normalize):
    index = json.loads((source / "source-index.json").read_bytes())
    candidates, rejected = {}, set()
    for entry in index["queries"]:
        if "file" not in entry:
            continue
        path = source / entry["file"]
        if hash_file(path) != entry["sha256"]:
            raise ValueError("Source snapshot changed")
        category = entry["params"]["categories_tags"]
        for product in json.loads(path.read_bytes())["products"]:
            if category not in product.get("categories_tags", ()):
                continue
            code = str(product.get("code") or "")
            brand = normalize((product.get("brands") or "").split(",")[0])
            if not code or not brand:
                continue
            current = candidates.setdefault(code, (brand, entry["hint"], product))
            if current[:2] != (brand, entry["hint"]):
                rejected.add(code)

    by_identity, conflicts = {}, set()
    for code, (brand, label, product) in sorted(candidates.items()):
        if code in rejected:
            continue
        for field, language in (("product_name_en", "en"), ("product_name_ms", "ms"), ("product_name", "und")):
            name = (product.get(field) or "").strip()
            norm = normalize(name)
            if not 3 <= len(norm) <= 160 or not any(character.isalpha() for character in norm):
                continue
            key = normalize(PACKAGING_WORDS.sub(" ", PACK.sub(" ", norm)))
            if not key:
                continue
            row = {"text": name, "label": None if label == "NO_MATCH" else label, "identity": key,
                   "group": f"off-brand:{brand}", "split": group_split(f"off-brand:{brand}"),
                   "language": language, "kind": "commercial-title", "origin": "OPEN_FOOD_FACTS",
                   "sourceId": code, "labelEvidence": "WEAK_CATEGORY"}
            prior = by_identity.setdefault(key, row)
            if prior["label"] != row["label"]:
                conflicts.add(key)
    return [row for key, row in by_identity.items() if key not in conflicts]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--concepts", type=Path)
    parser.add_argument("--previous", type=Path, help="Exclude every group in the previous benchmark")
    args = parser.parse_args()
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from data import normalize

    catalog = json.loads(CATALOG.read_bytes())["catalog"]
    rows = load_rows(args.source, normalize)
    if args.previous:
        earlier = json.loads(args.previous.read_bytes())["rows"]
        retired_groups = {row["group"] for row in earlier if row["split"] == "benchmark"}
        retired_names = {row["identity"] for row in earlier if row["split"] == "benchmark"}
        rows = [row for row in rows if row["group"] not in retired_groups and row["identity"] not in retired_names]
    if args.concepts:
        manifest = json.loads(args.concepts.read_bytes())
        catalog_by_id = {item["id"]: item for item in catalog}
        by_key = {row["identity"]: row for row in rows}
        conflicts = set()
        for term in manifest["terms"]:
            identity = normalize(term["text"])
            if not 2 <= len(identity) <= 160:
                continue
            item = catalog_by_id[term["label"]]
            group = "wikidata-family:" + item["family"]
            prior = by_key.setdefault(identity, {**term, "identity": identity, "split": group_split(group),
                "group": group, "kind": "ontology-label", "origin": "WIKIDATA", "labelEvidence": "WEAK_CONCEPT_LINK"})
            if prior["label"] != term["label"]:
                conflicts.add(identity)
        rows = [row for identity, row in by_key.items() if identity not in conflicts]
    sizes = validate(rows)
    if not all(sizes.values()):
        raise ValueError(f"Acquisition left an empty partition: {sizes}")
    write_json(args.out, {"scope": "Weak-label public development pilot; no acceptance",
                           "sourceIndexSha256": hash_file(args.source / "source-index.json"),
                           "conceptManifestSha256": hash_file(args.concepts) if args.concepts else None,
                           "previousDatasetSha256": hash_file(args.previous) if args.previous else None,
                           "sizes": sizes, "labelsBySplit": counts(rows, "label"),
                           "languagesBySplit": counts(rows, "language"), "catalog": catalog, "rows": rows})
    print(sizes, flush=True)


if __name__ == "__main__":
    main()
