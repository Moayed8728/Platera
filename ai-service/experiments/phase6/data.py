"""Original synthetic development examples, never protected examples or human labels."""
import argparse
import hashlib
import json
import random
import re
import unicodedata
from pathlib import Path

SEED = 2026122806
# Declared linguistic metadata, AI-assisted and pending bilingual human review.
# No dietary, biological safety, quantity equivalence or Merchant mapping is inferred.
CATALOG = [
    ("anchovies", "dried anchovies", "ikan bilis kering", "fish"),
    ("beef-brisket", "beef brisket", "brisket lembu", "beef"),
    ("beef-mince", "minced beef", "daging lembu cincang", "beef"),
    ("broccoli", "broccoli", "brokoli", "crucifer"),
    ("brown-rice", "brown rice", "beras perang", "rice"),
    ("cabbage", "cabbage", "kubis bulat", "crucifer"),
    ("cauliflower", "cauliflower", "kubis bunga", "crucifer"),
    ("chicken-breast", "chicken breast", "dada ayam", "chicken"),
    ("chicken-egg", "chicken egg", "telur ayam", "egg"),
    ("chicken-stock", "chicken stock", "stok ayam", "stock"),
    ("chicken-thigh", "chicken thigh", "peha ayam", "chicken"),
    ("chili-sauce", "chili sauce", "sos cili", "sauce"),
    ("coconut-milk", "coconut milk", "santan kelapa", "coconut"),
    ("coconut-oil", "coconut oil", "minyak kelapa", "coconut"),
    ("condensed-milk", "sweetened condensed milk", "susu pekat manis", "dairy"),
    ("dark-soy-sauce", "dark soy sauce", "kicap pekat", "sauce"),
    ("dried-chili", "dried chili", "cili kering", "chili"),
    ("duck-egg", "duck egg", "telur itik", "egg"),
    ("evaporated-milk", "evaporated milk", "susu cair sejat", "dairy"),
    ("fish-ball", "fish ball", "bebola ikan", "fish"),
    ("flat-rice-noodles", "flat rice noodles", "kuetiau", "noodle"),
    ("fresh-milk", "fresh milk", "susu segar", "dairy"),
    ("fresh-red-chili", "fresh red chili", "cili merah segar", "chili"),
    ("garlic", "garlic", "bawang putih", "allium"),
    ("glutinous-rice", "glutinous rice", "beras pulut", "rice"),
    ("grated-coconut", "grated coconut", "kelapa parut", "coconut"),
    ("lamb-shoulder", "lamb shoulder", "bahu kambing", "lamb"),
    ("lettuce", "lettuce", "daun salad", "leaf"),
    ("light-soy-sauce", "light soy sauce", "kicap cair", "sauce"),
    ("mackerel", "mackerel", "ikan kembung", "fish"),
    ("potato", "potato", "ubi kentang", "tuber"),
    ("prawn", "prawn", "udang", "shellfish"),
    ("red-onion", "red onion", "bawang besar merah", "allium"),
    ("rice-flour", "rice flour", "tepung beras", "flour"),
    ("rice-vermicelli", "rice vermicelli", "bihun", "noodle"),
    ("salted-egg", "salted egg", "telur masin", "egg"),
    ("shallot", "shallot", "bawang merah kecil", "allium"),
    ("spinach", "spinach", "bayam", "leaf"),
    ("spring-onion", "spring onion", "daun bawang", "allium"),
    ("sweet-potato", "sweet potato", "ubi keledek", "tuber"),
    ("tempeh", "tempeh", "tempe", "soy"),
    ("tofu", "tofu", "tauhu", "soy"),
    ("tomato", "tomato", "tomato segar", "fruit-vegetable"),
    ("tomato-sauce", "tomato sauce", "sos tomato", "sauce"),
    ("water-spinach", "water spinach", "kangkong", "leaf"),
    ("white-rice", "white rice", "beras putih", "rice"),
    ("whole-chicken", "whole chicken", "ayam seekor", "chicken"),
    ("yellow-noodles", "yellow noodles", "mi kuning", "noodle"),
]
TRAIN_FRAMES = ("ContohDapur {x} pek {q}", "KebunFiksyen {x} - pack {q}",
                "DapurDemo ingredient {x}, net {q}", "BahanContoh {x} untuk masak {q}")
VAL_FRAMES = ("PasarRekaan item: {x}, saiz {q}", "DapurUjian raw ingredient {x} ({q})",
              "ContohBaru bahan {x}; bungkus {q}")


def normalize(text):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))


def sha(value):
    return hashlib.sha256(value).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def typo(value, rng):
    if len(value) < 5:
        return value + value[-1]
    index = rng.randrange(1, len(value) - 1)
    return value[:index] + value[index + 1:]


def build():
    rng = random.Random(SEED)
    families = sorted({x[3] for x in CATALOG}, key=lambda f: sha(f"{SEED}:{f}".encode()))
    heldout = set(families[:5])
    catalog = [{"id": key, "name": en, "aliases": [ms], "family": family,
                "aliasesReview": "AI_ASSISTED_DECLARATION_PENDING_BILINGUAL_REVIEW"}
               for key, en, ms, family in CATALOG]
    rows = []
    seen = set()

    def add(text, label, split, family, language, kind):
        key = normalize(text)
        if key in seen:
            return
        seen.add(key)
        rows.append({"id": "p6-" + sha(key.encode())[:20], "text": text, "label": label,
                     "split": split, "family": family, "language": language, "kind": kind,
                     "labelSource": "ORIGINAL_SYNTHETIC_DECLARATION_NOT_HUMAN_JUDGMENT"})

    for item in catalog:
        split = "validation" if item["family"] in heldout else "train"
        frames = VAL_FRAMES if split == "validation" else TRAIN_FRAMES
        en, ms = item["name"], item["aliases"][0]
        for language, name in (("en", en), ("ms", ms), ("mixed", en + " / " + ms)):
            for frame in frames:
                for kind, variant in (("product", name), ("typo", typo(name, rng))):
                    add(frame.format(x=variant, q=rng.choice(("250g", "500 g", "1 kg", "2 pieces"))),
                        item["id"], split, item["family"], language, kind)
            for mode in ("crisps flavoured with {x}", "biskut berperisa {x}", "seasoning flavour {x}"):
                add(frames[0].format(x=mode.format(x=name), q="80g"), None, split, item["family"], language, "hard-negative")
    for split, frame in (("train", TRAIN_FRAMES[-1]), ("validation", VAL_FRAMES[-1])):
        for unknown in ("unknown root", "buah durian", "dragon fruit", "serbuk pencuci", "chicken", "ayam", "milk", "susu", "rice", "beras", "egg", "telur"):
            add(frame.format(x=unknown, q="350g"), None, split, "unsupported-ambiguous", "mixed", "ambiguous-unsupported")
    dataset = {"id": "phase6-multilingual-development-v1", "seed": SEED, "catalog": catalog, "rows": rows,
               "validationTargetFamilies": sorted(heldout), "protectedDataUsed": False,
               "scope": "New synthetic product strings with disjoint target families and prompt frames; all 48 canonical candidates at validation. Fixed catalog metadata is shared; no deployment or independent accuracy claim.",
               "rights": "Original synthetic product text and AI-assisted bilingual lexical declarations for PLATERA; no retailer data, personal data or protected evaluation examples loaded."}
    validate(dataset)
    return dataset


def validate(data):
    catalog = {x["id"]: x for x in data["catalog"]}
    seen, targets = set(), {"train": set(), "validation": set()}
    groups = {"train": set(), "validation": set()}
    for row in data["rows"]:
        if row["split"] not in targets or row["labelSource"] != "ORIGINAL_SYNTHETIC_DECLARATION_NOT_HUMAN_JUDGMENT":
            raise ValueError("Only disclosed train/validation development labels are allowed")
        text = normalize(row["text"])
        if text in seen or not 1 <= len(row["text"]) <= 160:
            raise ValueError("Duplicate/oversized product name")
        seen.add(text)
        if row["label"] is not None:
            if row["label"] not in catalog:
                raise ValueError("Unknown canonical target")
            targets[row["split"]].add(row["label"])
            groups[row["split"]].add(row["family"])
    if targets["train"] & targets["validation"] or groups["train"] & groups["validation"]:
        raise ValueError("Target-family identity leakage")
    if not targets["train"] or not targets["validation"]:
        raise ValueError("Both development partitions are required")
    return {"rows": len(data["rows"]), "trainTargets": len(targets["train"]), "validationTargets": len(targets["validation"]),
            "targetFamiliesDisjoint": True, "normalizedMentionsUnique": True}


def prepare(out):
    out.mkdir(parents=True, exist_ok=False)
    data = build()
    write(out / "dataset.json", data)
    write(out / "manifest.json", {"datasetSha256": sha((out / "dataset.json").read_bytes()),
          "generatorSha256": sha(Path(__file__).read_bytes().replace(b"\r\n", b"\n")),
          "validation": validate(data), "productionActivation": "WITHHELD",
          "activationReason": "Fresh independent acceptance and academic permission pending",
          "protectedOverlapCustodianCheck": "PENDING: share only generated mention hashes with Elnamla; no protected strings or labels requested"})
    write(out / "development-mention-hashes.json", [sha(normalize(r["text"]).encode()) for r in data["rows"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.out)
    print(json.dumps(json.loads((args.out / "manifest.json").read_text(encoding="utf-8"))["validation"]))
