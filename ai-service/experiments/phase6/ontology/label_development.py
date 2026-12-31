"""Freeze a recognition ontology from training and label the provided development splits."""

import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import asdict
import hashlib
import itertools
import json
from pathlib import Path
import shutil

from audit import AuditIndex, keys, load_history
from rules import Labeler, VERSION, Verdict, read_rules


PACKAGE = "PLATERA_six_sources_development"
EXPECTED = {"train": 236840, "validation": 33835}
DIR = Path(__file__).resolve().parent
MIN_PRODUCT_GROUPS = 2
LICENSES = {
    "Open Food Facts": "ODbL source; derivative terms review",
    "Open Beauty Facts": "Open Facts source; snapshot terms verification pending",
    "Open Pet Food Facts": "Open Facts source; snapshot terms verification pending",
    "Open Products Facts": "Open Facts source; snapshot terms verification pending",
    "PriceCatcher": "Publisher catalogue CC BY 4.0; snapshot attribution required",
    "Azerbaijani supermarket": "Exact dataset publisher and redistribution terms unverified",
}
ROW_FIELDS = ("record_id", "group_id", "source", "source_id", "product_name", "brand", "quantity", "category")
OUTPUT_FIELDS = ("record_id", "group_id", "source", "source_id", "product_name", "decision", "canonical_id",
                 "evidence", "confidence_tier", "related_candidates", "language", "language_evidence",
                 "duplicate_flags", "source_terms", "metadata_needed")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, data):
    part = path.with_suffix(path.suffix + ".partial")
    part.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    part.replace(path)


def source_file(root, partition):
    if partition not in EXPECTED or root.name != PACKAGE:
        raise ValueError("Only the supplied train.csv and validation.csv development files are supported")
    path = root / f"{partition}.csv"
    if path.is_symlink() or path.resolve(strict=True).parent != root.resolve(strict=True):
        raise ValueError("The development file must be located inside the supplied directory")
    return path


def stage(root, partition, checkpoint, labeler, expected_sha):
    source = source_file(root, partition)
    sha = digest(source)
    if sha != expected_sha:
        raise ValueError(f"Supplied {partition} checksum disagrees with the source split audit")
    path = checkpoint / f"{partition}.jsonl"
    if path.is_file():
        return path, sha
    count = 0
    part = path.with_suffix(".partial")
    with source.open(encoding="utf-8-sig", newline="") as stream, part.open("w", encoding="utf-8", newline="\n") as target:
        rows = csv.DictReader(stream)
        if not set(ROW_FIELDS) <= set(rows.fieldnames or []):
            raise ValueError(f"{partition} source schema differs")
        for count, row in enumerate(rows, 1):
            if None in row or any(row[field] is None for field in ROW_FIELDS):
                raise ValueError(f"Malformed {partition} record {count}")
            selected = {key: row[key] for key in ROW_FIELDS}
            if not selected["group_id"] or not selected["record_id"] or selected["source"] not in LICENSES:
                raise ValueError(f"Invalid source identity at {partition} row {count}")
            target.write(json.dumps([selected, asdict(labeler.decide(selected))], separators=(",", ":"), ensure_ascii=False) + "\n")
            if count % 40000 == 0:
                print(f"{partition}: classified {count:,} rows", flush=True)
    if count != EXPECTED[partition]:
        raise ValueError(f"{partition}: expected {EXPECTED[partition]:,} rows, read {count:,}")
    part.replace(path)
    return path, sha


def cached(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row, record = json.loads(line)
            yield row, Verdict(**(record | {"alternatives": tuple(record["alternatives"])}))


def freeze_from_training(checkpoint, concepts):
    group_support = defaultdict(set)
    sources = defaultdict(Counter)
    evidence = defaultdict(Counter)
    seen = set()
    for row, verdict in cached(checkpoint):
        title = keys(row)["quantity-folded-title"]
        if verdict.outcome == "MATCH" and title not in seen:
            key = verdict.canonical
            group_support[key].add(row["group_id"])
            sources[key][row["source"]] += 1
            evidence[key][verdict.reason] += 1
        seen.add(title)
    result = {}
    for key, item in concepts.items():
        groups = len(group_support[key])
        if not groups and not item["previous_48_id"]:
            continue
        status = "supported" if groups >= MIN_PRODUCT_GROUPS else "training-singleton" if groups else "legacy-unobserved"
        result[key] = item | {"status": status, "training_product_groups": groups,
                             "training_source_evidence": dict(sources[key]), "training_rule_evidence": dict(evidence[key])}
    return result


def output_csv(path, fields, rows):
    part = path.with_suffix(path.suffix + ".partial")
    with part.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    part.replace(path)


def export_ontology(out, ontology, train_sha, rule_sha):
    write(out / "ontology.json", {"version": VERSION, "discovery_partition": "train", "training_sha256": train_sha,
                                 "rule_table_sha256": rule_sha, "minimum_product_groups": MIN_PRODUCT_GROUPS,
                                 "concepts": list(ontology.values())})
    fields = ("id", "concept_uuid", "canonical_name", "hierarchy", "status", "previous_48_id", "backend_fixture_uuid",
              "training_product_groups", "recognition_only")
    output_csv(out / "ontology.csv", fields,
               [{k: item[k] for k in fields} | {"hierarchy": "/".join(item["hierarchy"])} for item in ontology.values()])
    aliases = [{"canonical_id": key, "language_hint": lang, "alias": alias, "status": item["status"],
                "provenance": "curated-ontology-rule-or-previous-48-catalogue"}
               for key, item in ontology.items() for lang, values in item["aliases"].items() for alias in values]
    output_csv(out / "aliases.csv", ("canonical_id", "language_hint", "alias", "status", "provenance"), aliases)
    write(out / "aliases.json", aliases)


def finalized_rows(partition, checkpoint, ontology, train_audit, own_seen, stats, per_class, sample):
    active = {key for key, item in ontology.items() if item["status"] == "supported"}
    for row, verdict in cached(checkpoint):
        values = keys(row)
        flags = train_audit.earlier_development(values)
        if partition == "validation":
            flags |= {f"train-{key}" for key in train_audit.exact_hits(values)}
            if "historical-title" not in flags and train_audit.historical_near(values["quantity-folded-title"]):
                flags.add("possible-historical-near-title")
            if not any(flag.startswith("train-") for flag in flags):
                flags |= train_audit.potential(row, verdict)
        elif partition == "train":
            train_audit.add(row, values, verdict)
        within_partition = values["quantity-folded-title"] in own_seen
        if within_partition:
            flags.add("duplicate-quantity-folded-title-within-partition")
        own_seen.add(values["quantity-folded-title"])
        outcome, reason, tier, canonical = verdict.outcome, verdict.reason, verdict.strength, verdict.canonical
        previously_exposed_validation = bool(flags) and partition == "validation"
        if previously_exposed_validation or within_partition:
            outcome, reason, tier, canonical = "QUARANTINE", "development-overlap-review", "review", None
        elif outcome == "MATCH" and canonical not in active:
            outcome, reason, tier, canonical = "QUARANTINE", "insufficient-training-product-support", "review", None
        elif outcome == "ASK" and len(active.intersection(verdict.alternatives)) < 2:
            outcome, reason, tier = "QUARANTINE", "ambiguity-with-insufficient-alternative-support", "review"
        candidates = set(verdict.alternatives) | ({verdict.canonical} if verdict.canonical else set())
        if outcome == "ASK":
            candidates &= active
        stats["decisions"][outcome] += 1
        stats["by_source"][row["source"]][outcome] += 1
        stats["by_language"][verdict.language][outcome] += 1
        stats["reasons"][reason] += 1
        stats["tiers"][tier] += 1
        stats["overlap_flags"].update(flags)
        if canonical:
            per_class[canonical][outcome] += 1
        for key in candidates - {canonical}:
            if key in ontology:
                per_class[key][f"{outcome}_RELATED"] += 1
        rec = {k:row[k] for k in OUTPUT_FIELDS if k in row} | {
            "decision": outcome, "canonical_id": canonical, "evidence": reason, "confidence_tier": tier,
            "related_candidates": "|".join(sorted(candidates - {canonical})), "language": verdict.language,
            "language_evidence": verdict.language_evidence, "duplicate_flags": "|".join(sorted(flags)),
            "source_terms": LICENSES[row["source"]], "metadata_needed": tier in {"source-taxonomy", "title+category"},
        }
        if partition == "train":
            sample.observe(rec)
        yield rec


class Samples:
    def __init__(self):
        self.slots = defaultdict(list)

    def observe(self, row):
        # A stable, non cherry-picked sample, with rare evidence strata retained.
        key = (row["decision"], row["evidence"], row["source"])
        priority = int(hashlib.sha256(("platera-audit:" + row["record_id"]).encode()).hexdigest()[:10], 16)
        group = self.slots[key]
        if len(group) < 5 or priority < group[-1][0]:
            group.append((priority, row))
            group.sort(key=lambda pair: pair[0])
            del group[5:]

    def write(self, path):
        rows = (item | {"review_decision": "", "review_note": ""} for group in self.slots.values() for _, item in group)
        output_csv(path, (*OUTPUT_FIELDS, "review_decision", "review_note"), rows)


def split_outputs(out, partition, rows):
    labels_path, quarantine_path = (out / f"{partition}-{suffix}.csv" for suffix in ("labeled", "quarantine"))
    first, second = (path.with_suffix(".partial") for path in (labels_path, quarantine_path))
    with first.open("w", newline="", encoding="utf-8") as eligible, second.open("w", newline="", encoding="utf-8") as refused:
        writers = [csv.DictWriter(target, fieldnames=OUTPUT_FIELDS) for target in (eligible, refused)]
        for writer in writers:
            writer.writeheader()
        for row in rows:
            writers[row["decision"] == "QUARANTINE"].writerow(row)
    first.replace(labels_path)
    second.replace(quarantine_path)


def build(args):
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    if (out / "manifest.json").exists():
        raise FileExistsError("Use a new directory to preserve a completed labeling run")
    checkpoint = out / ".checkpoints"
    checkpoint.mkdir(exist_ok=True)
    if args.data_dir.name != PACKAGE:
        raise ValueError("Expected the named six-source development-only folder")
    split = json.loads((args.data_dir / "split_audit.json").read_bytes())
    policy = {p.name: digest(p) for p in sorted(DIR.glob("*.py")) if p.name in {"rules.py","audit.py","label_development.py"}}
    rules_hash = digest(args.concepts)
    expected_inputs = {partition: split["file_sha256"][partition] for partition in EXPECTED}
    signature = {"policy": policy, "rules": rules_hash, "catalog": digest(args.legacy_catalog),
                 "expected_input_sha256": expected_inputs,
                 "prior_development": {p.name: digest(p) for p in args.prior_development}}
    config = checkpoint / "configuration.json"
    if config.exists() and json.loads(config.read_bytes()) != signature:
        raise ValueError("Use a new run directory after policy or provenance changes")
    write(config, signature)
    concepts = read_rules(args.concepts, args.legacy_catalog)
    labeler = Labeler(concepts)
    name_lookup, id_lookup, earlier = load_history(args.prior_development)
    audit = AuditIndex(name_lookup, id_lookup)
    train_checkpoint, train_sha = stage(args.data_dir, "train", checkpoint, labeler, expected_inputs["train"])
    ontology = freeze_from_training(train_checkpoint, concepts)
    export_ontology(out, ontology, train_sha, rules_hash)
    ontology_sha = digest(out/"ontology.json")
    print(f"Frozen from training: {len(ontology)} observed or legacy, "
          f"{sum(item['status']=='supported' for item in ontology.values())} supported", flush=True)
    sample = Samples()
    summaries = {}
    counts_by_class = defaultdict(dict)
    input_digests = {"train": train_sha}
    for partition in (("train",) if args.train_only else ("train", "validation")):
        if partition == "validation":
            path, sha = stage(args.data_dir, partition, checkpoint, labeler, expected_inputs["validation"])
            input_digests[partition] = sha
        else:
            path = train_checkpoint
        stats = {"decisions": Counter(), "by_source": defaultdict(Counter), "by_language": defaultdict(Counter),
                 "reasons": Counter(), "tiers": Counter(), "overlap_flags": Counter()}
        per_class = defaultdict(Counter)
        split_outputs(out, partition, finalized_rows(partition, path, ontology, audit, set(), stats, per_class, sample))
        if sum(stats["decisions"].values()) != EXPECTED[partition] or digest(out/"ontology.json") != ontology_sha:
            raise RuntimeError("Partition counts or frozen ontology changed")
        summaries[partition] = stats
        for cid in ontology:
            counts_by_class[cid][partition] = per_class[cid]
        print(f"{partition}: {dict(stats['decisions'])}", flush=True)
    sample.write(out/"training-review-worklist.csv")
    fields = ("canonical_id", "canonical_name", "status", "split", "positive", "negative_related",
              "ambiguous_related", "quarantine_related")
    output_csv(out/"ingredient-coverage.csv", fields, (
        {"canonical_id": cid, "canonical_name": item["canonical_name"], "status": item["status"], "split": partition,
         "positive": counts_by_class[cid][partition]["MATCH"], "negative_related": counts_by_class[cid][partition]["NO_MATCH_RELATED"],
         "ambiguous_related": counts_by_class[cid][partition]["ASK_RELATED"],
         "quarantine_related": counts_by_class[cid][partition]["QUARANTINE_RELATED"]}
        for cid,item in ontology.items() for partition in summaries))
    write(out/"distribution.json", summaries)
    shutil.copyfile(args.concepts, out/"frozen-concept-rules.psv")
    shutil.copyfile(DIR/"rules.py", out/"frozen-labeler.py")
    write(out/"legacy-48-catalog.json", {"catalog": json.loads(args.legacy_catalog.read_bytes())["catalog"]})
    if args.specification:
        shutil.copyfile(args.specification, out/"LABELING-SPEC.md")
    write(out/"manifest.json", {"version": VERSION, "scope": "TRAINING_AND_VALIDATION_DEVELOPMENT_ONLY",
          "input_sha256": input_digests, "ontology_frozen_before_validation_sha256": ontology_sha,
          "prior_development": earlier, "prior_development_unique_title_keys": len(name_lookup),
          "prior_development_unique_barcodes": len(id_lookup), "dataset_policy": signature,
          "discovery_status_counts": Counter(item["status"] for item in ontology.values()),
          "legacy_ids_preserved": sum(item["previous_48_id"] is not None for item in ontology.values()),
          "sources_and_terms": LICENSES, "audit_limits": dict(audit.statistics),
          "artifact_sha256": {p.name:digest(p) for p in sorted(out.iterdir()) if p.is_file()},
          "training_performed": False, "independent_label_confirmation": False,
          "readiness": "DEVELOPMENT_WEAK_LABELS_PENDING_REVIEW"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--legacy-catalog", type=Path, required=True)
    parser.add_argument("--prior-development", type=Path, action="append", default=[])
    parser.add_argument("--concepts", type=Path, default=DIR/"concepts.psv")
    parser.add_argument("--specification", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--train-only", action="store_true")
    build(parser.parse_args())
