"""Build, freeze and audit grouped evaluation splits (EVAL-002).

Standard library only. Run from the repository root, for example:

    uv --directory ai-service run --locked python ../scripts/evaluation_data.py check
    uv --directory ai-service run --locked python ../scripts/evaluation_data.py build
    uv --directory ai-service run --locked python ../scripts/evaluation_data.py export --splits train,validation
    uv --directory ai-service run --locked python ../scripts/evaluation_data.py blind B > annotator-B.json
    uv --directory ai-service run --locked python ../scripts/evaluation_data.py labels > annotator-A.json
    uv --directory ai-service run --locked python ../scripts/evaluation_data.py agreement annotator-A.json annotator-B.json

`build` regenerates the frozen split manifest and pair files from dataset.json.
`check` regenerates in memory, fails if the committed files differ, and runs the
leakage and label audits. Test pairs are excluded from `export` unless the final,
declared evaluation explicitly asks for them.
"""
import argparse
import hashlib
import json
import random
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

SPLITS = ("train", "validation", "test")
NEAR_DUPLICATE_RATIO = 0.9
FRACTION_TOLERANCE = 0.1
ORDINARY_NEGATIVES = 2
UNKNOWN_NEGATIVES = 3
MATCHING_DIR = Path(__file__).resolve().parent.parent / "docs" / "evaluation" / "matching"
DEFAULT_DIR = MATCHING_DIR / "v0.2"
DECOY_KINDS = ("flavoured", "misleading-name", "category-difference", "unsupported-claim")


def normalise(text):
    return " ".join(re.sub(r"[^0-9a-z]+", " ", text.lower()).split())


def digest(value):
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def extended(dataset):
    """v0.2+ datasets may carry decoys and uncertainty notes; v0.1 output stays byte-identical."""
    return any(family.get("decoys") for family in dataset["families"]) or any(
        len(mention) > 2 for family in dataset["families"] for ingredient in family["ingredients"]
        for mention in ingredient["mentions"])


def items(dataset):
    """Flatten the dataset into mentions that carry their split group and label.

    A mention is [text, kind] or [text, kind, uncertaintyNote]. A family decoy is
    [text, kind, decoyFor]: a product that looks like decoyFor but is not that
    ingredient, so its label is null and it stays in its family's split.
    """
    rows = []
    for family in dataset["families"]:
        for ingredient in family["ingredients"]:
            for number, (text, kind, *note) in enumerate(ingredient["mentions"], start=1):
                rows.append({"id": f"{ingredient['id']}#{number}", "group": family["id"], "text": text,
                             "kind": kind, "label": ingredient["id"], "uncertain": note[0] if note else None})
        for number, (text, kind, decoy_for) in enumerate(family.get("decoys", []), start=1):
            rows.append({"id": f"{family['id']}~decoy#{number}", "group": family["id"], "text": text,
                         "kind": kind, "label": None, "decoyFor": decoy_for})
    for group in dataset["unknownGroups"]:
        for number, (text, kind) in enumerate(group["mentions"], start=1):
            rows.append({"id": f"{group['id']}#{number}", "group": group["id"], "text": text,
                         "kind": kind, "label": None})
    return rows


def canonicals(dataset):
    return {ingredient["id"]: (family["id"], ingredient["canonical"])
            for family in dataset["families"] for ingredient in family["ingredients"]}


def hash_order(group_ids, seed):
    return sorted(group_ids, key=lambda gid: hashlib.sha256(f"{seed}:{gid}".encode()).hexdigest())


def assign_groups(dataset):
    """Seeded, size-balanced assignment of whole groups. No group is ever divided."""
    if "assignment" in dataset:
        # A reviewed release keeps its predecessor's membership, so corrected labels cannot move a family between splits.
        fixed, groups = dataset["assignment"], [group["id"] for key in ("families", "unknownGroups") for group in dataset[key]]
        if sorted(fixed) != sorted(groups) or not set(fixed.values()) <= set(SPLITS):
            raise ValueError("assignment must place every group in one split")
        return dict(fixed)
    sizes = {}
    for row in items(dataset):
        sizes[row["group"]] = sizes.get(row["group"], 0) + 1
    seed, fractions = dataset["seed"], dataset["targetFractions"]
    families = [family["id"] for family in dataset["families"]]
    total = sum(sizes[gid] for gid in families)
    counts = dict.fromkeys(SPLITS, 0)
    assignment = {}
    for gid in hash_order(families, seed):
        split = max(SPLITS, key=lambda name: (fractions[name] * total - counts[name], -SPLITS.index(name)))
        assignment[gid] = split
        counts[split] += sizes[gid]
    for index, gid in enumerate(hash_order([group["id"] for group in dataset["unknownGroups"]], seed)):
        assignment[gid] = SPLITS[index % len(SPLITS)]
    return assignment


def build_manifest(dataset):
    assignment = assign_groups(dataset)
    rows = items(dataset)
    family_ids = {family["id"] for family in dataset["families"]}
    manifest = {"dataset": dataset["dataset"], "version": dataset["version"], "seed": dataset["seed"],
                "sourceSha256": digest(dataset),
                "method": "Whole families of lexically confusable ingredients and whole unknown groups are "
                          "assigned by seeded hash order, balancing mention counts toward targetFractions.",
                "splits": {}}
    for split in SPLITS:
        members = sorted((row for row in rows if assignment[row["group"]] == split), key=lambda row: row["id"])
        labels = {}
        for row in members:
            key = row["label"] or "UNKNOWN"
            labels[key] = labels.get(key, 0) + 1
        manifest["splits"][split] = {
            "families": sorted(gid for gid, name in assignment.items() if name == split and gid in family_ids),
            "unknownGroups": sorted(gid for gid, name in assignment.items() if name == split and gid not in family_ids),
            "mentionCount": len(members),
            "unknownCount": labels.get("UNKNOWN", 0),
            "labelCounts": dict(sorted(labels.items())),
            "mentionIds": [row["id"] for row in members],
            "sha256": digest([[row["id"], row["text"], row["label"]] for row in members]),
        }
        if extended(dataset):
            entry = manifest["splits"][split]
            entry["decoyCount"] = sum(1 for row in members if row.get("decoyFor"))
            entry["uncertainMentionIds"] = [row["id"] for row in members if row.get("uncertain")]
    return manifest


def build_pairs(dataset, manifest):
    """Mention/candidate pairs whose candidates come only from the mention's own split."""
    names = canonicals(dataset)
    by_id = {row["id"]: row for row in items(dataset)}
    pairs = {}
    for split in SPLITS:
        families = set(manifest["splits"][split]["families"])
        split_candidates = sorted(cid for cid, (family, _) in names.items() if family in families)
        rows = []
        for mention_id in manifest["splits"][split]["mentionIds"]:
            mention = by_id[mention_id]
            rng = random.Random(f"{dataset['seed']}:{split}:{mention_id}")
            if mention.get("decoyFor"):
                family = mention["group"]
                hard = [cid for cid in split_candidates if names[cid][0] == family and cid != mention["decoyFor"]]
                others = [cid for cid in split_candidates if names[cid][0] != family]
                chosen = [(mention["decoyFor"], "misleading")] + [(cid, "hard") for cid in hard]
                chosen += [(cid, "ordinary") for cid in rng.sample(others, min(ORDINARY_NEGATIVES, len(others)))]
            elif mention["label"] is None:
                chosen = [(cid, "unknown") for cid in rng.sample(split_candidates, UNKNOWN_NEGATIVES)]
            else:
                family = mention["group"]
                hard = [cid for cid in split_candidates if names[cid][0] == family and cid != mention["label"]]
                others = [cid for cid in split_candidates if names[cid][0] != family]
                chosen = [(mention["label"], None)] + [(cid, "hard") for cid in hard]
                chosen += [(cid, "ordinary") for cid in rng.sample(others, min(ORDINARY_NEGATIVES, len(others)))]
            for candidate, negative in chosen:
                rows.append({"pairId": f"{mention_id}|{candidate}", "split": split, "mentionId": mention_id,
                             "mention": mention["text"], "candidateId": candidate, "candidate": names[candidate][1],
                             "label": int(negative is None), "negativeType": negative})
        pairs[split] = rows
    return pairs


def audit(dataset, manifest, pairs):
    """Return (errors, warnings). Errors mean the splits must not be used."""
    errors, warnings = [], []
    rows = items(dataset)
    by_id = {row["id"]: row for row in rows}
    names = canonicals(dataset)
    split_of = {mid: split for split in SPLITS for mid in manifest["splits"][split]["mentionIds"]}

    if len(by_id) != len(rows):
        errors.append("Duplicate mention IDs")
    if set(split_of) != set(by_id) or sum(len(manifest["splits"][s]["mentionIds"]) for s in SPLITS) != len(rows):
        errors.append("Every mention must appear in exactly one split")

    group_splits = {}
    for mid, split in split_of.items():
        group_splits.setdefault(by_id[mid]["group"], set()).add(split)
    for group, found in sorted(group_splits.items()):
        if len(found) > 1:
            errors.append(f"Group {group} spans splits {sorted(found)}")

    for row in rows:
        if row.get("decoyFor"):
            if row["kind"] not in DECOY_KINDS:
                errors.append(f"Decoy {row['id']} has kind {row['kind']}; expected one of {', '.join(DECOY_KINDS)}")
            if names.get(row["decoyFor"], (None,))[0] != row["group"]:
                errors.append(f"Decoy {row['id']} must imitate an ingredient of its own family {row['group']}")

    seen = {}
    for row in rows:
        key = normalise(row["text"])
        if key in seen and seen[key]["label"] != row["label"]:
            errors.append(f"Label conflict: '{row['text']}' is {row['label']} and {seen[key]['label']}")
        elif key in seen:
            errors.append(f"Duplicate mention text '{row['text']}' ({seen[key]['id']}, {row['id']})")
        seen.setdefault(key, row)

    ordered = sorted(rows, key=lambda row: row["id"])
    for index, first in enumerate(ordered):
        for second in ordered[index + 1:]:
            if split_of.get(first["id"]) == split_of.get(second["id"]):
                continue
            ratio = SequenceMatcher(None, normalise(first["text"]), normalise(second["text"])).ratio()
            if ratio >= NEAR_DUPLICATE_RATIO:
                errors.append(f"Near-duplicate across splits ({ratio:.2f}): '{first['text']}' "
                              f"[{split_of[first['id']]}] vs '{second['text']}' [{split_of[second['id']]}]")

    for split in SPLITS:
        families = set(manifest["splits"][split]["families"])
        for pair in pairs[split]:
            mention = by_id[pair["mentionId"]]
            if names[pair["candidateId"]][0] not in families:
                errors.append(f"Pair {pair['pairId']} uses a candidate from another split")
            if pair["label"] != int(mention["label"] == pair["candidateId"]):
                errors.append(f"Pair {pair['pairId']} label disagrees with the mention label")
        positives = sum(pair["label"] for pair in pairs[split])
        known = manifest["splits"][split]["mentionCount"] - manifest["splits"][split]["unknownCount"]
        if positives != known:
            errors.append(f"{split}: {positives} positive pairs for {known} in-scope mentions")
        fraction = manifest["splits"][split]["mentionCount"] / len(rows)
        if abs(fraction - dataset["targetFractions"][split]) > FRACTION_TOLERANCE:
            warnings.append(f"{split} holds {fraction:.0%} of mentions (target {dataset['targetFractions'][split]:.0%})")

    tokens = {split: {token for cid, (family, name) in names.items()
                      if family in manifest["splits"][split]["families"] for token in normalise(name).split()}
              for split in SPLITS}
    for index, first in enumerate(SPLITS):
        for second in SPLITS[index + 1:]:
            shared = sorted(tokens[first] & tokens[second])
            if shared:
                warnings.append(f"Canonical tokens shared by {first}/{second} (expected lexical overlap, "
                                f"not identity leakage): {', '.join(shared)}")
    return errors, warnings


def agreement(first, second):
    """Raw agreement and Cohen's kappa for two {mentionId: label-or-null} annotations."""
    if first.keys() != second.keys():
        raise ValueError("Annotations must label the same mention IDs")
    if not first:
        raise ValueError("No annotations to compare")
    total = len(first)
    agreed = sum(first[key] == second[key] for key in first)
    observed = agreed / total
    labels = set(first.values()) | set(second.values())
    expected = sum((list(first.values()).count(label) / total) * (list(second.values()).count(label) / total)
                   for label in labels)
    kappa = 1.0 if expected == 1 else (observed - expected) / (1 - expected)
    return {"items": total, "agreed": agreed, "rawAgreement": observed, "cohenKappa": kappa,
            "disagreements": sorted(key for key in first if first[key] != second[key])}


def opaque_id(mention_id):
    """Mention IDs name their ingredient, so annotators see only this hash."""
    return "m-" + digest(["mention", mention_id])[:12]


def blind_sheet(dataset, annotator):
    """Mentions and vocabulary without any labels, in a label-independent order."""
    rows = sorted(items(dataset), key=lambda row: opaque_id(row["id"]))
    return {"annotator": annotator, "dataset": dataset["dataset"], "version": dataset["version"],
            "instructions": "Follow docs/evaluation/matching/ANNOTATION_GUIDELINES.md. For each mention set "
                            "labels[id] to one vocabulary id, or null when no vocabulary entry is the same "
                            "ingredient; explain any uncertain choice in notes[id]. Do not consult dataset.json "
                            "or other annotators.",
            "vocabulary": dict(sorted((cid, name) for cid, (_, name) in canonicals(dataset).items())),
            "mentions": [{"id": opaque_id(row["id"]), "text": row["text"]} for row in rows],
            "labels": {}, "notes": {}}


def current_labels(dataset):
    """The dataset's own labels (annotator A) keyed by opaque ID, for comparison with a blind sheet."""
    return {"annotator": dataset["annotation"]["annotator"],
            "labels": dict(sorted((opaque_id(row["id"]), row["label"]) for row in items(dataset)))}


def render(value):
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def render_pairs(rows):
    return "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows)


def outputs(directory):
    dataset = json.loads((directory / "dataset.json").read_text(encoding="utf-8"))
    manifest = build_manifest(dataset)
    pairs = build_pairs(dataset, manifest)
    files = {"splits.json": render(manifest)}
    files.update({f"pairs-{split}.jsonl": render_pairs(pairs[split]) for split in SPLITS})
    return dataset, manifest, pairs, files


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build")
    commands.add_parser("check")
    blind = commands.add_parser("blind", help="unlabelled sheet for an independent annotator")
    blind.add_argument("annotator")
    commands.add_parser("labels", help="the dataset's labels keyed like a blind sheet")
    export = commands.add_parser("export")
    export.add_argument("--splits", default="train,validation")
    export.add_argument("--include-test-for-final-evaluation", action="store_true")
    compare = commands.add_parser("agreement")
    compare.add_argument("first", type=Path)
    compare.add_argument("second", type=Path)
    args = parser.parse_args(argv)

    if args.command == "agreement":
        load = lambda path: json.loads(path.read_text(encoding="utf-8"))["labels"]
        print(render(agreement(load(args.first), load(args.second))), end="")
        return 0

    dataset, manifest, pairs, files = outputs(args.dir)
    if args.command in ("blind", "labels"):
        sheet = blind_sheet(dataset, args.annotator) if args.command == "blind" else current_labels(dataset)
        print(render(sheet), end="")
        return 0
    if args.command == "export":
        chosen = [name.strip() for name in args.splits.split(",") if name.strip()]
        if any(name not in SPLITS for name in chosen):
            parser.error(f"Splits must be among {', '.join(SPLITS)}")
        if "test" in chosen and not args.include_test_for_final_evaluation:
            parser.error("Test pairs are held out; pass --include-test-for-final-evaluation only for the "
                         "declared final run")
        sys.stdout.write("".join(render_pairs(pairs[name]) for name in chosen))
        return 0

    errors, warnings = audit(dataset, manifest, pairs)
    if args.command == "build":
        for name, content in files.items():
            (args.dir / name).write_text(content, encoding="utf-8", newline="\n")
    else:
        for name, content in files.items():
            path = args.dir / name
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                errors.append(f"{name} differs from a fresh build; run `build` and review the diff")
    for split in SPLITS:
        info = manifest["splits"][split]
        print(f"{split}: {info['mentionCount']} mentions ({info['unknownCount']} unknown), "
              f"{len(pairs[split])} pairs, families={','.join(info['families'])}, sha256={info['sha256'][:12]}")
    for warning in warnings:
        print(f"WARNING {warning}")
    for error in errors:
        print(f"ERROR {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
