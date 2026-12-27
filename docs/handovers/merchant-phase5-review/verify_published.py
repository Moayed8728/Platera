"""Check the public Merchant evidence without running an experiment or grading labels."""

from collections import Counter
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "backend/src/test/resources/merchant/scenarios/merchant-evaluation.v1.json"
HANDOVERS = ROOT / "docs/handovers"


def require(condition, description):
    if not condition:
        raise SystemExit(f"Evidence mismatch: {description}")


def instant(value):
    return datetime.fromisoformat(value)


def main():
    raw = FIXTURE.read_bytes()
    fixture = json.loads(raw)
    evidence = json.loads((HANDOVERS / "PHASE5-MERCHANT-RESULTS.json").read_text(encoding="utf-8"))
    require(sha256(raw).hexdigest() == evidence["datasetSha256"], "catalog fixture SHA-256")
    versions = fixture["snapshots"]
    base = {offer["id"]: offer for offer in versions["MER5-S00"]}
    labels = {row["listingId"]: row for row in fixture["labelDates"]}
    reference = instant(fixture["referenceTime"])
    checked = 0
    for case_id, case in fixture["basketCases"].items():
        if "expectedPackages" not in case:
            require(case["expectedMinimumMyr"] is None, case_id)
            continue
        offers = base.copy()
        if case["snapshot"] != "MER5-S00":
            changes = versions[case["snapshot"]]
            for listing in changes["removed"]:
                del offers[listing]
            offers.update((row["id"], row) for row in changes["upserted"])

        stores, demand = set(), Counter()
        cost = Decimal("0")
        for listing, count in case["expectedPackages"].items():
            offer = offers[listing]
            stores.add(offer["storeId"])
            require(type(count) is int and 0 < count <= offer["availablePackages"], f"{case_id} stock")
            expiry = instant(offer["expiresAt"])
            require(expiry > reference, f"{case_id} offer expiry")
            require(offer["packageUnit"] == "G", f"{case_id} compatible units")
            require(any(slot["storeId"] == offer["storeId"]
                        and slot["reserved"] < slot["capacity"]
                        and reference < instant(slot["startsAt"])
                        and instant(slot["endsAt"]) < expiry
                        for slot in fixture["pickupSlots"]), f"{case_id} baseline pickup window")
            if case_id in fixture["planMealTimes"]:
                label = labels[listing]
                require(instant(label["reviewedAt"]) <= reference
                        and instant(label["validUntil"]) > instant(fixture["planMealTimes"][case_id][-1]),
                        f"{case_id} synthetic label date")
            demand[offer["ingredientId"]] += Decimal(offer["packageQuantity"]) * count
            cost += Decimal(offer["discountedPrice"]) * count
        require(len(stores) == 1, f"{case_id} one store")
        require(all(demand[key] >= grams for key, grams in case["demandGrams"].items()), f"{case_id} demand")
        require(cost == Decimal(case["expectedMinimumMyr"]) <= Decimal(case["budgetMyr"]), f"{case_id} price")
        checked += 1

    catalog = evidence["catalog"]
    mappings = {row["productId"]: row["ingredientId"] for row in fixture["baselineStock"]}
    require((len(mappings), sum(value is not None for value in mappings.values()))
            == (catalog["variants"], catalog["mappedVariants"]), "mapping counts")
    require(checked == catalog["acceptedWitnesses"], "witness count")
    require(len(fixture["basketCases"]) - checked == catalog["expectedInfeasibleAndRejectedByOracle"],
            "reported infeasible case count")
    require(len(versions) == catalog["verifiedSnapshotVersions"], "snapshot count")
    require(fixture["allergenEvidence"] == "UNKNOWN", "explicit unknown allergen evidence")

    commerce = {row["scenario"]: row["observed"] for row in evidence["measuredCognitiveAndCommerce"]
                if "observed" in row}
    for name, status_counts, reserved, pickup in (
        ("MER5-T03", {201: 3, 409: 7}, 3, 3),
        ("MER5-T04", {201: 2, 409: 6}, 2, 2),
        ("MER5-T05", {200: 4, 201: 1}, 2, 1),
    ):
        row = commerce[name]
        end = row["afterRace"]
        require(Counter(row["statuses"]) == status_counts, f"{name} response counts")
        require(end == {"on_hand": row["before"]["on_hand"], "stock_reserved": reserved,
                        "pickup_reserved": pickup}, f"{name} recorded counters")

    cancelled = commerce["MER5-T01"]
    require(cancelled["before"] == cancelled["cancelled"] == cancelled["afterRetry"], "cancellation and retry")
    collected = commerce["MER5-T02"]
    placed = collected["placed"]
    require(collected["collected"] == collected["afterRetry"] == {
        "on_hand": placed["on_hand"] - placed["stock_reserved"],
        "stock_reserved": 0,
        "pickup_reserved": placed["pickup_reserved"],
    }, "collection and retained pickup on retry")

    print(f"Fixture checksum matched. Verified {checked} recorded baskets and five recorded commerce cases.")
    print(f"Counts matched for {len(versions)} snapshots, {len(mappings)} variants and {len(fixture['basketCases'])} cases.")


if __name__ == "__main__":
    main()
