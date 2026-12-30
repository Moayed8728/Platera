"""Prepare a source-held-out matching corpus from public development material."""

import argparse
from collections import Counter, defaultdict
import csv
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

from rapidfuzz import fuzz

from matching import normalize
from semantic_multilingual import multilingual_rows
from splits import counts, hash_file, validate, write_json


SCOPE = "PLATERA-SEMANTIC-RECOVERY-DEVELOPMENT-V1"
USDA_RULES = {
    "broccoli": "broccoli", "cabbage": "cabbage", "cauliflower": "cauliflower",
    "garlic": "garlic", "potatoes": "potato", "potato": "potato", "tomatoes": "tomato",
    "tomato": "tomato", "spinach": "spinach", "lettuce": "lettuce",
    "onions, red": "red-onion", "sweet potato": "sweet-potato", "sweet potatoes": "sweet-potato",
    "rice, brown": "brown-rice", "rice, white": "white-rice",
    "rice, glutinous": "glutinous-rice", "tofu": "tofu", "tempeh": "tempeh",
    "fish, mackerel": "mackerel", "shrimp": "prawn",
}
UNSUPPORTED_PREFIX = (
    "garlic bread", "tomato juice", "tomato and vegetable juice", "potato chips",
    "potato salad", "potatoes, french fried", "potatoes, hash brown", "tofu yogurt",
    "rice cake", "rice pudding", "coconut cream", "coconut water", "milk chocolate",
    "coffee", "popcorn", "quinoa", "oats", "peanuts", "peanut butter", "lentils",
    "avocados", "apples", "bananas", "blueberries",
)
MEASURE = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:kg|g|mg|ml|l|oz|pcs?)\b", re.I)
PREPARATION = re.compile(r"\b(?:raw|dry|uncooked|unprepared|fresh|frozen)\b", re.I)
COMPOSITE = re.compile(r"\b(?:breaded|with sauce|pudding|soup|chips|au gratin|with cheese|with gravy|with dressing|salad|with meat)\b", re.I)

# Authored controls are separated by scenario family, not randomly by paraphrase.
CONTROLS = (
    ("train", "grain-choices", "?", ("rice for steaming, brown or white", "beras perang atau putih", "brown atau white rice")),
    ("train", "egg-species", "?", ("eggs, chicken or duck", "telur itik atau ayam", "telur chicken or duck")),
    ("train", "poultry-cut", "?", ("chicken breast or thigh", "dada atau paha ayam", "breast atau thigh ayam")),
    ("train", "scented-cleaners", None, ("ginger floor cleaner 1 l", "pencuci lantai wangi bawang putih", "pencuci garlic scent 1 l")),
    ("train", "snack-seasonings", None, ("tomato seasoned corn curls", "snek rasa tomato", "tomato flavour snek jagung")),
    ("select", "noodle-shape", "?", ("rice flat noodles or vermicelli", "kuetiau atau bihun", "flat rice noodle atau bihun")),
    ("select", "poultry-savoury-snack", None, ("chicken breast flavoured crackers", "biskut perisa ayam panggang", "kerepek roast chicken flavour")),
    ("calibrate", "milk-concentration", "?", ("evaporated or condensed milk", "susu sejat atau pekat", "susu evaporated or condensed")),
    ("calibrate", "laundry-fragrance", None, ("garlic laundry fragrance beads", "pewangi dobi perisa kelapa", "coconut scent pewangi dobi")),
    ("benchmark", "chili-format", "?", ("red chili fresh or dried", "cili merah segar atau kering", "fresh atau dried cili merah")),
    ("benchmark", "coconut-preparation", "?", ("grated coconut or coconut milk", "kelapa parut atau santan", "santan or grated kelapa")),
    ("benchmark", "hair-products", None, ("garlic scalp cleansing shampoo", "syampu halia dan aloe vera", "hair wash bawang putih 250 ml")),
    ("benchmark", "sweet-confection", None, ("milk chocolate buttons", "pralin coklat susu", "coklat milk chocolate buttons")),
)


def authored_rows():
    for split, group, answer, variants in CONTROLS:
        for text, language in zip(variants, ("en", "ms", "mixed"), strict=True):
            yield {"text": text, "label": answer, "identity": source_key(text), "split": split,
                   "group": f"authored:{group}", "origin": "AUTHORED_CONTROL", "language": language,
                   "kind": "ambiguity" if answer == "?" else "hard-negative",
                   "labelEvidence": "AUTHORED_ONTOLOGY_CONTRACT"}


def source_key(text):
    return normalize(MEASURE.sub(" ", normalize(text)))


def usda_label(description):
    text = description.casefold()
    if any(re.match(rf"^{re.escape(name)}\b", text) for name in UNSUPPORTED_PREFIX):
        return "NO_MATCH"
    if not PREPARATION.search(text) or COMPOSITE.search(text) or "," not in text:
        return None
    if text.startswith("chicken,") and "raw" in text:
        if re.search(r"\b(breast|thigh)\b", text) and not re.search(r"\b(breaded|seasoned|meat and skin, cooked)\b", text):
            return "chicken-breast" if re.search(r"\bbreast\b", text) else "chicken-thigh"
        return None
    return next((item for name, item in USDA_RULES.items()
                 if re.match(rf"^{re.escape(name)}\b", text)), None)


def usda_rows(archive, allowed_type, tag, catalog_ids, audit):
    with ZipFile(archive) as package:
        members = [n for n in package.namelist() if n.rsplit("/", 1)[-1] == "food.csv"]
        if len(members) != 1:
            raise ValueError("Expected one official USDA food.csv")
        with io.TextIOWrapper(package.open(members[0]), encoding="utf-8-sig") as stream:
            for raw in csv.DictReader(stream):
                if raw["data_type"] != allowed_type:
                    continue
                audit[f"{tag}:sourceRows"] += 1
                text = raw["description"].strip()
                answer = usda_label(text)
                if answer is None or not 3 <= len(text) <= 500:
                    continue
                if answer != "NO_MATCH" and answer not in catalog_ids:
                    raise ValueError("USDA label falls outside the actual catalogue")
                identity = source_key(text)
                audit[f"{tag}:ruleLabeled"] += 1
                yield {"text": text, "label": None if answer == "NO_MATCH" else answer,
                       "identity": identity, "split": "benchmark",
                       "group": "usda-family:" + (answer if answer != "NO_MATCH" else normalize(text.split(",")[0])),
                       "origin": tag, "sourceId": raw["fdc_id"], "language": "en",
                       "kind": "usda-composition-title", "labelEvidence": "CONSERVATIVE_SOURCE_RULE"}


def indexed_filter(rows, audit):
    kept, seen, buckets = [], {}, defaultdict(list)
    for row in rows:
        key = row["identity"]
        if key in seen:
            code = "exactConflicts" if seen[key]["label"] != row["label"] else "exactDuplicates"
            audit[code] += 1
            if code == "exactConflicts":
                seen[key]["labelConflict"] = True
            continue
        words = {word for word in key.split() if len(word) >= 3}
        neighbors = {i for word in words for i in buckets[word]}
        if any(prior["split"] != row["split"] and abs(len(prior["identity"]) - len(key)) <= 6
               and fuzz.ratio(prior["identity"], key, score_cutoff=94) >= 94
               for prior in (kept[i] for i in neighbors)):
            audit["nearCrossSplitExcluded"] += 1
            continue
        for word in words:
            buckets[word].append(len(kept))
        kept.append(row)
        seen[key] = row
    return [row for row in kept if not row.get("labelConflict")]


def build(regional, sr, foundation, out, wordnet=None):
    older = json.loads(regional.read_bytes())
    if older.get("scope") != "Unseen regional brands and authored controls; weak commercial labels":
        raise ValueError("Expected the existing public regional development receipt")
    catalog = older["catalog"]
    ids = {item["id"] for item in catalog}
    audit = Counter()
    earlier = [row | {"identity": source_key(row["text"])} for row in older["rows"] if row["split"] != "benchmark"]
    retired = {source_key(row["text"]) for row in older["rows"] if row["split"] == "benchmark"}
    fit_groups = {row["group"] for row in earlier}
    earlier = [row for row in earlier if row["identity"] and row["identity"] not in retired]
    earlier.sort(key=lambda row: ("calibrate", "select", "train").index(row["split"]))
    fresh = [*usda_rows(sr, "sr_legacy_food", "USDA_SR_LEGACY", ids, audit),
             *usda_rows(foundation, "foundation_food", "USDA_FOUNDATION", ids, audit)]
    assert not fit_groups.intersection(row["group"] for row in fresh)
    expansion = list(multilingual_rows(wordnet)) if wordnet else []
    if any(row["label"] not in ids | {None, "?"} for row in expansion):
        raise ValueError("Multilingual crosswalk falls outside the catalogue")
    rows = indexed_filter([*earlier, *(row for row in fresh if row["identity"] not in retired), *authored_rows(),
                           *(row for row in expansion if row["identity"] not in retired)], audit)
    sizes = validate(rows)
    if not all(sizes.values()):
        raise ValueError(f"Empty development partition: {sizes}")
    write_json(out, {"scope": SCOPE, "catalog": catalog, "rows": rows, "sizes": sizes, "audit": audit,
                     "labelCounts": counts(rows, "label"), "languageCounts": counts(rows, "language"),
                     "origins": counts(rows, "origin"),
                     "inputSha256": {item.name: hash_file(item) for item in (regional, sr, foundation, wordnet) if item}})
    print(f"{sizes}; audit {dict(audit)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("regional", "sr", "foundation", "out"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--wordnet", type=Path)
    args = parser.parse_args()
    build(args.regional, args.sr, args.foundation, args.out, args.wordnet)
