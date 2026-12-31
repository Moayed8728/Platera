"""Render an aggregate contamination and split report with no product rows."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from label_development import digest, write
from report import ACCENT, INK, MUTED, chart, paragraph, table


def page(number, title, subtitle):
    fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
    fig.text(.085, .953, "PLATERA / DATASET ENGINEERING", color=ACCENT, size=10, weight="bold")
    fig.text(.085, .899, title, color=INK, size=25, weight="bold")
    fig.text(.085, .862, subtitle, color=MUTED, size=10)
    fig.text(.085, .05, "OPEN FOOD FACTS  /  CROSS-DATASET AUDIT", color=MUTED, size=8)
    fig.text(.91, .05, f"{number:02d}", color=ACCENT, size=9, ha="right", weight="bold")
    return fig


def dataset_summary(audit):
    a = audit["upstream_development_audit"]
    status = audit["status"]
    status_text = ("Legacy holdout metadata screened" if status == "METADATA_SCREENED_CANDIDATE"
                   else "Provisional · legacy holdout verification pending")
    fig = page(1, "Open Food Facts split audit", status_text)
    raw = a["raw_source"]
    cards = [(raw["raw_physical_rows"], "source physical rows"),
             (sum(a["legacy_development_rows_indexed"].values()), "legacy development rows"),
             (sum(audit["split_counts"].values()), "retained candidates")]
    for x, (amount, label) in zip((.085, .375, .675), cards):
        fig.text(x, .752, f"{amount:,}", color=ACCENT, weight="bold", size=28)
        fig.text(x, .721, label, color=MUTED, size=9)
    rows = []
    for part in ("train", "validation", "test"):
        rows.append([part.title(), f"{audit['split_counts'][part]:,}", f"{audit['groups_per_split'][part]:,}",
                     f"{audit['split_percent'][part]:.4f}%", f"{audit['split_target_counts'][part]:,}"])
    table(fig, [.085, .529, .83, .135], rows,
          ["Partition", "Rows", "Groups", "Share", "Target rows"], [.23, .20, .18, .17, .22])
    paragraph(fig, .47, "Source and original archive",
              f"The local publisher TSV export has {raw['source_columns']} fields. The original archive was restored "
              "from two binary chunks and verified against the supplied SHA-256. The legacy 236,840 training and "
              "33,835 validation rows were verified and retained in their original partitions.")
    paragraph(fig, .33, "Group assignment",
              f"The largest retained group contains {audit['largest_retained_group']:,} records. Product IDs, "
              "normalized barcodes, exact normalized titles and quantity-folded name families were grouped before "
              "assignment. The exported archives keep development and private test membership physically separate.")
    paragraph(fig, .197, "Intended use",
              "This is an unlabeled candidate corpus. It supports future development and annotation under the "
              "approved governance. Publisher metadata can be incomplete, and no tests or label quality claims about models are included.")
    return fig


def exclusions(audit):
    a = audit["upstream_development_audit"]
    raw = a["raw_source"]
    d = audit["dispositions"]
    fig = page(2, "Where records were excluded", "Distinct final dispositions, with overlapping detection signals shown separately")
    pairs = [("Touches legacy development", d["legacy_development_group"]),
             ("Touches legacy holdout", d["legacy_holdout_group"]),
             ("Touches both legacy corpora", d["touches_both_legacy_corpora"]),
             ("Duplicate ID or title", d["internal_duplicate_id_or_exact_title"]),
             ("Unusable title", raw.get("unusable_title", 0)),
             ("Malformed, undecodable or ID missing", sum(raw.get(key,0) for key in (
                 "malformed_physical_rows", "invalid_utf8_rows", "missing_source_id")))]
    chart(fig, [.41, .55, .46, .256], pairs)
    flags = a["direct_development_signals"]
    rows = [[name, f"{flags.get(key,0):,}"] for name, key in (
        ("Exact Open Food Facts source product ID", "legacy-source-product"),
        ("Cross-source numeric barcode", "legacy-gtin"),
        ("Exact normalized title", "legacy-title"),
        ("Exact title after quantity normalization", "legacy-quantity-title"),
        ("Quantity-normalized word-order family", "legacy-word-order-family"),
        ("Possible near-duplicate title", "legacy-possible-near-title"),
    )]
    table(fig, [.085, .28, .83, .208], rows, ["Direct comparison signal", "Raw candidate rows"], [.72, .28])
    paragraph(fig, .218, "Interpret the counts",
              f"{raw['rows_with_direct_development_flags']:,} raw candidates triggered one or more legacy "
              "development signals. Signals can overlap. Linked siblings were also quarantined, so the quarantine "
              "total can exceed the direct hit count. The private ledger contains fingerprints and disposition codes.")
    return fig


def independence(audit, path):
    a = audit["upstream_development_audit"]
    hold = audit["legacy_holdout"]
    metadata = hold["legacy_test_row_metadata_indexed"]
    fig = page(3, "Holdout isolation and limits", "What the metadata supports about the two protected partitions")
    rows = [
        ["New test vs new development", "Group and identifier audit"],
        ["New test vs legacy development", "All 270,675 legacy development rows"],
        ["Legacy test vs legacy development", ("Receipt + metadata screen" if metadata else "Original receipt only")],
        ["Legacy test vs new development", (f"{metadata:,} holdout identity records" if metadata else "Row-level verification pending")],
        ["Legacy test vs new test", (f"{metadata:,} holdout identity records" if metadata else "Row-level verification pending")],
    ]
    table(fig, [.085, .57, .83, .236], rows, ["Comparison", "Available evidence"], [.55, .45])
    limits = ("Legacy holdout metadata was converted to fingerprints in memory. Its collected signals are "
              "recorded separately in the audit receipt. Existing legacy partitions remain unchanged. "
              if metadata else "The legacy test receipt covers the original split. It contains no holdout "
              "fingerprint roster for comparisons against the new snapshot. The legacy holdout records were not opened. ")
    paragraph(fig, .505, "Legacy holdout",
              limits + "The row-level method cannot rule out semantic equivalents with different names and identifiers.")
    paragraph(fig, .352, "Known blind spots",
              f"The partial fuzzy audit skipped {a['near_oversized_block_skips']:,} oversized block lookups. "
              "Unmatched translations, reformulations and generic retail labels remain risks. New claims are "
              "limited to the identity signals studied here. Protected archives and seeds remain in private storage.")
    paragraph(fig, .204, "Evidence SHA-256",
              "The machine-readable receipt binds the source snapshot, legacy members and the new CSV files.")
    fig.text(.085, .111, digest(path), size=8, color=MUTED, family="monospace")
    return fig


def render(release):
    path = release/"split_audit.json"
    audit = json.loads(path.read_bytes())
    figures = [dataset_summary(audit), exclusions(audit), independence(audit,path)]
    output = release/"PLATERA-OpenFoodFacts-contamination-audit.pdf"
    with PdfPages(output, metadata={"Title": "PLATERA | Open Food Facts Contamination and Partition Audit",
                                    "Author": "PLATERA Cognitive"}) as pdf:
        for fig in figures:
            pdf.savefig(fig)
            plt.close(fig)
    write(release/"report_sha256.json", {output.name: digest(output), "split_audit.json": digest(path)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, required=True)
    render(parser.parse_args().release)
