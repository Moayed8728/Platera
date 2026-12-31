"""Conservative identity supervision and group auditing for the combined study."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re

from rapidfuzz.fuzz import ratio

from combined_data import COUNTS, HERE, ONTOLOGY, read_rows
from audit import load_history
from label_development import digest, output_csv, write
from off_release import Components, barcode, lexical_blocks
from rules import DISTINCT_FORM, FLAVORED, Labeler, read_rules, unpack


FIELDS = ("id", "partition", "role", "group", "corpus", "source", "text", "language", "decision", "concept",
          "evidence", "alternatives", "origin", "acquisition_stratum")
OFF_CODE = re.compile(r"^Open .+ Facts$")
PREPARED = re.compile(r"\b(?:chips?|soup mix|cereal bar|gummies|soft drink|pet food|ice cream|filled biscuits|"
                      r"puffed snack|drinkable yoghurt|milkshake|smoothie|dish of|plat cuisine|biscuits aperitifs)\b")
TYPE_OUTSIDE = {"en:snacks", "en:biscuits", "en:frozen-desserts", "en:confectioneries", "en:protein-bars",
                "en:protein-powders", "en:dietary-supplements", "en:chocolate-candies", "en:sweetened-beverages",
                "en:instant-noodles", "en:frozen-pizzas", "en:sodas", "en:meals-with-chicken"}
VARIATIONS = {
    "ginger": ["halia fresh", "halia segar utk masak"], "ground-ginger": ["ground halia", "halia powder sachet"],
    "garlic": ["bawang putih fresh", "bawang putih utk tumis"], "garlic-powder": ["serbuk garlic", "garlic powder utk masak"],
    "chicken-breast": ["dada ayam fresh", "chicken breast potong"], "chicken-egg": ["telur ayam fresh", "fresh telur ayam"],
    "coconut-milk": ["santan kelapa unsweetened", "coconut milk asli"], "canned-tomato": ["tomato canned whole", "tomato dalam tin plain"],
    "white-rice": ["beras putih plain"], "brown-rice": ["beras perang organic"],
    "wheat-flour": ["tepung gandum plain"],
    "tofu": ["tauhu firm", "firm tauhu tanpa perisa"], "dried-shrimp": ["udang kering plain", "dried udang"],
    "rice-flour": ["tepung beras plain"], "turmeric-powder": ["turmeric serbuk", "serbuk kunyit plain"],
    "black-pepper": ["lada hitam whole"], "soy-sauce-light": ["light kicap", "kicap cair plain"],
}
ASK_FIXTURES = (
    "meat, cut not specified", "ikan segar, jenis belum pasti", "rice for cooking, any type?", "tepung biasa jenis apa",
    "which milk, susu segar", "telur biasa jenis tak pasti", "plain cooking oil, what sort", "minyak masak jenis tak pasti",
    "whole pepper, which kind?", "cheese, any kind", "mixed names: tofu or tempeh",
    "white rice or beras basmati", "dada ayam or chicken thighs", "fresh ginger or ground ginger",
    "garlic cloves or garlic powder", "santan kelapa atau susu lembu", "flour, flour type unclear",
    "ikan salmon atau trout", "fresh basil or dried basil", "the mustard, yellow or Dijon?",
)


def fold_group(value):
    number = int.from_bytes(hashlib.blake2b(value.encode(), digest_size=8, person=b"platera-v1").digest(), "little") % 100
    return "calibration" if number < 10 else "selection" if number < 20 else "fit"


def canonical_table(legacy):
    seed = read_rules(ONTOLOGY/"concepts.psv", legacy)
    proposals = read_rules(HERE/"proposals.psv")
    return seed | {key: value for key, value in proposals.items() if key not in seed}, set(seed)


def unique_category(labeler, row):
    for raw in reversed(row["category"].split(",")):
        if raw.startswith("en:"):
            options = labeler.tags.get(raw[3:], ())
            if len(options) == 1:
                return next(iter(options))
    return None


def adjudicate(row, labeler):
    original = row["text"]
    verdict = labeler.decide({"product_name": original, "category": row["category"], "brand": row["brand"]})
    language = verdict.language
    hint = row["language_hint"]
    if hint in {"ms", "ms-en", "id", "ms-id-shared"} or (language == "und" and re.fullmatch("[a-z]{2}", hint)):
        language = hint
    if verdict.outcome != "QUARANTINE":
        return verdict.outcome, verdict.canonical, verdict.reason, verdict.alternatives, language
    title = unpack(original)
    if row["identity_tag"] in TYPE_OUTSIDE and (PREPARED.search(title) or FLAVORED.search(title)):
        return "NO_MATCH", None, "explicit-prepared-product-title-and-taxonomy", verdict.alternatives, language
    if verdict.reason in {"title-category-disagree", "contradictory-nonfood-title-food-category",
                          "nonfood-category-versus-bare-ingredient-title", "ingredient-title-versus-prepared-product-category",
                          "animal-ingredient-versus-analogue-title", "unregistered-or-conflicting-product-form",
                          "brand-trimming-may-hide-product-identity", "alias-collision"}:
        return "QUARANTINE", None, verdict.reason, verdict.alternatives, language
    if PREPARED.search(title) or FLAVORED.search(title) or DISTINCT_FORM.search(title):
        return "QUARANTINE", None, verdict.reason, verdict.alternatives, language
    category = unique_category(labeler, row)
    if category and len(title) >= 6:
        signals = [row["generic"], *(text for _, text in row["alternatives"])]
        secondary = {v.canonical for text in signals if text and len(text) <= 330
                     if (v := labeler.decide({"product_name": text})).outcome == "MATCH"}
        if secondary == {category} and set(verdict.alternatives) <= {category}:
            return "VERIFY", category, "specific-taxonomy-plus-secondary-name", (), language
    return "QUARANTINE", None, verdict.reason, verdict.alternatives, language


def identity_fingerprints(row):
    title = unpack(row["text"])
    keys = {("id", row["id"]), ("group", row["group"])}
    if title:
        keys.add(("title", title))
        if len(title.split()) >= 2:
            keys.add(("family", " ".join(sorted(title.split()))))
    code = row["code"].strip()
    if code and code.lower() not in {"null", "none", "nan", "0"}:
        keys.add(("product", row["source"] + ":" + code))
        if OFF_CODE.fullmatch(row["source"]) and barcode(code):
            keys.add(("gtin", barcode(code)))
    for _, text in row["alternatives"]:
        alternate = unpack(text)
        if len(alternate.split()) >= 2:
            keys.add(("title", alternate))
            keys.add(("family", " ".join(sorted(alternate.split()))))
    return keys, title


class FamilyAudit:
    def __init__(self):
        self.graph, self.index = Components(), {}
        self.blocks = defaultdict(set)
        self.skipped = 0

    def add(self, row):
        keys, title = identity_fingerprints(row)
        node = self.graph.new(0)
        for key in sorted(keys):
            self.graph.connect(node, self.index.setdefault(key, node))
        for block in lexical_blocks(title):
            self.blocks[block].add(title)
        return node, title

    def hits(self, row):
        keys, title = identity_fingerprints(row)
        matches = {key[0] for key in keys if key in self.index}
        if not matches:
            for key in lexical_blocks(title):
                peers = self.blocks.get(key, ())
                if len(peers) > 128:
                    self.skipped += 1
                    continue
                if any(abs(len(t)-len(title)) <= 4 and ratio(t, title, score_cutoff=96) >= 96 for t in peers):
                    matches.add("possible-near-title")
        return matches


def scan(root, part, labeler, training=None, history=()):
    groups = FamilyAudit()
    records, flags, hit_groups = [], Counter(), set()
    for n, row in enumerate(read_rows(root, part), 1):
        i, title = groups.add(row)
        decision, concept, evidence, alternatives, language = adjudicate(row, labeler)
        records.append((i, title, {"id": row["id"], "partition": part, "group": row["group"], "corpus": row["corpus"],
                                  "source": row["source"], "text": row["text"], "language": language,
                                  "decision": decision, "concept": concept or "", "evidence": evidence,
                                  "alternatives": "|".join(alternatives), "origin": "observed",
                                  "acquisition_stratum": row["selection"]}))
        if training is not None:
            overlaps = training.hits(row)
            if title in history:
                overlaps.add("prior-development-title")
            if overlaps:
                hit_groups.add(i)
                flags.update(overlaps)
        if n % 100000 == 0:
            print(f"{part}: classified {n:,} input records", flush=True)
    if len(records) != sum(v[part] for v in COUNTS.values()):
        raise ValueError("Partition row accounting changed")
    excluded = {groups.graph.root(i) for i in hit_groups}
    by_title = defaultdict(list)
    for i, title, record in records:
        by_title[title].append((i, record["decision"], record["concept"]))
    losers = set()
    qualified = {"MATCH", "NO_MATCH", "ASK", "VERIFY"}
    for peers in by_title.values():
        if len(peers) < 2:
            continue
        usable = [(i, d, c) for i, d, c in peers if d in qualified]
        identifying = {("MATCH" if d=="VERIFY" else d, c) for _, d, c in usable}
        first = min(usable, key=lambda item: (item[1]=="VERIFY", item[0]))[0] if usable and len(identifying)==1 else -1
        losers.update(i for i, _, _ in peers if i != first)
    for i, title, record in records:
        node = groups.graph.root(i)
        record["group"] = f"{part}-{node}"
        record["role"] = fold_group(record["group"]) if part == "train" else "final-development"
        if node in excluded or i in losers:
            reason = "overlap-with-training-or-prior-development-group" if node in excluded else "duplicate-or-conflicting-title"
            record.update(decision="QUARANTINE", concept="", evidence=reason, alternatives="")
    return [item[2] for item in records], groups, dict(flags)


def freeze(ontology, rows, seed):
    evidence = defaultdict(set)
    for row in rows:
        if row["decision"] == "MATCH" and row["role"] == "fit":
            evidence[row["concept"]].add(row["group"])
    return {key: item | {"status": "supported" if len(evidence[key]) >= 3 else "insufficient-fit-evidence",
                         "fit_groups": len(evidence[key]), "legacy_registry": key in seed}
            for key, item in ontology.items() if key in seed or evidence[key]}


def enforce(rows, ontology):
    supported = {key for key, item in ontology.items() if item["status"] == "supported"}
    for row in rows:
        if row["decision"] in {"MATCH", "VERIFY"} and row["concept"] not in supported:
            row.update(decision="QUARANTINE", concept="", evidence="not-supported-in-fitting-groups")
        if row["decision"] == "ASK":
            options = supported.intersection(row["alternatives"].split("|"))
            if len(options) < 2:
                row.update(decision="QUARANTINE", concept="", evidence="insufficient-active-alternatives")
            else:
                row["alternatives"] = "|".join(sorted(options))


def augment(rows, ontology):
    known = {unpack(r["text"]) for r in rows}
    parents = {}
    for row in rows:
        if row["role"] == "fit" and row["decision"] == "MATCH":
            parents.setdefault(row["concept"], row)
    generated = []
    for key, parent in parents.items():
        item = ontology[key]
        forms = [(lang, text) for lang in ("ms", "id") for text in item["aliases"].get(lang, ())[:2]]
        forms += [("ms-en", text) for text in VARIATIONS.get(key, ())]
        for lang, text in forms:
            identity = unpack(text)
            if identity in known:
                continue
            known.add(identity)
            generated.append(parent | {"id": "aug-" + str(len(generated)), "text": text, "language": lang,
                                       "origin": "AI-authored-augmentation", "evidence": "registered-alias-or-curated-code-switch",
                                       "source": "authored", "acquisition_stratum": ""})
    for text in ASK_FIXTURES:
        if unpack(text) not in known:
            generated.append(dict.fromkeys(FIELDS, "") | {"id": "ask-" + str(len(generated)), "partition": "train",
                              "role": "fit", "group": "authored-ask-" + str(len(generated)), "corpus": "authored",
                              "source": "authored", "text": text, "language": "ms-en" if any(
                                  token in unpack(text).split() for token in ("ikan","susu","telur","jenis","atau","beras","kicap")) else "en",
                              "decision": "ASK", "origin": "AI-authored-augmentation",
                              "evidence": "curated-underspecification-or-alternatives"})
    return generated


def count(rows):
    by_role, by_source, by_language, by_concept, reasons = (defaultdict(Counter) for _ in range(5))
    for row in rows:
        for store, key in ((by_role, "role"), (by_source, "source"), (by_language, "language"),
                           (by_concept, "concept"), (reasons, "evidence")):
            store[row[key]][row["decision"]] += 1
    return {"outcomes": Counter(row["decision"] for row in rows), "by_role": by_role,
            "by_source": by_source, "by_language": by_language, "by_concept": by_concept, "evidence": reasons}


def build(args):
    args.out.mkdir(parents=True)
    ontology, seeds = canonical_table(args.legacy_catalog)
    labeler = Labeler(ontology)
    training, history_index, _ = scan(args.data, "train", labeler)
    concepts = freeze(ontology, training, seeds)
    enforce(training, concepts)
    aug = augment(training, concepts)
    output_csv(args.out/"train-stage.csv", FIELDS, [*training, *aug])
    write(args.out/"ontology.json", {"version": "combined-v1", "frozen_from": "sanitized fit groups",
                                    "concepts": list(concepts.values())})
    frozen = digest(args.out/"ontology.json")
    print(f"Training-frozen ontology {sum(c['status']=='supported' for c in concepts.values())} supported / "
          f"{len(concepts)} registered. Train outcomes {count(training)['outcomes']}.", flush=True)
    prior, _, receipts = load_history(args.history)
    prior.update(unpack(row["text"]) for row in aug)
    valid, _, overlaps = scan(args.data, "validation", labeler, history_index, prior)
    enforce(valid, concepts)
    output_csv(args.out/"validation-stage.csv", FIELDS, valid)
    if frozen != digest(args.out/"ontology.json"):
        raise RuntimeError("Ontology changed during validation labeling")
    write(args.out/"label-stage.json", {"ontology_sha256": frozen, "development_input": json.loads(
        (args.data/"verified.json").read_bytes()), "ontology_before_validation": True,
        "training": count(training), "validation": count(valid), "generated_fit_only": count(aug),
        "validation_overlap_signals": overlaps, "oversized_near_title_block_lookups": history_index.skipped,
        "prior_development_receipts": receipts,
        "stage_sha256": {name: digest(args.out/name) for name in ("train-stage.csv","validation-stage.csv")}})
    print(f"Validation stage outcomes {count(valid)['outcomes']}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--legacy-catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--history", type=Path, action="append", default=[])
    csv.field_size_limit(10_000_000)
    build(parser.parse_args())
