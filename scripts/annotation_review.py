"""Check, compare and release human annotations of the matching dataset (EVAL-002).

Standard library only. Steps and responsibilities: docs/evaluation/matching/HUMAN_REVIEW.md.

    python scripts/annotation_review.py status  C:/Platera-review/annotator-A
    python scripts/annotation_review.py status  labels-omar-qaid.json
    python scripts/annotation_review.py import  labels-omar-qaid.json --out C:/Platera-review/B-complete.json
    python scripts/annotation_review.py compare A-complete.json B-complete.json --out C:/Platera-review/comparison
    python scripts/annotation_review.py release --review C:/Platera-review/comparison --version 0.3.0 \
        --out docs/evaluation/matching/v0.3

`status` reports unfinished rows in a CSV folder or in a file downloaded from the browser page. `import` converts a
finished download. `compare` measures agreement and writes the adjudication sheet and a blank attestation.
`release` builds a new dataset version from them and never edits an existing one. No command fills in a label, a
decision or an attestation, and no command can prove that a human did the work.
"""
import argparse
import copy
import csv
import datetime
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluation_data as ed  # noqa: E402

GUIDELINES = ed.MATCHING_DIR / "ANNOTATION_GUIDELINES.md"
SHEET_FIELDS = ["id", "mention", "label", "uncertain", "notes"]
DECISION_FIELDS = ["id", "mention", "reason", "labelA", "noteA", "labelB", "noteB",
                   "decision", "kind", "rationale", "adjudicator", "date"]
DECIDED = ("decision", "rationale", "adjudicator", "date")


def read_csv(path, fields):
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != fields:
                raise ValueError(f"{path.name}: the columns must be {', '.join(fields)}. In Excel, save as "
                                 "'CSV UTF-8 (Comma delimited)'")
            return [{key: (row[key] or "").strip() for key in fields} for row in reader]
    except UnicodeDecodeError:
        raise ValueError(f"{path.name}: not UTF-8. In Excel, save as 'CSV UTF-8 (Comma delimited)'") from None


# ---------------------------------------------------------------- status

def status(package):
    """Return (progress lines, problems). Labels are never repeated, so the output is safe to share."""
    template = json.loads((package / "blind-template.json").read_text(encoding="utf-8"))
    expected = {row["id"]: row["text"] for row in template["mentions"]}
    lines, problems, seen, done = [], [], set(), 0
    for path in sorted(package.glob("batch-*.csv")):
        finished = 0
        rows = read_csv(path, SHEET_FIELDS)
        for number, row in enumerate(rows, start=2):
            where = f"{path.name} row {number} ({row['mention']})"
            if row["id"] not in expected or row["mention"] != expected[row["id"]]:
                problems.append(f"{where}: the id or mention was changed; restore the original text")
            elif row["id"] in seen:
                problems.append(f"{where}: duplicate row")
            elif not row["label"]:
                problems.append(f"{where}: no label yet; use a vocabulary id or null")
            elif row["label"] != "null" and row["label"] not in template["vocabulary"]:
                problems.append(f"{where}: '{row['label']}' is not in vocabulary.csv")
            elif row["uncertain"].lower() not in ("yes", "no"):
                problems.append(f"{where}: uncertain must be yes or no")
            elif row["uncertain"].lower() == "yes" and not row["notes"]:
                problems.append(f"{where}: explain the uncertainty in notes")
            else:
                finished += 1
            seen.add(row["id"])
        done += finished
        lines.append(f"{path.name}: {finished}/{len(rows)} finished")
    missing = len(expected.keys() - seen)
    if missing:
        problems.append(f"{missing} mentions are missing from the batch files")
    lines.append(f"Total: {done}/{len(expected)} finished")
    return lines, problems


# ---------------------------------------------------------------- browser page

def browser_problems(sheet, dataset):
    """Check a file saved by the browser labelling page. Returns (finished, problems)."""
    if set(sheet) != {"annotator", "dataset", "version", "labels", "notes"}:
        raise ValueError("Not a file from the browser page's 'Download my answers' button")
    if (sheet["dataset"], sheet["version"]) != (dataset["dataset"], dataset["version"]):
        raise ValueError("The page was made for another dataset version")
    mentions = {row["id"]: row["text"] for row in ed.blind_sheet(dataset, "")["mentions"]}
    names = ed.canonicals(dataset)
    problems = [f"{key}: not an item of this dataset" for key in sheet["labels"].keys() - mentions.keys()]
    finished = 0
    for number, (key, text) in enumerate(mentions.items(), start=1):
        if key not in sheet["labels"]:
            problems.append(f"item {number} ({text}): no label yet")
        elif sheet["labels"][key] is not None and sheet["labels"][key] not in names:
            problems.append(f"item {number} ({text}): '{sheet['labels'][key]}' is not in the vocabulary")
        else:
            finished += 1
    return finished, problems


def import_browser(sheet, dataset):
    """The same format as prepare_annotation.py collect. The page asks for a note only when unsure, so a note means uncertain."""
    _, problems = browser_problems(sheet, dataset)
    if problems:
        raise ValueError(f"{len(problems)} items are unfinished or invalid; run status on this file")
    return {**{key: sheet[key] for key in ("annotator", "dataset", "version", "labels")},
            "notes": {key: {"uncertain": True, "text": text.strip()} for key, text in sheet["notes"].items() if text.strip()},
            "humanAcceptanceAndBlindness": "REQUIRES_EVALUATION_OWNER_VERIFICATION"}


# ---------------------------------------------------------------- compare

def named_in_guidelines(dataset):
    """Opaque ids of mentions whose text appears in the guidelines, which both annotators read before labelling."""
    text = f" {ed.normalise(GUIDELINES.read_text(encoding='utf-8'))} "
    return {ed.opaque_id(row["id"]) for row in ed.items(dataset) if f" {ed.normalise(row['text'])} " in text}


def check_sheet(sheet, dataset):
    names = ed.canonicals(dataset)
    expected = {ed.opaque_id(row["id"]) for row in ed.items(dataset)}
    if "humanAcceptanceAndBlindness" not in sheet:
        raise ValueError("Use a file written by prepare_annotation.py collect or by import. The output of "
                         "'evaluation_data.py labels' is the AI-assisted draft, not a human sheet")
    if (sheet["dataset"], sheet["version"]) != (dataset["dataset"], dataset["version"]):
        raise ValueError(f"Sheet {sheet['annotator']} was made for another dataset version")
    if sheet["labels"].keys() != expected or any(label is not None and label not in names
                                                 for label in sheet["labels"].values()):
        raise ValueError(f"Sheet {sheet['annotator']} is incomplete or has an unknown label")


def measure(first, second, ids):
    if not ids:
        return {"items": 0}
    result = ed.agreement({key: first[key] for key in ids}, {key: second[key] for key in ids})
    del result["disagreements"]
    result["nullShareA"] = sum(first[key] is None for key in ids) / len(ids)
    result["nullShareB"] = sum(second[key] is None for key in ids) / len(ids)
    return result


def compare(first, second, dataset):
    """Agreement figures and the rows a third person must decide."""
    check_sheet(first, dataset)
    check_sheet(second, dataset)
    if first["annotator"] == second["annotator"]:
        raise ValueError("The two sheets must come from different annotators")
    a, b = first["labels"], second["labels"]
    draft = ed.current_labels(dataset)["labels"]
    given = named_in_guidelines(dataset)
    exact_names = {ed.normalise(name) for _, name in ed.canonicals(dataset).values()}
    trivial = {ed.opaque_id(row["id"]) for row in ed.items(dataset) if ed.normalise(row["text"]) in exact_names}
    ids = set(a)
    uncertain = {key for sheet in (first, second) for key, note in sheet["notes"].items() if note["uncertain"]}
    report = {
        "dataset": dataset["dataset"], "version": dataset["version"], "sourceSha256": ed.digest(dataset),
        "annotators": [first["annotator"], second["annotator"]],
        "beforeAdjudication": {
            "allItems": measure(a, b, ids),
            "excludingItemsNamedInGuidelines": measure(a, b, ids - given),
            "alsoExcludingExactVocabularyNames": measure(a, b, ids - given - trivial),
        },
        "itemsNamedInGuidelines": len(given), "uncertainItems": len(uncertain),
        "sameAsAiDraft": {"A": sum(a[key] == draft[key] for key in ids), "B": sum(b[key] == draft[key] for key in ids)},
        "humanWorkVerifiedByThisTool": False,
    }
    rows = []
    for mention in ed.blind_sheet(dataset, "")["mentions"]:
        key = mention["id"]
        reason = ("DISAGREE" if a[key] != b[key] else "UNCERTAIN" if key in uncertain
                  else "BOTH_DIFFER_FROM_DATASET" if a[key] != draft[key] else None)
        if reason:
            rows.append({"id": key, "mention": mention["text"], "reason": reason,
                         "labelA": a[key] or "null", "noteA": first["notes"].get(key, {}).get("text", ""),
                         "labelB": b[key] or "null", "noteB": second["notes"].get(key, {}).get("text", ""),
                         **dict.fromkeys(("decision", "kind", "rationale", "adjudicator", "date"), "")})
    return report, rows


def blank_attestation():
    person = {"name": "", "completedOn": "", "sawDatasetLabelsBefore": None, "sawModelOutputsBefore": None,
              "usedAiToChooseLabels": None, "comments": ""}
    return {"instructions": "Each person fills in their own entry. Dates are YYYY-MM-DD. Answer true or false. An honest "
                            "'true' for earlier exposure is acceptable and is reported; AI-chosen labels are not.",
            "annotatorA": dict(person), "annotatorB": {**person, "acceptedRoleOn": ""},
            "adjudicator": {"name": "", "completedOn": "", "comments": ""}}


# ---------------------------------------------------------------- release

def is_date(value):
    try:
        return bool(datetime.date.fromisoformat(value))
    except (TypeError, ValueError):
        return False


def check_attestation(attestation):
    people = {role: attestation[role] for role in ("annotatorA", "annotatorB", "adjudicator")}
    for role, person in people.items():
        if not person["name"].strip() or not is_date(person["completedOn"]):
            raise ValueError(f"Attestation: {role} needs a name and a completion date")
    for role in ("annotatorA", "annotatorB"):
        if any(type(people[role][key]) is not bool
               for key in ("sawDatasetLabelsBefore", "sawModelOutputsBefore", "usedAiToChooseLabels")):
            raise ValueError(f"Attestation: {role} must answer every true/false question")
        if people[role]["usedAiToChooseLabels"]:
            raise ValueError(f"Attestation: {role} used AI to choose labels, so this is not a human annotation")
    if not is_date(people["annotatorB"]["acceptedRoleOn"]):
        raise ValueError("Attestation: annotatorB must record when they accepted the role")
    if len({person["name"].strip().casefold() for person in people.values()}) != 3:
        raise ValueError("Attestation: the two annotators and the adjudicator must be three different people")


def check_decisions(expected, decided, names):
    given = ["id", "mention", "reason", "labelA", "noteA", "labelB", "noteB"]
    if [[row[key] for key in given] for row in expected] != [[row[key].strip() for key in given] for row in decided]:
        raise ValueError("adjudication.csv does not match the two sheets; run compare again in a new folder")
    for row in decided:
        if any(not row[key] for key in DECIDED) or not is_date(row["date"]):
            raise ValueError(f"adjudication.csv: '{row['mention']}' needs a decision, rationale, adjudicator and date")
        if row["decision"] != "null" and row["decision"] not in names:
            raise ValueError(f"adjudication.csv: '{row['decision']}' is not a vocabulary id or null")


def relabel(dataset, changes):
    """Move mentions to their decided label. changes maps opaque id -> (label, kind, note)."""
    result = copy.deepcopy(dataset)
    entries = {}
    for family in result["families"]:
        for ingredient in family["ingredients"]:
            for number, entry in enumerate(ingredient["mentions"], start=1):
                entries[ed.opaque_id(f"{ingredient['id']}#{number}")] = (ingredient["mentions"], entry, ingredient["id"], family)
        for number, entry in enumerate(family.get("decoys", []), start=1):
            entries[ed.opaque_id(f"{family['id']}~decoy#{number}")] = (family["decoys"], entry, None, family)
    for group in result["unknownGroups"]:
        for number, entry in enumerate(group["mentions"], start=1):
            entries[ed.opaque_id(f"{group['id']}#{number}")] = (group["mentions"], entry, None, None)
    targets = {ingredient["id"]: ingredient["mentions"] for family in result["families"]
               for ingredient in family["ingredients"]}
    kinds = {entry[1] for mentions in targets.values() for entry in mentions} - {"canonical"}
    changed = []
    for key, (label, kind, note) in changes.items():
        holder, entry, old, family = entries[key]
        if label == old:
            if note and old:
                entry[2:] = [note]
            continue
        if entry[1] == "canonical":
            raise ValueError(f"'{entry[0]}' is a vocabulary name; changing it needs a reviewed vocabulary change")
        holder[:] = [other for other in holder if other is not entry]
        if label is None:
            if kind not in ed.DECOY_KINDS:
                raise ValueError(f"'{entry[0]}' becomes null: set kind to one of {', '.join(ed.DECOY_KINDS)}")
            family.setdefault("decoys", []).append([entry[0], kind, old])
        else:
            new_kind = kind or (entry[1] if old else "")
            if new_kind not in kinds:
                raise ValueError(f"'{entry[0]}' becomes {label}: set kind to one of {', '.join(sorted(kinds))}")
            targets[label].append([entry[0], new_kind] + ([note] if note else []))
        changed.append({"mention": entry[0], "from": old, "to": label})
    return result, changed


def release(dataset, first, second, decided, attestation, version):
    if version == dataset["version"]:
        raise ValueError("A release needs a new version; frozen versions are never edited")
    names = ed.canonicals(dataset)
    report, expected = compare(first, second, dataset)
    check_attestation(attestation)
    check_decisions(expected, decided, names)
    uncertain = {key for sheet in (first, second) for key, note in sheet["notes"].items() if note["uncertain"]}
    changes = {row["id"]: (None if row["decision"] == "null" else row["decision"], row["kind"],
                           row["rationale"] if row["id"] in uncertain else None) for row in decided}
    result, changed = relabel(dataset, changes)
    result["version"] = version
    result["status"] = "HUMAN_REVIEWED_PENDING_PROTOCOL_FREEZE"
    result["assignment"] = ed.assign_groups(dataset)
    result["annotation"] = {**dataset["annotation"], "annotator": "adjudicated",
                            "method": "Two human annotators labelled every mention from blank sheets; a third person decided "
                                      "every disagreement, uncertain item and change to the draft. See review.json."}
    review = {"previousVersion": dataset["version"], "previousSourceSha256": ed.digest(dataset), "agreement": report,
              "adjudicated": len(decided), "labelChanges": changed,
              "attestation": {key: value for key, value in attestation.items() if key != "instructions"},
              "note": "Attestations are the people's own statements. The tool cannot verify them."}
    return result, review


# ---------------------------------------------------------------- command line

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")


def run(args):
    if args.command == "status":
        if args.package.is_file():
            finished, problems = browser_problems(load(args.package), load(args.dataset))
            lines = [f"Total: {finished}/{len(ed.items(load(args.dataset)))} finished"]
        else:
            lines, problems = status(args.package)
        print("\n".join(lines + problems[:20]))
        if len(problems) > 20:
            print(f"… and {len(problems) - 20} more")
        return 1 if problems else 0
    dataset = load(args.dataset)
    if args.out.exists():
        raise ValueError(f"{args.out} already exists; choose a new name")
    if args.command == "import":
        write(args.out, ed.render(import_browser(load(args.download), dataset)))
        print(f"Wrote {args.out}. A person still confirms who labelled it and how.")
        return 0
    if args.command == "compare":
        report, rows = compare(load(args.first), load(args.second), dataset)
        args.out.mkdir(parents=True)
        shutil.copyfile(args.first, args.out / "sheet-A.json")
        shutil.copyfile(args.second, args.out / "sheet-B.json")
        write(args.out / "agreement.json", ed.render(report))
        write(args.out / "attestation.json", ed.render(blank_attestation()))
        with (args.out / "adjudication.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, DECISION_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        print(ed.render(report["beforeAdjudication"]), end="")
        print(f"{len(rows)} items need a decision in {args.out / 'adjudication.csv'}")
        return 0
    decided = read_csv(args.review / "adjudication.csv", DECISION_FIELDS)
    result, review = release(dataset, load(args.review / "sheet-A.json"), load(args.review / "sheet-B.json"), decided,
                             load(args.review / "attestation.json"), args.version)
    manifest = ed.build_manifest(result)
    pairs = ed.build_pairs(result, manifest)
    errors, warnings = ed.audit(result, manifest, pairs)
    if errors:
        raise ValueError("The release fails its audits: " + "; ".join(errors))
    args.out.mkdir(parents=True)
    write(args.out / "dataset.json", ed.render(result))
    write(args.out / "review.json", ed.render(review))
    write(args.out / "splits.json", ed.render(manifest))
    for split in ed.SPLITS:
        write(args.out / f"pairs-{split}.jsonl", ed.render_pairs(pairs[split]))
    for warning in warnings:
        print(f"WARNING {warning}")
    print(f"Wrote {args.out} with {len(review['labelChanges'])} label changes. A person still writes DATASHEET.md.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", type=Path, default=ed.DEFAULT_DIR / "dataset.json")
    commands = parser.add_subparsers(dest="command", required=True)
    progress = commands.add_parser("status", help="report unfinished rows")
    progress.add_argument("package", type=Path, help="a labelling folder, or a file downloaded from the browser page")
    browser = commands.add_parser("import", help="convert a finished browser download")
    browser.add_argument("download", type=Path)
    browser.add_argument("--out", type=Path, required=True)
    both = commands.add_parser("compare", help="agreement figures and the adjudication sheet")
    both.add_argument("first", type=Path)
    both.add_argument("second", type=Path)
    both.add_argument("--out", type=Path, required=True)
    new = commands.add_parser("release", help="build a new dataset version after adjudication")
    new.add_argument("--review", type=Path, required=True, help="the folder written by compare, now completed")
    new.add_argument("--version", required=True)
    new.add_argument("--out", type=Path, required=True)
    try:
        return run(parser.parse_args(argv))
    except (ValueError, OSError) as problem:
        print(f"ERROR {problem}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
