"""Audit a local Open Food Facts snapshot and produce separated offline partition archives."""

import argparse
from array import array
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
from random import Random
import secrets
import shutil
from zipfile import ZIP_DEFLATED, ZipFile

from rapidfuzz.fuzz import ratio

from label_development import digest, write
from rules import normalize, unpack


LEGACY_SHA = "d90d85de9a1306dfb46d6681c350c3a3723d1cbed032574694ceb5d949e5c7a3"
LEGACY_COUNTS = {"train": 236840, "validation": 33835, "test": 67668}
ORIGINAL = ("train", "validation")
SPLITS = ("train", "validation", "test")
FIELD_MAP = {"product_name": "product_name", "brand": "brands", "quantity": "quantity",
             "category": "categories_tags", "generic_name": "generic_name", "countries": "countries_tags"}
DATA_FIELDS = ("record_id", "group_id", "source", "source_id", *FIELD_MAP)
STAGE_FIELDS = ("source_id", *FIELD_MAP, "title_key", "folded_key", "family_key", "gtin", "development_flags")
DEV_FLAGS = ("legacy-source-product", "legacy-gtin", "legacy-title", "legacy-quantity-title",
             "legacy-word-order-family", "legacy-possible-near-title")
HOLD_FLAGS = ("legacy-holdout-source-product", "legacy-holdout-gtin", "legacy-holdout-title",
              "legacy-holdout-quantity-title", "legacy-holdout-word-order-family")


def reconstruct(args):
    output = args.out
    if not output.exists():
        output.parent.mkdir(parents=True, exist_ok=True)
        partial = output.with_suffix(".partial")
        with partial.open("xb") as target:
            for n in (1, 2):
                with ZipFile(args.parts/f"PLATERA_legacy_development_part{n:02d}.zip") as archive:
                    member = f"legacy_development_part{n:02d}.bin"
                    if archive.namelist() != [member]:
                        raise ValueError("Unexpected input ZIP members")
                    with archive.open(member) as stream:
                        shutil.copyfileobj(stream, target, length=1024*1024)
        if digest(partial) != LEGACY_SHA:
            raise ValueError("Reconstructed legacy development ZIP digest mismatch")
        partial.rename(output)
    if digest(output) != LEGACY_SHA:
        raise ValueError("Existing archive digest mismatch")
    print(f"Verified {output.name} SHA-256 {LEGACY_SHA}", flush=True)


def fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def title_keys(title):
    exact = normalize(title)
    folded = unpack(title)
    return exact, folded, " ".join(sorted(folded.split()))


def barcode(code):
    return code.zfill(14) if len(code) in {8, 12, 13, 14} and code.isascii() and code.isdigit() else ""


def lexical_blocks(title):
    if len(title) < 16 or len(title.split()) < 2:
        return ()
    return (("head", title[:14]), ("tail", title[-14:]))


class LegacyFingerprints:
    def __init__(self, *, approximate=False):
        self.products = set()
        self.gtins = set()
        self.exact = set()
        self.folded = set()
        self.families = set()
        self.blocks = defaultdict(set) if approximate else None
        self.near_skips = 0

    def add(self, source, code, exact, folded, family):
        if source == "Open Food Facts" and code:
            self.products.add(self.key(code))
        gtin = barcode(code) if source.startswith("Open ") and source.endswith(" Facts") else ""
        if gtin:
            self.gtins.add(self.key(gtin))
        for value, lookup in ((exact, self.exact), (folded, self.folded), (family, self.families)):
            if value:
                lookup.add(self.key(value))
        if self.blocks is not None:
            for key in lexical_blocks(folded):
                self.blocks[key].add(folded)

    def key(self, value):
        return fingerprint(value) if value and self.blocks is None else value

    def hits(self, source, code, gtin, exact, folded, family):
        matches = (source == "Open Food Facts" and self.key(code) in self.products,
                   self.key(gtin) in self.gtins, self.key(exact) in self.exact,
                   self.key(folded) in self.folded, self.key(family) in self.families)
        if self.blocks is None:
            return [flag for flag, matched in zip(HOLD_FLAGS, matches) if matched]
        flags = [flag for flag, matched in zip(DEV_FLAGS, matches) if matched]
        if not flags and self.near_title(folded):
            flags.append(DEV_FLAGS[-1])
        return flags

    def near_title(self, folded):
        for key in lexical_blocks(folded):
            peers = self.blocks.get(key, ())
            if len(peers) > 128:
                self.near_skips += 1
                continue
            if any(abs(len(other) - len(folded)) <= 4 and ratio(folded, other, score_cutoff=96) >= 96
                   for other in peers):
                return True
        return False


def checked_csv(archive, partition, expected_hash, visit):
    member = f"{partition}.csv"
    with archive.open(member) as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected_hash:
            raise ValueError(f"Legacy {partition} member digest mismatch")
    with archive.open(member) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        if not {"source", "source_id", "product_name"} <= set(rows.fieldnames or []):
            raise ValueError(f"Legacy {partition} schema differs")
        count = 0
        for count, row in enumerate(rows, 1):
            visit(row["source"], row["source_id"].strip(), *title_keys(row["product_name"]))
    if count != LEGACY_COUNTS[partition]:
        raise ValueError(f"Legacy {partition} row count mismatch")
    return count


def read_legacy_development(path):
    if digest(path) != LEGACY_SHA:
        raise ValueError("Reconstructed legacy development ZIP digest mismatch")
    index = LegacyFingerprints(approximate=True)
    with ZipFile(path) as archive:
        if set(archive.namelist()) != {"train.csv", "validation.csv", "split_audit.json", "README.txt"}:
            raise ValueError("Unexpected legacy development members")
        receipt = json.loads(archive.read("split_audit.json"))
        counts = {part: checked_csv(archive, part, receipt["file_sha256"][part], index.add) for part in ORIGINAL}
    return index, counts, receipt


def raw_rows(snapshot, metrics):
    with gzip.open(snapshot, "rb") as source:
        columns = source.readline().rstrip(b"\r\n").decode("utf-8-sig").split("\t")
        if len(columns) != len(set(columns)) or not {"code", *FIELD_MAP.values()} <= set(columns):
            raise ValueError("Unexpected Open Food Facts TSV schema")
        positions = {"source_id": columns.index("code")} | {key: columns.index(col) for key, col in FIELD_MAP.items()}
        last = max(positions.values()) + 1
        metrics["source_columns"] = len(columns)
        for line in source:
            metrics["raw_physical_rows"] += 1
            if line.count(b"\t") + 1 != len(columns):
                metrics["malformed_physical_rows"] += 1
                continue
            parts = line.split(b"\t", last)
            try:
                product = {key: parts[pos].decode("utf-8") for key, pos in positions.items()}
            except UnicodeDecodeError:
                metrics["invalid_utf8_rows"] += 1
                continue
            product["source_id"] = product["source_id"].strip()
            if not product["source_id"]:
                metrics["missing_source_id"] += 1
                continue
            exact, folded, family = title_keys(product["product_name"])
            if not folded or len(exact) > 330 or not any(c.isalpha() for c in folded):
                metrics["unusable_title"] += 1
                continue
            yield product | {"title_key": exact, "folded_key": folded, "family_key": family,
                             "gtin": barcode(product["source_id"])}


def prepare(args):
    args.work.mkdir(exist_ok=True, parents=True)
    stage = args.work / "off-audit-stage.csv"
    receipt = args.work / "stage-receipt.json"
    if stage.exists() or receipt.exists():
        raise FileExistsError("Preserve the completed stage and use partition or a fresh workspace")
    if args.snapshot.name != "en.openfoodfacts.org.products.csv.gz":
        raise ValueError("Expected the local publisher TSV gzip file")
    index, counts, original = read_legacy_development(args.legacy)
    print(f"Indexed {sum(counts.values()):,} legacy development rows", flush=True)
    stats = Counter()
    signals = Counter()
    digest_before = digest(args.snapshot)
    partial = stage.with_suffix(".partial")
    with partial.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=STAGE_FIELDS)
        writer.writeheader()
        for number, row in enumerate(raw_rows(args.snapshot, stats), 1):
            flags = index.hits("Open Food Facts", row["source_id"], row["gtin"],
                               row["title_key"], row["folded_key"], row["family_key"])
            signals.update(flags)
            stats["usable_rows"] += 1
            stats["rows_with_direct_development_flags"] += bool(flags)
            writer.writerow(row | {"development_flags": "|".join(flags)})
            if number % 500000 == 0:
                print(f"Screened {number:,} usable Open Food Facts rows", flush=True)
    if digest(args.snapshot) != digest_before:
        raise ValueError("The source dump changed during the audit")
    partial.replace(stage)
    write(receipt, {"source_sha256": digest_before, "source_bytes": args.snapshot.stat().st_size,
                    "stage_sha256": digest(stage), "legacy_development_archive_sha256": LEGACY_SHA,
                    "legacy_partition_counts": original["split_counts"], "legacy_development_rows_indexed": counts,
                    "legacy_input_csv_sha256": original["file_sha256"], "legacy_original_checks": original["verified_zero_cross_split_overlap"],
                    "legacy_index_sizes": {"titles": len(index.exact), "quantity_titles": len(index.folded),
                                           "word_order_families": len(index.families), "gtins": len(index.gtins),
                                           "source_products": len(index.products)},
                    "near_oversized_block_skips": index.near_skips, "direct_development_signals": signals,
                    "raw_source": stats})
    print(f"Completed candidate audit stage with {stats['usable_rows']:,} usable rows", flush=True)


class Components:
    def __init__(self):
        self.links = array("i")
        self.quarantine = array("H")

    def new(self, reason):
        item = len(self.links)
        self.links.append(-1)
        self.quarantine.append(reason)
        return item

    def root(self, node):
        root = node
        while self.links[root] >= 0:
            root = self.links[root]
        while node != root:
            parent = self.links[node]
            self.links[node] = root
            node = parent
        return root

    def connect(self, left, right):
        a, b = self.root(left), self.root(right)
        if a == b:
            return
        if self.links[a] > self.links[b]:
            a, b = b, a
        self.links[a] += self.links[b]
        self.links[b] = a
        self.quarantine[a] |= self.quarantine[b]


def targets(total):
    parts = [70 * total, 10 * total, 20 * total]
    goal = [part // 100 for part in parts]
    order = sorted(range(len(goal)), key=lambda i: parts[i] % 100, reverse=True)
    for i in order[:total - sum(goal)]:
        goal[i] += 1
    return goal


def choose_splits(sizes, seed):
    goals = targets(sum(sizes))
    deficit = goals.copy()
    entries = [i for i, count in enumerate(sizes) if count > 0]
    Random(seed).shuffle(entries)
    entries.sort(key=sizes.__getitem__, reverse=True)
    assignment = bytearray(len(sizes))
    # Use exact integer quota ratios to retain the relative allocation of group sizes.
    scale = [max(1, goal) for goal in goals]
    for group in entries:
        size = sizes[group]
        choices = [i for i in range(3) if deficit[i] >= size]
        if choices:
            best = choices[0]
            for other in choices[1:]:
                if deficit[other] * scale[best] > deficit[best] * scale[other]:
                    best = other
        else:
            best = max(range(3), key=deficit.__getitem__)
        deficit[best] -= size
        assignment[group] = best
    return assignment, goals


def read_legacy_holdout(path, expected_test, development):
    # Invoke this path only under an explicit owner authorization, never during prepare.
    index = LegacyFingerprints()
    overlap = Counter()

    def index_metadata(src, code, title, folded, family):
        gtin = barcode(code) if src.startswith("Open ") and src.endswith(" Facts") else ""
        flags = development.hits(src, code, gtin, title, folded, family)
        overlap.update(flags)
        overlap["rows_flagged"] += bool(flags)
        index.add(src, code, title, folded, family)

    with ZipFile(path) as archive:
        count = checked_csv(archive, "test", expected_test, index_metadata)
    return index, count, overlap


def stage_rows(path):
    with path.open(encoding="utf8", newline="") as stream:
        yield from csv.DictReader(stream)


def build_components(stage, holdout):
    graph = Components()
    identities, families, exact_titles = {}, {}, {}
    hold_signals = Counter()
    for row in stage_rows(stage):
        code = row["gtin"] or row["source_id"]
        family = row["family_key"]
        flags = holdout.hits("Open Food Facts", row["source_id"], row["gtin"], row["title_key"],
                             row["folded_key"], family) if holdout else []
        hold_signals.update(flags)
        hold_signals["rows_with_direct_holdout_flags"] += bool(flags)
        i = graph.new(bool(row["development_flags"]) | (bool(flags) << 1))
        graph.connect(i, identities.setdefault(code, i))
        graph.connect(i, families.setdefault(family, i))
        graph.connect(i, exact_titles.setdefault(row["title_key"], i))
        if (i + 1) % 1000000 == 0:
            print(f"Linked {i + 1:,} source rows", flush=True)
    return graph, hold_signals


def retained_rows(stage, graph):
    seen_titles, seen_ids = set(), set()
    for i, row in enumerate(stage_rows(stage)):
        root = graph.root(i)
        reason = graph.quarantine[root]
        if reason:
            yield root, row, reason
            continue
        code = row["gtin"] or row["source_id"]
        title = row["title_key"]
        if title in seen_titles or code in seen_ids:
            yield root, row, 4
            continue
        seen_titles.add(title)
        seen_ids.add(code)
        yield root, row, 0


def write_archives(args, graph, stage, receipt, hold_details):
    if args.out.exists() or (args.private_out and args.private_out.exists()):
        raise FileExistsError("Use new release and private paths")
    sizes = array("I", [0]) * len(graph.links)
    dispositions = Counter()
    for root, _, reason in retained_rows(stage, graph):
        dispositions[str(reason)] += 1
        if not reason:
            sizes[root] += 1
    if not dispositions["0"]:
        raise ValueError("The contamination policy left no eligible Open Food Facts rows")
    seed = bytes.fromhex(args.private_seed.read_text(encoding="ascii")) if args.private_seed else secrets.token_bytes(32)
    if len(seed) != 32:
        raise ValueError("Expected a 32-byte private split seed")
    assignments, goals = choose_splits(sizes, seed)
    args.out.mkdir(parents=True)
    development = args.out / "development"
    private = args.private_out or args.out / "private"
    if private.resolve().is_relative_to(development.resolve()):
        raise ValueError("Private files must be outside the development directory")
    development.mkdir()
    private.mkdir(parents=True)
    paths = [development/"train.csv", development/"validation.csv", private/"test.csv"]
    names = [path.open("w", encoding="utf-8", newline="") for path in paths]
    counts = Counter()
    groups = Counter()
    field_counts = defaultdict(Counter)
    group_seen = bytearray(len(sizes))
    listing = private/"quarantine-index.csv"
    try:
        writers = [csv.DictWriter(stream, fieldnames=DATA_FIELDS) for stream in names]
        for writer in writers:
            writer.writeheader()
        with listing.open("w", encoding="utf-8", newline="") as ledger:
            quarantine = csv.writer(ledger)
            quarantine.writerow(("product_fingerprint", "title_fingerprint", "group_id", "reason_mask"))
            for root, row, reason in retained_rows(stage, graph):
                group = group_id(root, seed)
                code = row["source_id"]
                if reason:
                    quarantine.writerow((fingerprint(code), fingerprint(row["title_key"]), group, reason))
                    continue
                split = assignments[root]
                product = {name: row[name] for name in FIELD_MAP}
                writers[split].writerow(product | {"source": "Open Food Facts", "source_id": code,
                                                   "record_id": "off:" + code, "group_id": group})
                counts[SPLITS[split]] += 1
                field_counts[SPLITS[split]].update(key for key in FIELD_MAP if row[key])
                if not group_seen[root]:
                    groups[SPLITS[split]] += 1
                    group_seen[root] = 1
    finally:
        for stream in names:
            stream.close()
    for part in SPLITS:
        counts[part] += 0
        groups[part] += 0
    if sum(dispositions.values()) != receipt["raw_source"]["usable_rows"] or sum(counts.values()) != dispositions["0"]:
        raise RuntimeError("Non-reconciling partition counts")
    (private/"private_split_seed.txt").write_text(seed.hex()+"\n", encoding="ascii")
    sha = {part: digest(path) for part, path in zip(SPLITS, paths)}
    hold_verified = bool(hold_details["legacy_test_row_metadata_indexed"])
    status = "METADATA_SCREENED_CANDIDATE" if hold_verified else "PROVISIONAL_LEGACY_HOLDOUT_SCREEN_PENDING"
    manifest = {"status": status, "scope": "UNLABELED_OPEN_FOOD_FACTS_CANDIDATES_NO_TRAINING",
                "upstream_development_audit": receipt, "legacy_holdout": hold_details,
                "split_counts": dict(counts), "split_target_counts": dict(zip(SPLITS, goals)),
                "split_percent": {p: round(100.0*n/sum(counts.values()), 6) for p,n in counts.items()},
                "groups_per_split": dict(groups), "largest_retained_group": max(sizes, default=0),
                "rows_with_metadata": field_counts, "dispositions": {
                    "retained": dispositions["0"], "legacy_development_group": dispositions["1"],
                    "legacy_holdout_group": dispositions["2"], "touches_both_legacy_corpora": dispositions["3"],
                    "internal_duplicate_id_or_exact_title": dispositions["4"]},
                "file_sha256": sha, "release_processor_sha256": digest(Path(__file__)),
                "group_linkage": ["same normalized numeric barcode or literal product ID",
                                                     "same normalized exact title", "same quantity-folded word multiset"],
                "group_quarantine": "Any direct match quarantines the whole transitive component",
                "standalone_source": "Existing Open Food Facts TSV export. Source-derived rows held locally.",
                "limitations": ["Unlabeled data and no independent assessment or model training.",
                                "Heuristic blocked title similarity is not an exhaustive semantic duplicate audit.",
                                "Brand changes, translation without shared keys, or reformulations can evade linkage.",
                                "Public-source data is not intrinsically blind. Protect test membership and the split seed.",
                                "The original legacy partitions remain unchanged."]}
    if not hold_verified:
        manifest["limitations"].append("Legacy test/new development and legacy test/new test row-level isolation is unverified.")
    verification = verify_membership(paths, stage, graph, assignments, seed)
    manifest["verification"] = verification
    print(f"Split counts {dict(counts)} with status {status}", flush=True)
    write(args.out/"split_audit.json", manifest)
    archive_data = args.out/"PLATERA_OpenFoodFacts_development.zip"
    archive_test = private/"PLATERA_OpenFoodFacts_PRIVATE_test.zip"
    archive_entries(archive_data, paths[:2], args.out/"split_audit.json", status, private=False)
    archive_entries(archive_test, [paths[2], private/"private_split_seed.txt"], args.out/"split_audit.json", status, private=True)
    write(args.out/"release_checksums.json", {"split_audit.json": digest(args.out/"split_audit.json"),
          archive_data.name: digest(archive_data), archive_test.name: digest(archive_test),
          "private_quarantine_index_sha256": digest(listing)})


def archive_entries(path, entries, manifest, status, *, private):
    label = "Restricted holdout" if private else "Development rows only"
    readme = (f"PLATERA Open Food Facts candidate corpus\n{label}\nStatus: {status}\n"
              "Unlabeled. Keep this local while the audit and redistribution terms are reviewed.\n")
    with ZipFile(path, "x", compression=ZIP_DEFLATED, compresslevel=5) as archive:
        for item in [*entries, manifest]:
            archive.write(item, item.name)
        archive.writestr("README.txt", readme)


def group_id(root, seed):
    return "off-" + hashlib.blake2b(root.to_bytes(8, "little"), key=seed, digest_size=16).hexdigest()


def verify_membership(paths, stage, graph, assignments, seed):
    # Re-read the exported CSVs in lockstep with the checked candidate stream.
    # Each normalized ID and exact title is deduplicated globally by retained_rows.
    counts = Counter()
    iterators = [stage_rows(path) for path in paths]
    for root, row, reason in retained_rows(stage, graph):
        if reason:
            continue
        choice = assignments[root]
        result = next(iterators[choice])
        if (result["group_id"], result["source_id"], result["product_name"]) != (
                group_id(root, seed), row["source_id"], row["product_name"]):
            raise RuntimeError("Exported product or group does not match the audit decision")
        counts[SPLITS[choice]] += 1
    if any(next(iterator, None) is not None for iterator in iterators):
        raise RuntimeError("Partition has unverified extra rows")
    return {"rows_reconciled_to_group_assignment": dict(counts),
            "internal_disjoint_keys": ["group", "source product ID", "normalized numeric barcode",
                                       "normalized exact title", "quantity-folded word multiset"],
            "legacy_development_compared_before_assignment": True,
            "legacy_original_train_validation_holdout": "Reused original aggregate split receipt"}


def partition(args):
    stage = args.work/"off-audit-stage.csv"
    receipt = json.loads((args.work/"stage-receipt.json").read_bytes())
    if digest(stage) != receipt["stage_sha256"]:
        raise ValueError("The candidate audit stage failed checksum verification")
    holdout = None
    hold_details = {"legacy_test_row_metadata_indexed": 0, "authorization": "Aggregate receipt only"}
    if args.legacy_test_metadata:
        if not args.authorization or not args.legacy:
            raise ValueError("Explicit authorization evidence is required before reading legacy test metadata")
        development, _, original = read_legacy_development(args.legacy)
        holdout, count, overlaps = read_legacy_holdout(args.legacy_test_metadata, original["file_sha256"]["test"], development)
        hold_details = {"legacy_test_row_metadata_indexed": count, "authorization": args.authorization,
                        "legacy_test_against_legacy_development": overlaps,
                        "legacy_test_csv_sha256": original["file_sha256"]["test"]}
        del development
    graph, signals = build_components(stage, holdout)
    hold_details["legacy_test_against_new_raw_candidates"] = signals
    write_archives(args, graph, stage, receipt, hold_details)


def cli():
    csv.field_size_limit(10_000_000)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    legacy = commands.add_parser("reconstruct")
    legacy.add_argument("--parts", type=Path, required=True)
    legacy.add_argument("--out", type=Path, required=True)
    legacy.set_defaults(run=reconstruct)
    stage = commands.add_parser("prepare")
    stage.add_argument("--snapshot", type=Path, required=True)
    stage.add_argument("--work", type=Path, required=True)
    stage.add_argument("--legacy", type=Path, required=True)
    stage.set_defaults(run=prepare)
    release = commands.add_parser("partition")
    release.add_argument("--work", type=Path, required=True)
    release.add_argument("--out", type=Path, required=True)
    release.add_argument("--private-out", type=Path)
    release.add_argument("--private-seed", type=Path)
    release.add_argument("--legacy", type=Path)
    release.add_argument("--legacy-test-metadata", type=Path)
    release.add_argument("--authorization")
    release.set_defaults(run=partition)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    cli()
