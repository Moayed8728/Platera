"""Fingerprint and product-family overlap checks for permitted development rows."""

from collections import Counter, defaultdict
import json

from rapidfuzz.fuzz import ratio, token_sort_ratio

from rules import normalize, unpack


HISTORY_SCOPES = {
    "PLATERA-SEMANTIC-RECOVERY-DEVELOPMENT-V1",
    "Unseen regional brands and authored controls; weak commercial labels",
    "Weak-label public development pilot; no acceptance",
    "New synthetic product strings with disjoint target families and prompt frames; all 48 canonical candidates at validation. "
    "Fixed catalog metadata is shared; no deployment or independent accuracy claim.",
}


def keys(row):
    title = row["product_name"]
    source_id = row["source_id"].strip()
    source = row["source"]
    barcode = ""
    if source.startswith("Open ") and source.endswith(" Facts") and source_id.isascii() and source_id.isdigit():
        if len(source_id) in {8, 12, 13, 14}:
            barcode = source_id.zfill(14)
    return {"normalized-title": normalize(title), "quantity-folded-title": unpack(title),
            "group": row["group_id"], "record-id": row["record_id"],
            "source-product": f"{source}:{source_id}" if source_id else "", "barcode": barcode}


def load_history(paths):
    names, source_ids = set(), set()
    counts = {}
    for path in paths:
        data = json.loads(path.read_bytes())
        if data.get("scope") not in HISTORY_SCOPES:
            raise ValueError("Only the existing public development receipts are eligible for overlap checks")
        records = data["rows"]
        for row in records:
            names.add(unpack(row["text"]))
            source_id = str(row.get("sourceId") or "")
            # Not Wikidata QIDs, SKU guesses, or USDA integer IDs.
            if row.get("origin", "").startswith("OPEN_FOOD_FACTS") and source_id.isdigit() and len(source_id) in {8,12,13,14}:
                source_ids.add(source_id.zfill(14))
        counts[path.name] = len(records)
    return names, source_ids, counts


def title_blocks(title):
    words = sorted({word for word in title.split() if len(word) > 2})
    if len(title) >= 10 and len(words) >= 2:
        return {("head", title[:9]), ("tail", title[-9:]), ("tokens", f"{words[0]} {words[1]}")}
    return set()


def features(row, verdict):
    title = unpack(row["product_name"])
    brand = normalize(row["brand"])
    qty = normalize(row["quantity"])
    blocks = title_blocks(title)
    if brand and len(brand) >= 3 and qty and verdict.canonical:
        blocks.add(("translated-family", (brand, qty, verdict.canonical)))
    return title, brand, blocks


class AuditIndex:
    def __init__(self, prior_names=(), prior_ids=()):
        self.prior_names, self.prior_ids = prior_names, prior_ids
        self.exact = defaultdict(set)
        self.blocks = defaultdict(list)
        self.historical_blocks = defaultdict(list)
        for title in sorted(prior_names):
            for block in title_blocks(title):
                self.historical_blocks[block].append(title)
        self.statistics = Counter()

    def exact_hits(self, values):
        return {key for key,value in values.items() if value and value in self.exact[key]}

    def earlier_development(self, values):
        return {label for label, value, lookup in (("historical-title", values["quantity-folded-title"], self.prior_names),
                                                   ("historical-barcode", values["barcode"], self.prior_ids))
                if value and value in lookup}

    def add(self, row, values, verdict):
        for key, value in values.items():
            if value:
                self.exact[key].add(value)
        title, brand, blocks = features(row, verdict)
        for block in blocks:
            self.blocks[block].append((title, brand, verdict.language))

    def potential(self, row, verdict):
        title, brand, blocks = features(row, verdict)
        found = set()
        for block in blocks:
            peers = self.blocks.get(block, ())
            if block[0] == "translated-family":
                if any(lang != verdict.language and lang != "und" and verdict.language != "und" and prev != title
                       for prev, _, lang in peers):
                    found.add("possible-translated-branded-family")
                continue
            if len(peers) > 256:
                self.statistics["oversized-block-skips"] += 1
                continue
            if any((not brand or not prev_brand or brand == prev_brand) and similar(title, previous)
                   for previous, prev_brand, _ in peers):
                found.add("near-title-across-partitions")
        return found

    def historical_near(self, title):
        return any(similar(title, other) for block in title_blocks(title)
                   for other in self.historical_blocks.get(block, ()))


def similar(title, previous):
    return (title != previous and abs(len(title) - len(previous)) <= max(5, len(title) * .16)
            and (ratio(title, previous, score_cutoff=95) >= 95
                 or token_sort_ratio(title, previous, score_cutoff=97) >= 97))
