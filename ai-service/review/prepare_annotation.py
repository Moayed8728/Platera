"""Prepare unlabelled batches using Elnamla's existing blind-sheet definition.

This is Cognitive coordination tooling, not a replacement dataset/scorer. Completed
human sheets stay outside Git and return to the evaluation owner for reconciliation.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import evaluation_data as evaluation

FIELDS = ("id", "mention", "label", "uncertain", "notes")


def prepare(dataset, output, annotator="B", batch_size=30):
    if output.exists():
        raise ValueError("Refusing to overwrite annotation package")
    if not 1 <= batch_size <= 100:
        raise ValueError("Batch size must be 1..100")
    sheet = evaluation.blind_sheet(dataset, annotator)
    output.mkdir(parents=True)
    (output / "blind-template.json").write_text(evaluation.render(sheet), encoding="utf-8")
    with (output / "vocabulary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("ingredient_id", "canonical_name"))
        writer.writerows(sheet["vocabulary"].items())
    for start in range(0, len(sheet["mentions"]), batch_size):
        target = output / f"batch-{start // batch_size + 1:02d}.csv"
        with target.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, FIELDS)
            writer.writeheader()
            for row in sheet["mentions"][start:start + batch_size]:
                writer.writerow({"id": row["id"], "mention": row["text"], "label": "", "uncertain": "", "notes": ""})
    report = {"dataset": sheet["dataset"], "version": sheet["version"], "annotator": annotator,
              "mentions": len(sheet["mentions"]), "vocabulary": len(sheet["vocabulary"]),
              "batchSize": batch_size, "batches": (len(sheet["mentions"]) + batch_size - 1) // batch_size,
              "status": "UNLABELLED_TEMPLATE_NOT_HUMAN_ANNOTATIONS",
              "sourceDatasetSha256": evaluation.digest(dataset),
              "guidelinesSha256": hashlib.sha256((ROOT / "docs/evaluation/matching/ANNOTATION_GUIDELINES.md").read_bytes()).hexdigest(),
              "approvalOrAcceptanceRecorded": False}
    (output / "package.json").write_text(evaluation.render(report), encoding="utf-8")
    return report


def collect(template, files):
    expected = {row["id"]: row["text"] for row in template["mentions"]}
    labels, notes = {}, {}
    for file in files:
        with file.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != list(FIELDS):
                raise ValueError("Unexpected annotation columns")
            for row in reader:
                key = row["id"]
                if key not in expected or key in labels or row["mention"] != expected[key]:
                    raise ValueError("Unknown/duplicate/modified annotation item")
                label = row["label"].strip()
                if not label or label != "null" and label not in template["vocabulary"]:
                    raise ValueError("Every item needs a vocabulary ID or explicit null; blank is unfinished")
                uncertain = row["uncertain"].strip().lower()
                if uncertain not in {"yes", "no"} or uncertain == "yes" and not row["notes"].strip():
                    raise ValueError("Uncertain must be yes/no; uncertain items require notes")
                labels[key] = None if label == "null" else label
                if row["notes"].strip() or uncertain == "yes":
                    notes[key] = {"uncertain": uncertain == "yes", "text": row["notes"].strip()}
    if labels.keys() != expected.keys():
        raise ValueError("Incomplete package: all batches must be returned")
    # A machine cannot establish that a human accepted/independently completed this sheet.
    return {"annotator": template["annotator"], "dataset": template["dataset"], "version": template["version"],
            "labels": labels, "notes": notes, "humanAcceptanceAndBlindness": "REQUIRES_EVALUATION_OWNER_VERIFICATION"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("prepare")
    export.add_argument("--dataset", type=Path, default=ROOT / "docs/evaluation/matching/v0.2/dataset.json")
    export.add_argument("--out", type=Path, required=True)
    export.add_argument("--annotator", default="B")
    export.add_argument("--batch-size", type=int, default=30)
    convert = commands.add_parser("collect")
    convert.add_argument("--package", type=Path, required=True)
    convert.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        print(evaluation.render(prepare(json.loads(args.dataset.read_text(encoding="utf-8")), args.out, args.annotator, args.batch_size)))
    else:
        if args.out.exists():
            parser.error("Refusing to overwrite annotations")
        template = json.loads((args.package / "blind-template.json").read_text(encoding="utf-8"))
        result = collect(template, sorted(args.package.glob("batch-*.csv")))
        args.out.write_text(evaluation.render(result), encoding="utf-8")
        print("Complete machine-readable sheet; human independence still requires evaluation-owner verification.")


if __name__ == "__main__":
    main()
