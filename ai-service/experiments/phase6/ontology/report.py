"""Render aggregate evidence without opening any source or labeled product rows."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import median
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import StrMethodFormatter

from label_development import digest, write


INK = "#18262a"
MUTED = "#4f6065"
ACCENT = "#086a62"
COLORS = {
    "MATCH": ACCENT,
    "NO_MATCH": "#406384",
    "ASK": "#9a4d0c",
    "QUARANTINE": "#cad3d8",
}
DECISIONS = tuple(COLORS)


def load(path):
    return json.loads(path.read_bytes())


def page(number, title, subtitle):
    fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
    fig.text(.085, .953, "PLATERA / PHASE 6 DEVELOPMENT", color=ACCENT, size=10, weight="bold")
    fig.text(.085, .899, title, color=INK, size=25, weight="bold")
    fig.text(.085, .862, subtitle, color=MUTED, size=10)
    fig.text(.085, .05, "INGREDIENT ONTOLOGY  /  DEVELOPMENT LABELS", color=MUTED, size=8)
    fig.text(.91, .05, f"{number:02d}", color=ACCENT, size=9, ha="right", weight="bold")
    return fig


def paragraph(fig, y, title, prose, width=86):
    fig.text(.085, y, title, color=INK, size=12, weight="bold", va="top")
    fig.text(.085, y - .035, textwrap.fill(prose, width=width), color=MUTED, size=10, va="top", linespacing=1.5)


def table(fig, bounds, rows, headers, widths=None):
    ax = fig.add_axes(bounds)
    ax.axis("off")
    view = ax.table(cellText=rows, colLabels=headers, colWidths=widths, cellLoc="right", bbox=(0, 0, 1, 1))
    view.auto_set_font_size(False)
    view.set_fontsize(9)
    for (row, column), cell in view.get_celld().items():
        cell.set_facecolor(INK if row == 0 else "#edf3f4" if row % 2 == 0 else "white")
        cell.set_edgecolor("white")
        cell.set_text_props(color="white" if row == 0 else INK, weight="bold" if row == 0 else "normal",
                            ha="left" if column == 0 else "right")


def chart(fig, bounds, pairs, color=ACCENT):
    ax = fig.add_axes(bounds)
    labels, counts = zip(*reversed(pairs))
    bars = ax.barh(labels, counts, color=color, height=.62)
    ax.bar_label(bars, labels=[f"{n:,}" for n in counts], color=INK, fontsize=9, padding=4)
    ax.set_xlim(0, max(counts) * 1.18)
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.tick_params(length=0, labelcolor=MUTED, labelsize=9)
    ax.xaxis.grid(color="#dce5e8", linewidth=.7)
    ax.set_axisbelow(True)
    ax.spines[:].set_visible(False)


def table_row(name, counts):
    return [name, *(f"{counts.get(key, 0):,}" for key in DECISIONS)]


def label_outputs(manifest, ontology, dist):
    active = [c for c in ontology if c["status"] == "supported"]
    new_active = sum(c["previous_48_id"] is None for c in active)
    observed = sum(c["status"] != "legacy-unobserved" for c in ontology)
    fig = page(1, "Ingredient ontology and labeling", "Expansion from a fixed 48 ingredients to a training-derived registry")
    cards = [(len(active), "supported concepts"), (new_active, "new supported concepts"), (observed, "observed concepts")]
    for x, (n, description) in zip((.085, .38, .67), cards):
        fig.text(x, .75, f"{n:,}", size=36, color=ACCENT, weight="bold")
        fig.text(x, .72, description, size=9, color=MUTED)
    rows = []
    for split in ("train", "validation"):
        counts = dist[split]["decisions"]
        total = sum(counts.values())
        retained = total - counts["QUARANTINE"]
        rows.append([split.title(), f"{total:,}", f"{retained:,}", *table_row(split, counts)[1:]])
    table(fig, [.085, .54, .83, .115], rows,
          ["Partition", "Original", "Retained", "MATCH", "NO_MATCH", "ASK", "Quarantine"],
          [.17, .13, .13, .125, .15, .105, .16])
    paragraph(fig, .47, "Discover on training, then label validation",
              f"The export holds {len(ontology):,} concepts including "
              f"{manifest['discovery_status_counts']['training-singleton']} training singletons and "
              f"{manifest['discovery_status_counts']['legacy-unobserved']} unobserved legacy concepts. All "
              f"{manifest['legacy_ids_preserved']} legacy IDs are preserved. A concept needs two product groups "
              "with distinct eligible titles to yield new MATCH examples.")
    paragraph(fig, .31, "Readiness",
              "The outputs are reviewable weak labels. Before candidate training, adjudicate the stratified worklist "
              "and expand real supported, ambiguous and hard-negative examples in underserved languages. "
              "The release contains no measured independent label accuracy.")
    paragraph(fig, .17, "Scope",
              "The pipeline used the supplied development partitions and five prior development receipts. "
              "No neural training or independent scoring was performed.")
    return fig


def concept_coverage(ontology, coverage):
    families = Counter(item["hierarchy"][0].replace("-", " ") for item in ontology if item["status"] == "supported")
    fig = page(2, "Where coverage expanded", "Supported recognition concepts by top-level culinary category")
    chart(fig, [.235, .47, .66, .34], families.most_common())
    rows = []
    for split in ("train", "validation"):
        counts = [int(row["positive"]) for row in coverage if row["split"] == split and row["status"] == "supported"]
        rows.append([split.title(), sum(n > 0 for n in counts), sum(n >= 10 for n in counts), f"{median(counts):g}", max(counts)])
    table(fig, [.085, .28, .83, .118], rows,
          ["Partition", "With positives", "With 10+", "Median", "Maximum"], [.23, .23, .19, .17, .18])
    paragraph(fig, .215, "Interpret the long tail",
              "Median and maximum are computed across all supported concepts, including zero positives in validation. "
              "ingredient-coverage.csv includes positive rows and related negative, ambiguous or quarantined "
              "mentions per concept. Related counts do not represent all possible negative candidate pairs.")
    return fig


def source_coverage(dist):
    fig = page(3, "Sources and language", "Exact weak-label counts from the supplied development records")
    sources = dist["train"]["by_source"]
    table(fig, [.085, .57, .83, .237], [table_row(name, counts) for name, counts in sources.items()],
          ["Training source", "MATCH", "NO_MATCH", "ASK", "Quarantine"], [.36, .15, .17, .12, .20])
    language_rows = []
    for code, name in (("en", "English"), ("ms", "Malay"), ("ms-en", "Malay–English"), ("fr", "French"),
                       ("es", "Spanish"), ("az", "Azerbaijani"), ("und", "Unresolved")):
        train = dist["train"]["by_language"].get(code, {})
        validation = dist["validation"]["by_language"].get(code, {})
        language_rows.append([name, f"{sum(train.values()):,}", f"{train.get('MATCH', 0):,}",
                              f"{sum(validation.values()):,}", f"{validation.get('MATCH', 0):,}"])
    table(fig, [.085, .226, .83, .263], language_rows,
          ["Language cue", "Train total", "Train MATCH", "Val total", "Val MATCH"], [.255, .18, .205, .15, .21])
    paragraph(fig, .165, "Language annotations are lexical cues",
              "Shared aliases and unrecognized wording can be unresolved. Source is not a positive label rule. "
              "The corpus is dominated by one source and does not yet measure generalization across languages.")
    return fig


def audit_page(manifest, dist):
    fig = page(4, "Integrity and weak-label audit", "Grouped titles, product identifiers, earlier development and suspected variants")
    train, val = (dist[split] for split in ("train", "validation"))
    flags = [
        ("Repeated quantity-folded title within split", "duplicate-quantity-folded-title-within-partition"),
        ("Exact quantity-folded title in train", "train-quantity-folded-title"),
        ("Near-title overlap with train", "near-title-across-partitions"),
        ("Possible translated branded family", "possible-translated-branded-family"),
        ("Exact title in prior development", "historical-title"),
        ("Barcode in prior development", "historical-barcode"),
        ("Possible near-title in prior development", "possible-historical-near-title"),
    ]
    rows = [[name, f"{train['overlap_flags'].get(key, 0):,}", f"{val['overlap_flags'].get(key, 0):,}"]
            for name, key in flags]
    table(fig, [.085, .535, .83, .27], rows, ["Overlap signal", "Train", "Validation"], [.65, .175, .175])
    paragraph(fig, .47, "Quarantine decisions",
              f"{val['reasons']['development-overlap-review']:,} validation rows were held for overlap review. "
              "Signals can overlap and cannot be summed. Earlier development overlaps in training are flagged for "
              "experiment accounting. Prior development rows were never reassigned to validation.")
    paragraph(fig, .335, "Limits of duplicate and provenance checks",
              f"Blocking skipped {manifest['audit_limits'].get('oversized-block-skips', 0):,} oversized comparisons. "
              "The audit can miss translations, reformulations and brandless variants. Full snapshot provenance and "
              "license handling must be verified before sharing source-derived listings.")
    paragraph(fig, .20, "Out-of-domain negatives",
              "Explicit non-food and non-ingredient labels use title or category evidence. Evaluate a text-only baseline "
              "separately and hold out source families. Keep genuine ambiguities and unrelated negatives as separate targets.")
    return fig


def design_page(manifest_sha, ontology_sha):
    fig = page(5, "Architecture and integration", "A path to a larger catalogue with existing application safety boundaries")
    paragraph(fig, .77, "Retrieve a small, extensible shortlist",
              "Combine normalized aliases and token retrieval with pinned multilingual E5 query and passage embeddings. "
              "Index ingredient names, verified aliases and forms. Measure recall@K grouped by source and product family. "
              "Evaluate registration of newly added ingredients with no ranker retraining.")
    paragraph(fig, .635, "Compare two learned rankers",
              "Use a shallow pair scorer as the ANN baseline and a deeper residual ranker for ordered candidates. "
              "Calibrate MATCH, NO_MATCH and ASK on development. Include domain-specific contrastive pairs and compare a "
              "multilingual cross-encoder on ambiguous shortlists under latency budgets.")
    paragraph(fig, .50, "Keep culinary knowledge authoritative",
              "Java maps reviewed recognition concepts to registered ingredients. Merchant availability, pantry IDs, "
              "recipe ingredients, approved substitutions, dietary suitability and allergens remain independently validated. "
              "Python receives bounded Java snapshots, and Flutter continues to call Java.")
    paragraph(fig, .36, "Before a training release",
              "Adjudicate the development worklist. Expand genuine Malay and mixed-language product names, include "
              "explicit unsupported food lookalikes and product forms, and evaluate rare-class coverage on a group-disjoint "
              "split with frozen labels. Record each data version and calibration result.")
    fig.text(.085, .195, "Dataset manifest SHA-256", size=9, color=INK, weight="bold")
    fig.text(.085, .173, manifest_sha, size=8, color=MUTED, family="monospace")
    fig.text(.085, .133, "Training-frozen ontology SHA-256", size=9, color=INK, weight="bold")
    fig.text(.085, .111, ontology_sha, size=8, color=MUTED, family="monospace")
    return fig


def render(data, output):
    manifest_path = data / "manifest.json"
    manifest = load(manifest_path)
    if "validation" not in manifest["input_sha256"]:
        raise ValueError("The report requires both completed development partitions")
    for name in ("ontology.json", "distribution.json", "ingredient-coverage.csv"):
        if digest(data / name) != manifest["artifact_sha256"][name]:
            raise ValueError(f"Artifact does not match the dataset manifest: {name}")
    ontology = load(data / "ontology.json")["concepts"]
    distribution = load(data / "distribution.json")
    with (data / "ingredient-coverage.csv").open(encoding="utf-8", newline="") as stream:
        coverage = list(csv.DictReader(stream))
    output.mkdir(parents=True, exist_ok=False)
    figures = {
        "dataset-summary": label_outputs(manifest, ontology, distribution),
        "concept-coverage": concept_coverage(ontology, coverage),
        "source-and-language": source_coverage(distribution),
        "integrity-and-audit": audit_page(manifest, distribution),
        "architecture": design_page(digest(manifest_path), manifest["ontology_frozen_before_validation_sha256"]),
    }
    with PdfPages(output / "PLATERA-ingredient-ontology.pdf",
                  metadata={"Title": "PLATERA | Ingredient Ontology and Labeling", "Author": "PLATERA Cognitive"}) as pdf:
        for name, fig in figures.items():
            pdf.savefig(fig)
            fig.savefig(output / f"{name}.png", dpi=320)
            plt.close(fig)
    write(output / "report-manifest.json", {"dataset_manifest_sha256": digest(manifest_path),
          "report_script_sha256": digest(Path(__file__)),
          "artifact_sha256": {path.name: digest(path) for path in sorted(output.iterdir())}})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    render(args.data, args.out)
